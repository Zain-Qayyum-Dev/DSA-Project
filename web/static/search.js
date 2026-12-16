// search.js - search box, autocomplete dropdown, results and pagination.
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const form = $("search-form"), input = $("q"), box = $("suggestions");
  const semantic = $("semantic"), results = $("results"), pager = $("pager");
  const summary = $("summary"), expandedBox = $("expanded"), hero = $("hero");

  if (!window.FEATURES.semantic) {
    semantic.disabled = true;
    $("semantic-wrap").classList.add("off");
    $("semantic-wrap").title = "Semantic search is not switched on in this build";
  }

  // ---------- helpers ----------
  const el = (tag, cls, text) => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  };
  const escapeRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

  // Put <mark> around query words. Works on text nodes only, so a document
  // containing "<script>" can never run as HTML.
  function highlight(text, terms) {
    const frag = document.createDocumentFragment();
    if (!terms.length) { frag.append(text); return frag; }
    const re = new RegExp("\\b(" + terms.map(escapeRe).join("|") + ")\\b", "ig");
    let last = 0, m;
    while ((m = re.exec(text)) !== null) {
      frag.append(text.slice(last, m.index));
      frag.append(el("mark", "", m[0]));
      last = m.index + m[0].length;
    }
    frag.append(text.slice(last));
    return frag;
  }

  // ---------- state shared by search and autocomplete ----------
  let searchToken = 0, currentQuery = "";
  let items = [], active = -1, suggestToken = 0, timer = null;

  // ---------- searching ----------
  async function runSearch(q, page, push) {
    q = q.trim();
    hideSuggestions();
    if (!q) return;
    const token = ++searchToken;
    const params = new URLSearchParams({ q, page });
    if (semantic.checked) params.set("semantic", "1");
    if (push) history.pushState(null, "", "/?" + params);
    hero.classList.add("compact");
    summary.hidden = false;
    summary.textContent = "Searching...";
    let data;
    try {
      const resp = await fetch("/api/search?" + params);
      if (!resp.ok) throw new Error("Server returned " + resp.status);
      data = await resp.json();
    } catch (err) {
      if (token !== searchToken) return;
      summary.textContent = "";
      results.replaceChildren(el("p", "empty", "Search failed: " + err.message));
      pager.hidden = true;
      return;
    }
    if (token !== searchToken) return;      // a newer search already replaced this one
    currentQuery = data.query;
    render(data);
  }

  function render(data) {
    summary.textContent = data.total.toLocaleString() + " result" + (data.total === 1 ? "" : "s") +
      " for \"" + data.query + "\" (" + data.took_ms + " ms)";
    const entries = Object.entries(data.expanded || {});
    expandedBox.hidden = entries.length === 0;
    expandedBox.replaceChildren();
    if (entries.length) {
      expandedBox.append("Also matched similar words: ");
      entries.forEach(([w, sims]) => expandedBox.append(el("span", "", w + " → " + sims.join(", "))));
    }
    results.replaceChildren();
    if (!data.results.length) {
      results.append(el("p", "empty", data.total ? "No more results on this page." :
        "No documents contain all of these words. Try fewer words" +
        (window.FEATURES.semantic ? " or switch on semantic search." : ".")));
    }
    data.results.forEach((r) => results.append(card(r, data.terms.concat(...Object.values(data.expanded || {})))));
    renderPager(data);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function card(r, terms) {
    const c = el("article", "result");
    const h = el("h3");
    const link = el("a", "title-link");
    link.href = "/doc/" + r.doc_id + "?q=" + encodeURIComponent(currentQuery);
    link.append(highlight(r.title, terms));
    h.append(link);
    const snip = el("p", "snippet");
    snip.append(highlight(r.snippet, terms));
    const meta = el("div", "meta");
    (r.tags || []).forEach((t) => meta.append(el("span", "tag", t)));
    meta.append(el("span", "", r.votes + " votes"));
    meta.append(el("span", "", r.answers + (r.answers === 1 ? " answer" : " answers")));
    meta.append(el("span", "", r.views.toLocaleString() + " views"));
    if (r.created) meta.append(el("span", "", String(r.created).slice(0, 10)));
    const more = el("a", "more-link", "Read full question \u2192");
    more.href = link.href;
    meta.append(more);
    if (r.url) {
      const src = el("a", "more-link", "Ask Ubuntu \u2197");
      src.href = r.url;
      src.target = "_blank";
      src.rel = "noopener noreferrer";
      meta.append(src);
    }
    meta.append(el("span", "rel", "relevance " + r.relevance));
    c.append(h, snip, meta);
    return c;
  }

  function renderPager(data) {
    pager.replaceChildren();
    pager.hidden = data.pages <= 1;
    if (pager.hidden) return;
    const go = (p) => runSearch(data.query, p, true);
    const btn = (label, p, opts = {}) => {
      const b = el("button", opts.current ? "current" : "", label);
      b.type = "button";
      b.disabled = !!opts.disabled;
      if (!opts.disabled && !opts.current) b.addEventListener("click", () => go(p));
      pager.append(b);
    };
    btn("‹ Prev", data.page - 1, { disabled: data.page <= 1 });
    const start = Math.max(1, Math.min(data.page - 2, data.pages - 4));
    const end = Math.min(data.pages, start + 4);
    if (start > 1) { btn("1", 1); if (start > 2) pager.append(el("span", "", "…")); }
    for (let p = start; p <= end; p++) btn(String(p), p, { current: p === data.page });
    if (end < data.pages) { if (end < data.pages - 1) pager.append(el("span", "", "…")); btn(String(data.pages), data.pages); }
    btn("Next ›", data.page + 1, { disabled: data.page >= data.pages });
  }

  // ---------- autocomplete ----------
  function hideSuggestions() {
    clearTimeout(timer);       // a pending keystroke must not reopen the list
    suggestToken++;            // ...and neither may a reply that is still on its way
    box.hidden = true; items = []; active = -1;
  }

  function showSuggestions(list, typed) {
    items = list; active = -1;
    box.replaceChildren();
    if (!list.length) { box.hidden = true; return; }
    list.forEach((s, i) => {
      const li = el("li");
      li.setAttribute("role", "option");
      const cut = typed.length;
      if (s.toLowerCase().startsWith(typed.toLowerCase())) {
        li.append(el("b", "", s.slice(0, cut)), s.slice(cut));
      } else li.append(s);
      // mousedown fires before the input loses focus, so the click is not lost
      li.addEventListener("mousedown", (e) => { e.preventDefault(); choose(i); });
      box.append(li);
    });
    box.hidden = false;
  }

  function choose(i) {
    input.value = items[i];
    hideSuggestions();
    runSearch(input.value, 1, true);
  }

  function setActive(i) {
    [...box.children].forEach((li, n) => li.classList.toggle("active", n === i));
    active = i;
  }

  async function fetchSuggestions() {
    const q = input.value.trimStart();
    if (!window.FEATURES.autocomplete || !q || q.endsWith(" ")) { hideSuggestions(); return; }
    const token = ++suggestToken;
    try {
      const resp = await fetch("/api/suggest?q=" + encodeURIComponent(q));
      const data = await resp.json();
      if (token === suggestToken) showSuggestions(data.suggestions || [], q);
    } catch (_) { hideSuggestions(); }
  }

  input.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(fetchSuggestions, 60); });
  input.addEventListener("keydown", (e) => {
    if (box.hidden) return;
    if (e.key === "ArrowDown") { e.preventDefault(); setActive((active + 1) % items.length); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive((active - 1 + items.length) % items.length); }
    else if (e.key === "Enter" && active >= 0) { e.preventDefault(); choose(active); }
    else if (e.key === "Escape") hideSuggestions();
  });
  input.addEventListener("blur", () => setTimeout(hideSuggestions, 100));

  form.addEventListener("submit", (e) => { e.preventDefault(); runSearch(input.value, 1, true); });
  semantic.addEventListener("change", () => { if (input.value.trim()) runSearch(input.value, 1, true); });

  // ---------- back button / shared links / start-up ----------
  function fromUrl() {
    const p = new URLSearchParams(location.search);
    if (p.get("q")) {
      input.value = p.get("q");
      semantic.checked = p.get("semantic") === "1" && !semantic.disabled;
      runSearch(input.value, parseInt(p.get("page") || "1", 10) || 1, false);
    }
  }
  window.addEventListener("popstate", fromUrl);
  fromUrl();

  fetch("/api/stats").then((r) => r.json()).then((s) => {
    $("stats").textContent = s.documents.toLocaleString() + " questions and answers · " +
      s.vocabulary.toLocaleString() + " indexed words";
  }).catch(() => {});
})();

// add.js - the "Add content" page: manual form and file upload.
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const addForm = $("add-form"), fileForm = $("file-form");

  if (!window.FEATURES.add) $("unavailable").hidden = false;

  document.querySelectorAll(".tab").forEach((tab) => tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t === tab));
    addForm.hidden = tab.dataset.tab !== "form";
    fileForm.hidden = tab.dataset.tab !== "file";
  }));
  $("example-link").addEventListener("click", (e) => { e.preventDefault(); $("example").hidden = !$("example").hidden; });

  function say(node, text, ok) {
    node.textContent = text;
    node.className = "status " + (ok ? "ok" : "err");
  }

  addForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = new FormData(addForm), status = $("add-status");
    const body = {
      title: f.get("title"), tags: f.get("tags"), question: f.get("question"),
      answers: f.get("answer") ? [f.get("answer")] : [],
    };
    try {
      const resp = await fetch("/api/add", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || "Failed");
      say(status, "Added as document #" + data.doc_id + " and indexed in " + data.indexed_in_ms +
        " ms. Search for it now.", true);
      addForm.reset();
    } catch (err) { say(status, err.message, false); }
  });

  fileForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const status = $("file-status");
    say(status, "Uploading...", true);
    try {
      const resp = await fetch("/api/upload", { method: "POST", body: new FormData(fileForm) });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || "Upload failed");
      poll(data.job_id, status);
    } catch (err) { say(status, err.message, false); }
  });

  async function poll(jobId, status) {
    const job = await (await fetch("/api/jobs/" + jobId)).json();
    if (job.state === "running") {
      say(status, "Indexing... " + job.added + " of " + (job.total || "?") + " documents", true);
      setTimeout(() => poll(jobId, status), 400);
    } else if (job.state === "done") {
      say(status, "Done: " + job.added + " of " + job.total + " documents indexed in " +
        (job.took_ms / 1000).toFixed(1) + " s. They are searchable now.", true);
      fileForm.reset();
    } else {
      say(status, "Failed: " + (job.error || "unknown error"), false);
    }
  }
})();

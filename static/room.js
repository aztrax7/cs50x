// OpenAI Codex generated this local reference UI and room synchronization.
const find = (selector) => document.querySelector(selector);
let dirty = false;
document.addEventListener("change", (event) => {
  if (event.target.closest(".member")) dirty = true;
});
document.querySelectorAll("[data-dialog]").forEach((control) => {
  control.addEventListener("click", () => {
    const target = document.getElementById(control.dataset.dialog);
    if (control.dataset.choice) {
      find("#choice").textContent = control.dataset.choice;
      find("[name=choice]").value = control.dataset.choice;
    }
    target.showModal();
  });
});
document.querySelectorAll("[data-dismiss]").forEach((button) => {
  button.onclick = () => button.closest("dialog").close();
});
document.querySelectorAll("[data-hide]").forEach((button) => {
  button.onclick = () => button.parentNode.remove();
});
document.querySelectorAll("[data-copy]").forEach((button) => {
  button.onclick = async () => {
    try {
      await navigator.clipboard.writeText(button.dataset.copy);
      const original = button.innerHTML;
      button.disabled = true;
      button.textContent = "Copied!";
      setTimeout(() => { button.innerHTML = original; button.disabled = false; }, 1250);
    } catch {
      window.prompt("Copy this text", button.dataset.copy);
    }
  };
});
const search = find("[data-search]");
if (search) search.oninput = () => {
  const rows = [...document.querySelectorAll(search.dataset.search)];
  rows.forEach((row) => {
    const text = row.dataset.text || row.querySelector(".recordtitle").textContent;
    row.hidden = !text.toLowerCase().includes(search.value.toLowerCase().trim());
  });
  find("#nohits").hidden = !rows.length || rows.some((row) => !row.hidden);
};
const body = document.body.dataset;
if (body.uid) {
  const message = find("#connection");
  async function refresh() {
    try {
      const response = await fetch("/revision", {signal: AbortSignal.timeout(6000)});
      if (!response.ok) throw Error();
      const data = await response.json();
      if (String(data.uid) !== body.uid) return location.replace("/");
      if (String(data.revision) !== body.version) {
        if (!dirty && !find("dialog[open]") && !search?.value) return location.reload();
        message.textContent = "Room updated. Refresh to see changes.";
        message.hidden = false;
      } else {
        message.hidden = true;
      }
    } catch {
      message.hidden = false;
      message.textContent = "Reconnecting to the committee room…";
    }
    setTimeout(refresh, 3500);
  }
  setTimeout(refresh, 3500);
  window.addEventListener("pageshow", (e) => { if (e.persisted) location.reload(); });
}

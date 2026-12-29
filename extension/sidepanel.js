const logBox = document.getElementById("log");
const resultsBox = document.getElementById("results");
const goalInput = document.getElementById("goal");

function renderCompanies(list) {
  resultsBox.innerHTML = list.map(c => `
    <div class="card">
      <strong>${c.name}</strong> (${c.category})<br/>
      Email: ${c.email || "—"} | Phone: ${c.phone || "—"}<br/>
      <a href="${c.website}" target="_blank" style="color:#22d3ee">${c.website}</a>
    </div>
  `).join("");
}

document.getElementById("scanTab").addEventListener("click", async () => {
  logBox.textContent = "[Extension] Reading active browser tab...";
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const [{ result }] = await chrome.scripting.executeScript({
    target: { tabId: tab.id },
    files: ["content.js"],
  });

  logBox.textContent += "\n[Extension] Sending to Local Qwen...";
  const res = await fetch("http://localhost:8000/api/extension/extract-tab", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      goal: goalInput.value,
      url: result.url,
      page_text: result.text,
      emails: result.emails,
      phones: result.phones,
    }),
  });
  const data = await res.json();
  logBox.textContent += `\n[Done] Extracted ${data.companies.length} verified company(s).`;
  renderCompanies(data.companies);
});

document.getElementById("runMission").addEventListener("click", () => {
  logBox.textContent = "[Mission] Connecting to BrowserPilot backend...";
  resultsBox.innerHTML = "";
  const es = new EventSource(`http://localhost:8000/api/stream?goal=${encodeURIComponent(goalInput.value)}&target=5`);
  es.onmessage = (e) => {
    const data = JSON.parse(e.data);
    if (data.log) {
      logBox.textContent += `\n${data.log}`;
      logBox.scrollTop = logBox.scrollHeight;
    }
    if (data.companies) renderCompanies(data.companies);
    if (data.done) es.close();
  };
});
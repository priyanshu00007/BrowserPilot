"use client";

import React, { useState, useRef, useEffect } from "react";
import {
  Play, Square, Download, Bot, Globe, CheckCircle2, FileText, Loader2,
  Sparkles, BarChart3, History, Bookmark, Clock, Send, Trash2, Eye, RotateCcw
} from "lucide-react";

interface Company {
  name: string;
  website: string;
  email: string | null;
  phone: string | null;
  address: string | null;
  category: string;
  verified: boolean;
}

interface StructuredReport {
  title: string;
  executive_summary: string;
  category_breakdown: { category: string; count: number }[];
  key_findings: string[];
  recommendations: string[];
}

interface MissionHistory {
  id: number;
  goal: string;
  target_count: number;
  companies: Company[];
  structured_report: StructuredReport | null;
  visited_urls: string[];
  created_at: string;
}

interface Playbook {
  id: number;
  name: string;
  goal: string;
  urls: string[];
  created_at: string;
}

interface Schedule {
  id: number;
  goal: string;
  target_count: number;
  interval_minutes: number;
  webhook_url: string | null;
  next_run_at: string;
  last_run_at: string | null;
}

const AGENTS = [
  { id: "supervisor", label: "Supervisor" },
  { id: "research", label: "Research" },
  { id: "navigate", label: "Navigation" },
  { id: "form_fill", label: "Form-Fill" },
  { id: "extract", label: "Extraction" },
  { id: "verify", label: "Verification" },
];

const API = "http://localhost:8000";

export default function BrowserPilotPage() {
  const [tab, setTab] = useState<"mission" | "history" | "playbooks" | "schedules">("mission");
  const [goal, setGoal] = useState(
    "Find 20 software companies in Ahmedabad, collect their contact information, categorize them and prepare a report."
  );
  const [target, setTarget] = useState(5);
  const [webhookUrl, setWebhookUrl] = useState("");
  const [running, setRunning] = useState(false);
  const [activeAgent, setActiveAgent] = useState("");
  const [logs, setLogs] = useState<string[]>([]);
  const [screenshot, setScreenshot] = useState<string | null>(null);
  const [companies, setCompanies] = useState<Company[]>([]);
  const [visitedUrls, setVisitedUrls] = useState<string[]>([]);
  const [report, setReport] = useState<StructuredReport | null>(null);

  const [historyList, setHistoryList] = useState<MissionHistory[]>([]);
  const [playbooks, setPlaybooks] = useState<Playbook[]>([]);
  const [schedules, setSchedules] = useState<Schedule[]>([]);
  const [schedInterval, setSchedInterval] = useState(1440);
  const [toast, setToast] = useState("");

  const esRef = useRef<EventSource | null>(null);

  const notify = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(""), 3500);
  };

  const refreshSavedData = async () => {
    try {
      const [mRes, pRes, sRes] = await Promise.all([
        fetch(`${API}/api/missions`),
        fetch(`${API}/api/playbooks`),
        fetch(`${API}/api/schedules`),
      ]);
      if (mRes.ok) setHistoryList((await mRes.json()).missions);
      if (pRes.ok) setPlaybooks((await pRes.json()).playbooks);
      if (sRes.ok) setSchedules((await sRes.json()).schedules);
    } catch {
      // Backend might be restarting
    }
  };

  useEffect(() => {
    void Promise.resolve().then(refreshSavedData);
  }, []);

  const startMission = (overrideGoal?: string, playbookId?: number) => {
    const activeGoal = overrideGoal ?? goal;
    setTab("mission");
    setLogs([]);
    setCompanies([]);
    setVisitedUrls([]);
    setReport(null);
    setScreenshot(null);
    setRunning(true);
    setActiveAgent("supervisor");

    const params = new URLSearchParams({
      goal: activeGoal,
      target: String(target),
    });
    if (playbookId) params.set("playbook_id", String(playbookId));
    if (webhookUrl.trim()) params.set("webhook_url", webhookUrl.trim());

    const es = new EventSource(`${API}/api/stream?${params.toString()}`);
    esRef.current = es;

    es.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.active_agent) setActiveAgent(data.active_agent);
      if (data.log) setLogs((prev) => [...prev, data.log]);
      if (data.screenshot) setScreenshot(data.screenshot);
      if (data.companies) setCompanies(data.companies);
      if (data.visited_urls) setVisitedUrls(data.visited_urls);
      if (data.structured_report) setReport(data.structured_report);
      if (data.done) {
        es.close();
        setRunning(false);
        setActiveAgent("");
        refreshSavedData();
      }
    };

    es.onerror = () => {
      es.close();
      setRunning(false);
      setActiveAgent("");
      setLogs((prev) => [...prev, "[System] Stream closed."]);
    };
  };

  const stopMission = () => {
    esRef.current?.close();
    setRunning(false);
    setActiveAgent("");
  };

  const handleSavePlaybook = async () => {
    if (!visitedUrls.length) return notify("Run a mission first to capture URLs.");
    const name = prompt("Name this Playbook:", goal.slice(0, 40));
    if (!name) return;
    await fetch(`${API}/api/playbooks`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, goal, urls: visited_urls_clean(visitedUrls) }),
    });
    notify("Playbook saved!");
    refreshSavedData();
  };

  const visited_urls_clean = (urls: string[]) => Array.from(new Set(urls));

  const handleSendWebhook = async () => {
    if (!webhookUrl.trim()) return notify("Paste a Slack, Discord, or Google Sheets Webhook URL first.");
    const res = await fetch(`${API}/api/webhook/send`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ webhook_url: webhookUrl.trim(), goal, companies, report }),
    });
    const data = await res.json();
    notify(data.message || "Sent!");
  };

  const handleCreateSchedule = async () => {
    await fetch(`${API}/api/schedules`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        goal,
        target_count: target,
        interval_minutes: schedInterval,
        webhook_url: webhookUrl.trim() || null,
      }),
    });
    notify("Scheduled mission created!");
    refreshSavedData();
  };

  const downloadCSV = () => {
    if (!companies.length) return;
    const headers = ["name", "category", "website", "email", "phone", "address", "verified"];
    const rows = companies.map((c) =>
      headers.map((h) => `"${String((c as unknown as Record<string, unknown>)[h] ?? "").replace(/"/g, '""')}"`).join(",")
    );
    const blob = new Blob([[headers.join(","), ...rows].join("\n")], { type: "text/csv" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "browserpilot_companies.csv";
    a.click();
  };

  const emailsFound = companies.filter((c) => c.email).length;
  const phonesFound = companies.filter((c) => c.phone).length;

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100 p-6">
      <div className="max-w-7xl mx-auto space-y-6">
        {/* Header + Nav Tabs */}
        <header className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-4">
          <div className="flex items-center gap-3">
            <Bot className="w-8 h-8 text-cyan-400" />
            <div>
              <h1 className="text-2xl font-bold">BrowserPilot V3</h1>
              <p className="text-xs text-slate-400">SQLite History • Live Viewport • Playbooks • Webhooks & Scheduler</p>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            {[
              { id: "mission", label: "Mission Control", icon: Globe },
              { id: "history", label: `History (${historyList.length})`, icon: History },
              { id: "playbooks", label: `Playbooks (${playbooks.length})`, icon: Bookmark },
              { id: "schedules", label: `Schedules (${schedules.length})`, icon: Clock },
            ].map((t) => {
              const Icon = t.icon;
              return (
                <button
                  key={t.id}
                  onClick={() => setTab(t.id as typeof tab)}
                  className={`flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-medium border transition ${
                    tab === t.id
                      ? "bg-cyan-950 border-cyan-500 text-cyan-300"
                      : "bg-slate-900 border-slate-800 text-slate-400 hover:text-slate-200"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" /> {t.label}
                </button>
              );
            })}
          </div>
        </header>

        {toast && (
          <div className="bg-emerald-950 border border-emerald-600 text-emerald-200 text-xs px-4 py-2.5 rounded-lg">
            {toast}
          </div>
        )}

        {/* TAB 1: MISSION CONTROL */}
        {tab === "mission" && (
          <div className="space-y-6">
            <section className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3">
              <div className="flex flex-col md:flex-row gap-3">
                <input
                  value={goal}
                  onChange={(e) => setGoal(e.target.value)}
                  disabled={running}
                  placeholder="Enter mission goal..."
                  className="flex-1 bg-slate-950 border border-slate-700 rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-cyan-500"
                />
                <select
                  value={target}
                  onChange={(e) => setTarget(Number(e.target.value))}
                  disabled={running}
                  className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-2.5 text-sm"
                >
                  <option value={5}>Target: 5</option>
                  <option value={10}>Target: 10</option>
                  <option value={20}>Target: 20</option>
                </select>
                {!running ? (
                  <button onClick={() => startMission()} className="flex items-center justify-center gap-2 bg-cyan-600 hover:bg-cyan-500 px-5 py-2.5 rounded-lg text-sm font-semibold">
                    <Play className="w-4 h-4" /> Launch
                  </button>
                ) : (
                  <button onClick={stopMission} className="flex items-center justify-center gap-2 bg-rose-600 hover:bg-rose-500 px-5 py-2.5 rounded-lg text-sm font-semibold">
                    <Square className="w-4 h-4" /> Stop
                  </button>
                )}
              </div>

              {/* Action Bar: Webhook + Playbook + Export */}
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <input
                  value={webhookUrl}
                  onChange={(e) => setWebhookUrl(e.target.value)}
                  placeholder="Optional Webhook URL (Google Sheets Apps Script, Slack, or Discord)..."
                  className="flex-1 min-w-[260px] bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs focus:outline-none focus:border-cyan-500"
                />
                {companies.length > 0 && (
                  <>
                    <button onClick={handleSendWebhook} className="flex items-center gap-1.5 bg-indigo-600 hover:bg-indigo-500 px-3 py-1.5 rounded-lg text-xs font-medium">
                      <Send className="w-3.5 h-3.5" /> Push to Webhook
                    </button>
                    <button onClick={handleSavePlaybook} className="flex items-center gap-1.5 bg-amber-600 hover:bg-amber-500 px-3 py-1.5 rounded-lg text-xs font-medium">
                      <Bookmark className="w-3.5 h-3.5" /> Save Playbook
                    </button>
                    <button onClick={downloadCSV} className="flex items-center gap-1.5 bg-emerald-600 hover:bg-emerald-500 px-3 py-1.5 rounded-lg text-xs font-medium">
                      <Download className="w-3.5 h-3.5" /> Export CSV
                    </button>
                  </>
                )}
              </div>
            </section>

            {/* 6-Agent Pipeline */}
            <section className="grid grid-cols-2 md:grid-cols-6 gap-2">
              {AGENTS.map((agent) => {
                const isActive = activeAgent === agent.id;
                return (
                  <div
                    key={agent.id}
                    className={`p-3 rounded-lg border text-center text-xs font-medium flex items-center justify-center gap-2 ${
                      isActive ? "bg-cyan-950/60 border-cyan-400 text-cyan-300" : "bg-slate-900 border-slate-800 text-slate-400"
                    }`}
                  >
                    {isActive && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                    {agent.label}
                  </div>
                );
              })}
            </section>

            {/* Live Browser Preview + Agent Logs */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 flex flex-col h-80">
                <h2 className="text-sm font-semibold text-slate-300 mb-3 flex items-center gap-2">
                  <Eye className="w-4 h-4 text-cyan-400" /> Live Browser Preview
                </h2>
                <div className="flex-1 bg-slate-950 rounded-lg border border-slate-800 flex items-center justify-center overflow-hidden">
                  {screenshot ? (
                    <img src={`data:image/jpeg;base64,${screenshot}`} alt="Live Browser" className="w-full h-full object-contain" />
                  ) : (
                    <span className="text-xs text-slate-600">Playwright viewport will appear here during navigation...</span>
                  )}
                </div>
              </div>

              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 flex flex-col h-80">
                <h2 className="text-sm font-semibold text-slate-300 mb-3 flex items-center gap-2">
                  <Globe className="w-4 h-4 text-cyan-400" /> Live Agent & Tool Stream
                </h2>
                <div className="flex-1 overflow-y-auto font-mono text-xs space-y-1.5 text-slate-300 bg-slate-950 p-3 rounded-lg">
                  {logs.length === 0 && <span className="text-slate-600">Ready to launch...</span>}
                  {logs.map((log, i) => (
                    <div key={i} className={log.includes("[Tool:") ? "text-amber-300" : ""}>{log}</div>
                  ))}
                </div>
              </div>
            </div>

            {/* Verified Companies Table */}
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
              <h2 className="text-sm font-semibold text-slate-300 mb-3 flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-400" /> Verified Companies ({companies.length})
              </h2>
              <div className="overflow-auto max-h-80">
                <table className="w-full text-left text-xs">
                  <thead className="text-slate-400 border-b border-slate-800">
                    <tr>
                      <th className="py-2 pr-3">Company</th>
                      <th className="py-2 pr-3">Category</th>
                      <th className="py-2 pr-3">Email / Phone</th>
                      <th className="py-2">Website</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60">
                    {companies.map((c, idx) => (
                      <tr key={idx} className="hover:bg-slate-800/30">
                        <td className="py-2.5 pr-3 font-medium text-slate-100">{c.name}</td>
                        <td className="py-2.5 pr-3"><span className="px-2 py-0.5 rounded bg-slate-800 text-cyan-300">{c.category}</span></td>
                        <td className="py-2.5 pr-3 text-slate-300">
                          <div>{c.email || "—"}</div>
                          <div className="text-slate-500">{c.phone || ""}</div>
                        </td>
                        <td className="py-2.5">
                          <a href={c.website} target="_blank" rel="noreferrer" className="text-cyan-400 hover:underline">{c.website}</a>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Structured Executive Report */}
            {report && (
              <section className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-5">
                <div className="flex items-center gap-2 border-b border-slate-800 pb-3">
                  <Sparkles className="w-5 h-5 text-amber-400" />
                  <h2 className="text-lg font-bold">{report.title}</h2>
                </div>
                <div className="grid grid-cols-3 gap-4">
                  <div className="bg-slate-950 p-3 rounded-lg border border-slate-800">
                    <div className="text-xs text-slate-400">Companies</div>
                    <div className="text-xl font-bold text-cyan-400">{companies.length}</div>
                  </div>
                  <div className="bg-slate-950 p-3 rounded-lg border border-slate-800">
                    <div className="text-xs text-slate-400">Emails</div>
                    <div className="text-xl font-bold text-emerald-400">{emailsFound}</div>
                  </div>
                  <div className="bg-slate-950 p-3 rounded-lg border border-slate-800">
                    <div className="text-xs text-slate-400">Phones</div>
                    <div className="text-xl font-bold text-amber-400">{phonesFound}</div>
                  </div>
                </div>
                <p className="text-sm text-slate-300">{report.executive_summary}</p>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                  <div className="bg-slate-950 p-4 rounded-lg border border-slate-800 space-y-2">
                    <h3 className="font-semibold text-slate-400 uppercase flex items-center gap-1"><BarChart3 className="w-3.5 h-3.5" /> Categories</h3>
                    {report.category_breakdown.map((b, i) => (
                      <div key={i} className="flex justify-between"><span>{b.category}</span><span className="text-cyan-300 font-bold">{b.count}</span></div>
                    ))}
                  </div>
                  <div className="bg-slate-950 p-4 rounded-lg border border-slate-800 space-y-1.5">
                    <h3 className="font-semibold text-slate-400 uppercase">Key Findings</h3>
                    <ul className="list-disc list-inside text-slate-300 space-y-1">
                      {report.key_findings.map((f, i) => <li key={i}>{f}</li>)}
                    </ul>
                  </div>
                  <div className="bg-slate-950 p-4 rounded-lg border border-slate-800 space-y-1.5">
                    <h3 className="font-semibold text-slate-400 uppercase">Recommendations</h3>
                    <ul className="list-disc list-inside text-slate-300 space-y-1">
                      {report.recommendations.map((r, i) => <li key={i}>{r}</li>)}
                    </ul>
                  </div>
                </div>
              </section>
            )}
          </div>
        )}

        {/* TAB 2: PERSISTENT HISTORY */}
        {tab === "history" && (
          <section className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
            <h2 className="text-sm font-semibold text-slate-300">Saved Mission History (SQLite)</h2>
            {historyList.length === 0 && <p className="text-xs text-slate-500">No saved missions yet.</p>}
            {historyList.map((m) => (
              <div key={m.id} className="bg-slate-950 border border-slate-800 rounded-lg p-4 flex items-center justify-between gap-4">
                <div>
                  <div className="text-sm font-medium text-slate-100">{m.goal}</div>
                  <div className="text-xs text-slate-400 mt-1">
                    {m.created_at} • {m.companies.length} companies • {m.visited_urls.length} URLs visited
                  </div>
                </div>
                <button
                  onClick={() => {
                    setGoal(m.goal);
                    setCompanies(m.companies);
                    setVisitedUrls(m.visited_urls);
                    setReport(m.structured_report);
                    setTab("mission");
                  }}
                  className="bg-cyan-700 hover:bg-cyan-600 px-3 py-1.5 rounded-lg text-xs font-medium"
                >
                  Open Results
                </button>
              </div>
            ))}
          </section>
        )}

        {/* TAB 3: PLAYBOOKS (SAVE & REPLAY) */}
        {tab === "playbooks" && (
          <section className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
            <h2 className="text-sm font-semibold text-slate-300">Saved Playbooks (Fast Replay Without Re-Searching)</h2>
            {playbooks.length === 0 && <p className="text-xs text-slate-500">Run a mission and click &quot;Save Playbook&quot; to create one.</p>}
            {playbooks.map((p) => (
              <div key={p.id} className="bg-slate-950 border border-slate-800 rounded-lg p-4 flex items-center justify-between gap-4">
                <div>
                  <div className="text-sm font-medium text-amber-300">{p.name}</div>
                  <div className="text-xs text-slate-400 mt-1">{p.urls.length} saved URLs • Created {p.created_at}</div>
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={() => startMission(p.goal, p.id)}
                    className="flex items-center gap-1.5 bg-emerald-600 hover:bg-emerald-500 px-3 py-1.5 rounded-lg text-xs font-medium"
                  >
                    <RotateCcw className="w-3.5 h-3.5" /> Replay Now
                  </button>
                  <button
                    onClick={async () => { await fetch(`${API}/api/playbooks/${p.id}`, { method: "DELETE" }); refreshSavedData(); }}
                    className="bg-slate-800 hover:bg-rose-600 p-1.5 rounded-lg text-xs"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </section>
        )}

        {/* TAB 4: SCHEDULER & GOOGLE SHEETS SETUP */}
        {tab === "schedules" && (
          <section className="space-y-6">
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
              <h2 className="text-sm font-semibold text-slate-300">Schedule Recurring Autonomous Runs</h2>
              <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
                <input
                  value={goal}
                  onChange={(e) => setGoal(e.target.value)}
                  className="md:col-span-2 bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs"
                  placeholder="Mission goal..."
                />
                <select
                  value={schedInterval}
                  onChange={(e) => setSchedInterval(Number(e.target.value))}
                  className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs"
                >
                  <option value={60}>Every 1 Hour</option>
                  <option value={1440}>Every Day (24h)</option>
                  <option value={10080}>Every Week</option>
                </select>
                <button onClick={handleCreateSchedule} className="bg-cyan-600 hover:bg-cyan-500 px-4 py-2 rounded-lg text-xs font-semibold">
                  + Add Schedule
                </button>
              </div>
              <input
                value={webhookUrl}
                onChange={(e) => setWebhookUrl(e.target.value)}
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs"
                placeholder="Auto-send results to Webhook URL (Google Sheets Apps Script / Slack / Discord)"
              />

              <div className="space-y-2 pt-2">
                {schedules.map((s) => (
                  <div key={s.id} className="bg-slate-950 border border-slate-800 rounded-lg p-3 flex items-center justify-between text-xs">
                    <div>
                      <div className="font-medium text-slate-200">{s.goal}</div>
                      <div className="text-slate-400">
                        Every {s.interval_minutes} min • Next run: {s.next_run_at} • Last run: {s.last_run_at || "Pending"}
                      </div>
                    </div>
                    <button
                      onClick={async () => { await fetch(`${API}/api/schedules/${s.id}`, { method: "DELETE" }); refreshSavedData(); }}
                      className="bg-slate-800 hover:bg-rose-600 p-1.5 rounded-lg"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                ))}
              </div>
            </div>

            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-2 text-xs text-slate-300">
              <h3 className="font-semibold text-amber-300 flex items-center gap-2"><FileText className="w-4 h-4" /> 1-Minute Google Sheets Connection (No OAuth Needed)</h3>
              <p>1. Open any Google Sheet → <strong>Extensions → Apps Script</strong>, paste this code, and click <strong>Deploy → New deployment → Web App (Anyone)</strong>:</p>
              <pre className="bg-slate-950 p-3 rounded-lg border border-slate-800 overflow-x-auto text-[11px] text-cyan-300">{`function doPost(e) {
  var sheet = SpreadsheetApp.getActiveSpreadsheet().getActiveSheet();
  var data = JSON.parse(e.postData.contents);
  data.companies.forEach(function(c) {
    sheet.appendRow([new Date(), c.name, c.category, c.email || "", c.phone || "", c.website]);
  });
  return ContentService.createTextOutput("OK");
}`}</pre>
              <p>2. Paste that Web App URL into the <strong>Webhook URL</strong> box above—BrowserPilot will automatically append rows straight into your Google Sheet!</p>
            </div>
          </section>
        )}
      </div>
    </main>
  );
}
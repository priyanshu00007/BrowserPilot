"use client";

import React, { useState, useRef, useEffect } from "react";
import {
  Play, Square, Download, Bot, Globe, CheckCircle2, FileText, Loader2,
  Sparkles, BarChart3, History, Bookmark, Clock, Send, Trash2, Eye,
  RotateCcw, Settings, Wrench, Sun, Moon, Zap, Search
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

interface ToolItem {
  id: string;
  name: string;
  category: string;
  mode: string;
  url_template: string;
  how_to: string;
}

interface MissionHistory {
  id: number;
  goal: string;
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

const SHORTCUTS = [
  { label: "Active Hiring (Naukri / Wellfound)", prompt: "Find 10 software companies actively hiring in Ahmedabad on Naukri, Internshala, Wellfound, and Glassdoor with contact details." },
  { label: "Google Maps B2B Leads", prompt: "Find 10 software agencies and IT companies in Ahmedabad on Google Maps and Justdial with phone numbers and emails." },
  { label: "SaaS & Funded Startups", prompt: "Find 10 B2B SaaS and AI startups in India from Product Hunt, YC, and SoftwareSuggest with websites and categories." },
  { label: "IT Agencies (Clutch / GoodFirms)", prompt: "Find 10 top software development companies in Ahmedabad from Clutch and GoodFirms with verified emails." },
];

const API = "http://localhost:8000";

export default function BrowserPilotPage() {
  const [dark, setDark] = useState(true);
  const [tab, setTab] = useState<"mission" | "tools" | "history" | "playbooks" | "schedules" | "settings">("mission");

  const [goal, setGoal] = useState(SHORTCUTS[0].prompt);
  const [target, setTarget] = useState(5);
  const [webhookUrl, setWebhookUrl] = useState("");
  const [running, setRunning] = useState(false);
  const [activeAgent, setActiveAgent] = useState("");
  const [logs, setLogs] = useState<string[]>([]);
  const [screenshot, setScreenshot] = useState<string | null>(null);
  const [companies, setCompanies] = useState<Company[]>([]);
  const [visitedUrls, setVisitedUrls] = useState<string[]>([]);
  const [report, setReport] = useState<StructuredReport | null>(null);

  const [toolsList, setToolsList] = useState<ToolItem[]>([]);
  const [toolCats, setToolCats] = useState<string[]>(["All"]);
  const [selectedCat, setSelectedCat] = useState("All");
  const [toolSearch, setToolSearch] = useState("");

  const [historyList, setHistoryList] = useState<MissionHistory[]>([]);
  const [playbooks, setPlaybooks] = useState<Playbook[]>([]);
  const [schedules, setSchedules] = useState<Schedule[]>([]);
  const [schedInterval, setSchedInterval] = useState(1440);

  // Settings state
  const [firecrawlKey, setFirecrawlKey] = useState("");
  const [aiProvider, setAiProvider] = useState("ollama");
  const [ollamaModel, setOllamaModel] = useState("qwen2.5:3b");
  const [installedModels, setInstalledModels] = useState<string[]>([]);
  const [pullModelName, setPullModelName] = useState("qwen3:1.7b");
  const [pullStatus, setPullStatus] = useState("");
  const [cloudUrl, setCloudUrl] = useState("https://generativelanguage.googleapis.com/v1beta/openai/");
  const [cloudKey, setCloudKey] = useState("");
  const [cloudModel, setCloudModel] = useState("gemini-2.5-flash");
  const [headless, setHeadless] = useState(true);
  const [toast, setToast] = useState("");

  const esRef = useRef<EventSource | null>(null);

  const notify = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(""), 3500);
  };

  const loadAll = async () => {
    try {
      const [tRes, mRes, pRes, sRes, setRes, oRes] = await Promise.all([
        fetch(`${API}/api/tools`),
        fetch(`${API}/api/missions`),
        fetch(`${API}/api/playbooks`),
        fetch(`${API}/api/schedules`),
        fetch(`${API}/api/settings`),
        fetch(`${API}/api/ollama/models`),
      ]);
      if (tRes.ok) {
        const td = await tRes.json();
        setToolsList(td.tools);
        setToolCats(td.categories);
      }
      if (mRes.ok) setHistoryList((await mRes.json()).missions);
      if (pRes.ok) setPlaybooks((await pRes.json()).playbooks);
      if (sRes.ok) setSchedules((await sRes.json()).schedules);
      if (setRes.ok) {
        const st = await setRes.json();
        setFirecrawlKey(st.firecrawl_api_key || "");
        setAiProvider(st.ai_provider || "ollama");
        setOllamaModel(st.ollama_model || "qwen2.5:3b");
        setCloudUrl(st.cloud_base_url || "");
        setCloudKey(st.cloud_api_key || "");
        setCloudModel(st.cloud_model || "");
        setHeadless(st.headless !== false);
      }
      if (oRes.ok) setInstalledModels((await oRes.json()).models || []);
    } catch {
      // Backend offline
    }
  };

  useEffect(() => { loadAll(); }, []);

  const startMission = (overrideGoal?: string, playbookId?: number, overrideTarget?: number, overrideWebhook?: string) => {
    const activeGoal = overrideGoal ?? goal;
    const activeTarget = overrideTarget ?? target;
    const activeHook = overrideWebhook ?? webhookUrl;

    setTab("mission");
    setLogs([]);
    setCompanies([]);
    setVisitedUrls([]);
    setReport(null);
    setScreenshot(null);
    setRunning(true);
    setActiveAgent("supervisor");

    const params = new URLSearchParams({ goal: activeGoal, target: String(activeTarget) });
    if (playbookId) params.set("playbook_id", String(playbookId));
    if (activeHook.trim()) params.set("webhook_url", activeHook.trim());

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
        loadAll();
      }
    };

    es.onerror = () => {
      es.close();
      setRunning(false);
      setActiveAgent("");
    };
  };

  const stopMission = () => {
    esRef.current?.close();
    setRunning(false);
    setActiveAgent("");
  };

  const saveSettings = async () => {
    await fetch(`${API}/api/settings`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        firecrawl_api_key: firecrawlKey,
        ai_provider: aiProvider,
        ollama_model: ollamaModel,
        cloud_base_url: cloudUrl,
        cloud_api_key: cloudKey,
        cloud_model: cloudModel,
        headless,
      }),
    });
    notify("Settings saved live! Ready for next Launch.");
  };

  const pullOllamaModel = () => {
    if (!pullModelName.trim()) return;
    setPullStatus(`Starting download: ${pullModelName}...`);
    const es = new EventSource(`${API}/api/ollama/pull?model=${encodeURIComponent(pullModelName.trim())}`);
    es.onmessage = (e) => {
      const d = JSON.parse(e.data);
      if (d.error) {
        setPullStatus(`Error: ${d.error}`);
        es.close();
      } else {
        setPullStatus(`${d.status} (${d.percent || 0}%)`);
        if (d.done) {
          es.close();
          notify(`Downloaded ${pullModelName}!`);
          loadAll();
        }
      }
    };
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
    a.download = "browserpilot_leads.csv";
    a.click();
  };

  const bgMain = dark ? "bg-black text-zinc-100" : "bg-white text-zinc-900";
  const card = dark ? "bg-zinc-950 border-zinc-800" : "bg-zinc-50 border-zinc-200";
  const subCard = dark ? "bg-black border-zinc-800" : "bg-white border-zinc-200";
  const inputCls = dark
    ? "bg-black border-zinc-800 text-zinc-100 placeholder-zinc-600 focus:border-white"
    : "bg-white border-zinc-300 text-zinc-900 placeholder-zinc-400 focus:border-black";
  const muted = dark ? "text-zinc-400" : "text-zinc-600";

  const filteredTools = toolsList.filter(
    (t) =>
      (selectedCat === "All" || t.category === selectedCat) &&
      (t.name.toLowerCase().includes(toolSearch.toLowerCase()) ||
        t.how_to.toLowerCase().includes(toolSearch.toLowerCase()))
  );

  return (
    <main className={`min-h-screen p-5 transition-colors ${bgMain}`}>
      <div className="max-w-7xl mx-auto space-y-5">
        {/* Top Bar */}
        <header className={`flex flex-wrap items-center justify-between gap-4 border-b pb-4 ${dark ? "border-zinc-800" : "border-zinc-200"}`}>
          <div className="flex items-center gap-3">
            <div className={`p-2 rounded-lg border ${card}`}>
              <Bot className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-xl font-bold tracking-tight">BrowserPilot V3 Pro</h1>
              <p className={`text-xs ${muted}`}>{toolsList.length} Built-in Tools • Playwright + Firecrawl + Local/Cloud AI</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {[
              { id: "mission", label: "Mission", icon: Globe },
              { id: "tools", label: `Tools (${toolsList.length})`, icon: Wrench },
              { id: "history", label: `History (${historyList.length})`, icon: History },
              { id: "playbooks", label: `Playbooks (${playbooks.length})`, icon: Bookmark },
              { id: "schedules", label: `Schedules (${schedules.length})`, icon: Clock },
              { id: "settings", label: "Settings", icon: Settings },
            ].map((t) => {
              const Icon = t.icon;
              const active = tab === t.id;
              return (
                <button
                  key={t.id}
                  onClick={() => setTab(t.id as typeof tab)}
                  className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
                    active
                      ? dark ? "bg-white text-black border-white" : "bg-black text-white border-black"
                      : `${card} ${muted} hover:opacity-80`
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" /> {t.label}
                </button>
              );
            })}
            <button
              onClick={() => setDark(!dark)}
              title="Toggle True Black / White Theme"
              className={`p-2 rounded-lg border ${card}`}
            >
              {dark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
        </header>

        {toast && (
          <div className={`px-4 py-2 rounded-lg text-xs font-medium border ${dark ? "bg-zinc-900 border-zinc-700 text-white" : "bg-zinc-900 text-white"}`}>
            {toast}
          </div>
        )}

        {/* TAB 1: MISSION CONTROL */}
        {tab === "mission" && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-2">
              <span className={`text-xs font-semibold flex items-center gap-1 ${muted}`}>
                <Zap className="w-3.5 h-3.5" /> Shortcuts:
              </span>
              {SHORTCUTS.map((s, i) => (
                <button
                  key={i}
                  onClick={() => setGoal(s.prompt)}
                  className={`text-xs px-3 py-1 rounded-full border transition ${card} hover:opacity-80`}
                >
                  {s.label}
                </button>
              ))}
            </div>

            <section className={`border rounded-xl p-4 space-y-3 ${card}`}>
              <div className="flex flex-col md:flex-row gap-3">
                <input
                  value={goal}
                  onChange={(e) => setGoal(e.target.value)}
                  disabled={running}
                  className={`flex-1 border rounded-lg px-4 py-2.5 text-sm focus:outline-none ${inputCls}`}
                />
                <select
                  value={target}
                  onChange={(e) => setTarget(Number(e.target.value))}
                  disabled={running}
                  className={`border rounded-lg px-3 py-2.5 text-sm ${inputCls}`}
                >
                  <option value={5}>Target: 5</option>
                  <option value={10}>Target: 10</option>
                  <option value={20}>Target: 20</option>
                </select>
                {!running ? (
                  <button
                    onClick={() => startMission()}
                    className={`flex items-center justify-center gap-2 px-5 py-2.5 rounded-lg text-sm font-semibold ${
                      dark ? "bg-white text-black hover:bg-zinc-200" : "bg-black text-white hover:bg-zinc-800"
                    }`}
                  >
                    <Play className="w-4 h-4" /> Launch
                  </button>
                ) : (
                  <button onClick={stopMission} className="flex items-center justify-center gap-2 bg-red-600 text-white px-5 py-2.5 rounded-lg text-sm font-semibold">
                    <Square className="w-4 h-4" /> Stop
                  </button>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <input
                  value={webhookUrl}
                  onChange={(e) => setWebhookUrl(e.target.value)}
                  placeholder="Optional Webhook URL (Google Sheets Apps Script, Slack, Discord)..."
                  className={`flex-1 min-w-[240px] border rounded-lg px-3 py-1.5 text-xs focus:outline-none ${inputCls}`}
                />
                {companies.length > 0 && (
                  <>
                    <button
                      onClick={async () => {
                        if (!webhookUrl.trim()) return notify("Enter a Webhook URL first.");
                        const r = await fetch(`${API}/api/webhook/send`, {
                          method: "POST",
                          headers: { "Content-Type": "application/json" },
                          body: JSON.stringify({ webhook_url: webhookUrl, goal, companies, report }),
                        });
                        notify((await r.json()).message || "Sent!");
                      }}
                      className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border ${card}`}
                    >
                      <Send className="w-3.5 h-3.5" /> Webhook
                    </button>
                    <button
                      onClick={async () => {
                        const name = prompt("Playbook name:", goal.slice(0, 35));
                        if (!name) return;
                        await fetch(`${API}/api/playbooks`, {
                          method: "POST",
                          headers: { "Content-Type": "application/json" },
                          body: JSON.stringify({ name, goal, urls: Array.from(new Set(visitedUrls)) }),
                        });
                        notify("Playbook saved!");
                        loadAll();
                      }}
                      className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border ${card}`}
                    >
                      <Bookmark className="w-3.5 h-3.5" /> Save Playbook
                    </button>
                    <button onClick={downloadCSV} className="flex items-center gap-1.5 bg-emerald-600 text-white px-3 py-1.5 rounded-lg text-xs font-medium">
                      <Download className="w-3.5 h-3.5" /> CSV ({companies.length})
                    </button>
                  </>
                )}
              </div>
            </section>

            <section className="grid grid-cols-2 md:grid-cols-6 gap-2">
              {AGENTS.map((a) => {
                const isAct = activeAgent === a.id;
                return (
                  <div
                    key={a.id}
                    className={`p-2.5 rounded-lg border text-center text-xs font-medium flex items-center justify-center gap-2 ${
                      isAct
                        ? dark ? "bg-white text-black border-white" : "bg-black text-white border-black"
                        : `${card} ${muted}`
                    }`}
                  >
                    {isAct && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                    {a.label}
                  </div>
                );
              })}
            </section>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
              <div className={`border rounded-xl p-4 flex flex-col h-80 ${card}`}>
                <h2 className="text-xs font-semibold uppercase tracking-wider mb-2 flex items-center gap-2">
                  <Eye className="w-4 h-4" /> Live Browser Preview
                </h2>
                <div className={`flex-1 rounded-lg border flex items-center justify-center overflow-hidden ${subCard}`}>
                  {screenshot ? (
                    <img src={`data:image/jpeg;base64,${screenshot}`} alt="Browser" className="w-full h-full object-contain" />
                  ) : (
                    <span className={`text-xs ${muted}`}>Browser preview appears during navigation (or toggle Visible Window in Settings)</span>
                  )}
                </div>
              </div>

              <div className={`border rounded-xl p-4 flex flex-col h-80 ${card}`}>
                <h2 className="text-xs font-semibold uppercase tracking-wider mb-2 flex items-center gap-2">
                  <Globe className="w-4 h-4" /> Live Agent & Tool Stream
                </h2>
                <div className={`flex-1 overflow-y-auto font-mono text-xs space-y-1 p-3 rounded-lg border ${subCard}`}>
                  {logs.length === 0 && <span className={muted}>Ready to launch...</span>}
                  {logs.map((l, i) => <div key={i}>{l}</div>)}
                </div>
              </div>
            </div>

            <div className={`border rounded-xl p-4 ${card}`}>
              <h2 className="text-xs font-semibold uppercase tracking-wider mb-3 flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-500" /> Verified Companies ({companies.length})
              </h2>
              <div className="overflow-auto max-h-80">
                <table className="w-full text-left text-xs">
                  <thead className={`border-b ${dark ? "border-zinc-800 text-zinc-400" : "border-zinc-200 text-zinc-600"}`}>
                    <tr>
                      <th className="py-2 pr-3">Company</th>
                      <th className="py-2 pr-3">Category</th>
                      <th className="py-2 pr-3">Email / Phone</th>
                      <th className="py-2">Website</th>
                    </tr>
                  </thead>
                  <tbody className={`divide-y ${dark ? "divide-zinc-900" : "divide-zinc-200"}`}>
                    {companies.map((c, i) => (
                      <tr key={i}>
                        <td className="py-2.5 pr-3 font-medium">{c.name}</td>
                        <td className="py-2.5 pr-3"><span className={`px-2 py-0.5 rounded border ${subCard}`}>{c.category}</span></td>
                        <td className="py-2.5 pr-3">
                          <div>{c.email || "—"}</div>
                          <div className={muted}>{c.phone || ""}</div>
                        </td>
                        <td className="py-2.5">
                          <a href={c.website} target="_blank" rel="noreferrer" className="underline">{c.website}</a>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {report && (
              <section className={`border rounded-xl p-5 space-y-4 ${card}`}>
                <div className="flex items-center gap-2 font-bold text-base">
                  <Sparkles className="w-4 h-4" /> {report.title}
                </div>
                <p className={`text-sm ${muted}`}>{report.executive_summary}</p>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                  <div className={`p-3 rounded-lg border space-y-1.5 ${subCard}`}>
                    <h3 className="font-semibold uppercase flex items-center gap-1"><BarChart3 className="w-3.5 h-3.5" /> Categories</h3>
                    {report.category_breakdown.map((b, i) => (
                      <div key={i} className="flex justify-between"><span>{b.category}</span><span className="font-bold">{b.count}</span></div>
                    ))}
                  </div>
                  <div className={`p-3 rounded-lg border space-y-1.5 ${subCard}`}>
                    <h3 className="font-semibold uppercase">Key Findings</h3>
                    <ul className="list-disc list-inside space-y-1">{report.key_findings.map((f, i) => <li key={i}>{f}</li>)}</ul>
                  </div>
                  <div className={`p-3 rounded-lg border space-y-1.5 ${subCard}`}>
                    <h3 className="font-semibold uppercase">Recommendations</h3>
                    <ul className="list-disc list-inside space-y-1">{report.recommendations.map((r, i) => <li key={i}>{r}</li>)}</ul>
                  </div>
                </div>
              </section>
            )}
          </div>
        )}

        {/* TAB 2: 108+ TOOLS & KNOWLEDGE BASE */}
        {tab === "tools" && (
          <section className="space-y-4">
            <div className={`border rounded-xl p-4 flex flex-col md:flex-row gap-3 ${card}`}>
              <div className="flex-1 relative">
                <Search className={`w-4 h-4 absolute left-3 top-2.5 ${muted}`} />
                <input
                  value={toolSearch}
                  onChange={(e) => setToolSearch(e.target.value)}
                  placeholder="Search 108+ tools (LinkedIn, Naukri, Google Maps, Clutch, YC...)"
                  className={`w-full border rounded-lg pl-9 pr-3 py-2 text-xs ${inputCls}`}
                />
              </div>
              <div className="flex flex-wrap gap-1.5">
                {toolCats.map((cat) => (
                  <button
                    key={cat}
                    onClick={() => setSelectedCat(cat)}
                    className={`px-2.5 py-1.5 rounded-lg text-xs border ${
                      selectedCat === cat
                        ? dark ? "bg-white text-black border-white" : "bg-black text-white border-black"
                        : `${subCard} ${muted}`
                    }`}
                  >
                    {cat}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {filteredTools.map((t) => (
                <div key={t.id} className={`border rounded-xl p-4 flex flex-col justify-between space-y-3 ${card}`}>
                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-sm">{t.name}</span>
                      <span className={`text-[10px] px-2 py-0.5 rounded border uppercase ${subCard}`}>{t.mode}</span>
                    </div>
                    <div className={`text-[11px] font-mono break-all ${muted}`}>{t.url_template}</div>
                    <p className="text-xs leading-relaxed">{t.how_to}</p>
                  </div>
                  <button
                    onClick={() => {
                      setGoal(`Use ${t.name} to find 10 companies or jobs in Ahmedabad with contact info.`);
                      setTab("mission");
                    }}
                    className={`w-full py-1.5 rounded-lg text-xs font-medium border ${
                      dark ? "bg-white text-black hover:bg-zinc-200" : "bg-black text-white hover:bg-zinc-800"
                    }`}
                  >
                    Use This Tool
                  </button>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* TAB 3: HISTORY */}
        {tab === "history" && (
          <section className={`border rounded-xl p-5 space-y-3 ${card}`}>
            <h2 className="text-sm font-semibold">Saved Mission History (SQLite)</h2>
            {historyList.length === 0 && <p className={`text-xs ${muted}`}>No saved missions yet.</p>}
            {historyList.map((m) => (
              <div key={m.id} className={`border rounded-lg p-3 flex items-center justify-between gap-4 ${subCard}`}>
                <div>
                  <div className="text-sm font-medium">{m.goal}</div>
                  <div className={`text-xs ${muted}`}>{m.created_at} • {m.companies.length} verified</div>
                </div>
                <button
                  onClick={() => {
                    setGoal(m.goal); setCompanies(m.companies); setVisitedUrls(m.visited_urls);
                    setReport(m.structured_report); setTab("mission");
                  }}
                  className={`px-3 py-1.5 rounded-lg text-xs font-medium ${dark ? "bg-white text-black" : "bg-black text-white"}`}
                >
                  Load
                </button>
              </div>
            ))}
          </section>
        )}

        {/* TAB 4: PLAYBOOKS */}
        {tab === "playbooks" && (
          <section className={`border rounded-xl p-5 space-y-3 ${card}`}>
            <h2 className="text-sm font-semibold">Saved Playbooks (Fast Replay Without Re-Searching)</h2>
            {playbooks.length === 0 && <p className={`text-xs ${muted}`}>Run a mission and click &quot;Save Playbook&quot; to create one.</p>}
            {playbooks.map((p) => (
              <div key={p.id} className={`border rounded-lg p-4 flex items-center justify-between gap-4 ${subCard}`}>
                <div>
                  <div className="text-sm font-medium">{p.name}</div>
                  <div className={`text-xs ${muted} mt-1`}>{p.urls.length} saved URLs • Created {p.created_at}</div>
                </div>
                <div className="flex gap-2">
                  <button onClick={() => startMission(p.goal, p.id)} className="bg-emerald-600 text-white px-3 py-1.5 rounded-lg text-xs flex items-center gap-1.5 font-medium">
                    <RotateCcw className="w-3.5 h-3.5" /> Replay Now
                  </button>
                  <button onClick={async () => { await fetch(`${API}/api/playbooks/${p.id}`, { method: "DELETE" }); loadAll(); }} className="p-1.5 rounded-lg border border-zinc-700 hover:bg-red-600 hover:text-white">
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </section>
        )}

        {/* TAB 5: SCHEDULES & GOOGLE SHEETS */}
        {tab === "schedules" && (
          <section className="space-y-5">
            <div className={`border rounded-xl p-5 space-y-4 ${card}`}>
              <h2 className="text-sm font-semibold">Schedule Recurring Autonomous Runs</h2>
              <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
                <input
                  value={goal}
                  onChange={(e) => setGoal(e.target.value)}
                  className={`md:col-span-2 border rounded-lg px-3 py-2 text-xs ${inputCls}`}
                  placeholder="Mission goal..."
                />
                <select
                  value={target}
                  onChange={(e) => setTarget(Number(e.target.value))}
                  className={`border rounded-lg px-3 py-2 text-xs ${inputCls}`}
                >
                  <option value={5}>Target: 5</option>
                  <option value={10}>Target: 10</option>
                  <option value={20}>Target: 20</option>
                </select>
                <select
                  value={schedInterval}
                  onChange={(e) => setSchedInterval(Number(e.target.value))}
                  className={`border rounded-lg px-3 py-2 text-xs ${inputCls}`}
                >
                  <option value={60}>Every 1 Hour</option>
                  <option value={1440}>Every Day (24h)</option>
                  <option value={10080}>Every Week</option>
                </select>
                <button
                  onClick={async () => {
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
                    notify("Schedule created!");
                    loadAll();
                  }}
                  className={`px-4 py-2 rounded-lg text-xs font-semibold ${dark ? "bg-white text-black hover:bg-zinc-200" : "bg-black text-white hover:bg-zinc-800"}`}
                >
                  + Add Schedule
                </button>
              </div>

              <input
                value={webhookUrl}
                onChange={(e) => setWebhookUrl(e.target.value)}
                className={`w-full border rounded-lg px-3 py-2 text-xs ${inputCls}`}
                placeholder="Auto-send results to Webhook URL (Google Sheets Apps Script / Slack / Discord)"
              />

              <div className="space-y-2 pt-2">
                {schedules.length === 0 && <p className={`text-xs ${muted}`}>No active schedules yet. Add one above!</p>}
                {schedules.map((s) => (
                  <div key={s.id} className={`border rounded-lg p-3 flex flex-wrap items-center justify-between gap-3 text-xs ${subCard}`}>
                    <div>
                      <div className="font-medium">{s.goal}</div>
                      <div className={muted}>
                        Target: {s.target_count} • Every {s.interval_minutes} min • Next run: {s.next_run_at} • Last run: {s.last_run_at || "Pending"}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => startMission(s.goal, undefined, s.target_count, s.webhook_url || "")}
                        className="bg-emerald-600 text-white px-3 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1"
                      >
                        <Play className="w-3 h-3" /> Run Now
                      </button>
                      <button
                        onClick={async () => { await fetch(`${API}/api/schedules/${s.id}`, { method: "DELETE" }); loadAll(); }}
                        className="p-1.5 rounded-lg border border-zinc-700 hover:bg-red-600 hover:text-white"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className={`border rounded-xl p-5 space-y-2 text-xs ${card}`}>
              <h3 className="font-semibold flex items-center gap-2"><FileText className="w-4 h-4" /> 1-Minute Google Sheets Connection (No OAuth Needed)</h3>
              <p className={muted}>1. Open any Google Sheet → <strong>Extensions → Apps Script</strong>, paste this code, and click <strong>Deploy → New deployment → Web App (Anyone)</strong>:</p>
              <pre className={`p-3 rounded-lg border overflow-x-auto text-[11px] font-mono ${subCard}`}>{`function doPost(e) {
  var sheet = SpreadsheetApp.getActiveSpreadsheet().getActiveSheet();
  var data = JSON.parse(e.postData.contents);
  data.companies.forEach(function(c) {
    sheet.appendRow([new Date(), c.name, c.category, c.email || "", c.phone || "", c.website]);
  });
  return ContentService.createTextOutput("OK");
}`}</pre>
              <p className={muted}>2. Paste that Web App URL into the <strong>Webhook URL</strong> box above—BrowserPilot will automatically append rows straight into your Google Sheet!</p>
            </div>
          </section>
        )}

        {/* TAB 6: SETTINGS */}
        {tab === "settings" && (
          <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className={`border rounded-xl p-5 space-y-4 ${card}`}>
              <h2 className="text-sm font-semibold">API Keys, AI Provider & Browser Mode</h2>

              <div className="space-y-1">
                <label className={`text-xs ${muted}`}>Firecrawl API Key (from firecrawl.dev)</label>
                <input value={firecrawlKey} onChange={(e) => setFirecrawlKey(e.target.value)} placeholder="fc-..." className={`w-full border rounded-lg px-3 py-2 text-xs ${inputCls}`} />
              </div>

              <div className="space-y-1">
                <label className={`text-xs ${muted}`}>AI Engine Mode</label>
                <select value={aiProvider} onChange={(e) => setAiProvider(e.target.value)} className={`w-full border rounded-lg px-3 py-2 text-xs ${inputCls}`}>
                  <option value="ollama">Local Ollama (Free / GTX 1650)</option>
                  <option value="cloud">Cloud AI (Gemini / OpenAI / Groq / OpenRouter)</option>
                </select>
              </div>

              {aiProvider === "ollama" ? (
                <div className="space-y-1">
                  <label className={`text-xs ${muted}`}>Active Local Ollama Model</label>
                  <select value={ollamaModel} onChange={(e) => setOllamaModel(e.target.value)} className={`w-full border rounded-lg px-3 py-2 text-xs ${inputCls}`}>
                    {[ollamaModel, ...installedModels.filter((m) => m !== ollamaModel)].map((m) => (
                      <option key={m} value={m}>{m}</option>
                    ))}
                  </select>
                </div>
              ) : (
                <div className="space-y-2">
                  <input value={cloudUrl} onChange={(e) => setCloudUrl(e.target.value)} placeholder="OpenAI-compatible Base URL" className={`w-full border rounded-lg px-3 py-2 text-xs ${inputCls}`} />
                  <input value={cloudKey} onChange={(e) => setCloudKey(e.target.value)} type="password" placeholder="Cloud API Key" className={`w-full border rounded-lg px-3 py-2 text-xs ${inputCls}`} />
                  <input value={cloudModel} onChange={(e) => setCloudModel(e.target.value)} placeholder="Model (e.g. gemini-2.5-flash, gpt-4o-mini)" className={`w-full border rounded-lg px-3 py-2 text-xs ${inputCls}`} />
                </div>
              )}

              <label className="flex items-center gap-2 text-xs cursor-pointer pt-1">
                <input type="checkbox" checked={!headless} onChange={(e) => setHeadless(!e.target.checked)} />
                <span>Show Live Playwright Browser Window directly on desktop</span>
              </label>

              <button
                onClick={saveSettings}
                className={`w-full py-2.5 rounded-lg text-xs font-semibold ${dark ? "bg-white text-black hover:bg-zinc-200" : "bg-black text-white hover:bg-zinc-800"}`}
              >
                Save Settings (Applies Immediately)
              </button>
            </div>

            <div className={`border rounded-xl p-5 space-y-4 ${card}`}>
              <h2 className="text-sm font-semibold">Download & Manage Ollama Models</h2>
              <p className={`text-xs ${muted}`}>
                Recommended for your 4 GB GTX 1650 VRAM: <code>qwen2.5:3b</code>, <code>qwen3:1.7b</code>, <code>llama3.2:3b</code>.
              </p>

              <div className="flex gap-2">
                <input
                  value={pullModelName}
                  onChange={(e) => setPullModelName(e.target.value)}
                  placeholder="Model tag (e.g. qwen3:1.7b)"
                  className={`flex-1 border rounded-lg px-3 py-2 text-xs ${inputCls}`}
                />
                <button
                  onClick={pullOllamaModel}
                  className={`px-4 py-2 rounded-lg text-xs font-semibold ${dark ? "bg-white text-black" : "bg-black text-white"}`}
                >
                  Download Model
                </button>
              </div>

              {pullStatus && (
                <div className={`p-3 rounded-lg border font-mono text-xs ${subCard}`}>{pullStatus}</div>
              )}

              <div className="space-y-1.5">
                <div className={`text-xs font-semibold ${muted}`}>Installed Local Models ({installedModels.length}):</div>
                <div className="flex flex-wrap gap-2">
                  {installedModels.map((m) => (
                    <span key={m} className={`text-xs px-2.5 py-1 rounded border ${subCard}`}>{m}</span>
                  ))}
                </div>
              </div>
            </div>
          </section>
        )}
      </div>
    </main>
  );
}
"use client";

import React, { useState, useRef } from "react";
import { Play, Square, Download, Bot, Globe, CheckCircle2, FileText, Loader2 } from "lucide-react";

interface Company {
  name: string;
  website: string;
  email: string | null;
  phone: string | null;
  address: string | null;
  category: string;
  verified: boolean;
}

const AGENTS = [
  { id: "supervisor", label: "Supervisor" },
  { id: "research", label: "Research" },
  { id: "navigate", label: "Navigation" },
  { id: "form_fill", label: "Form-Fill" },
  { id: "extract", label: "Extraction" },
  { id: "verify", label: "Verification" },
];

export default function BrowserPilotPage() {
  const [goal, setGoal] = useState(
    "Find 20 software companies in Ahmedabad, collect their contact information, categorize them and prepare a report."
  );
  const [target, setTarget] = useState(5);
  const [running, setRunning] = useState(false);
  const [activeAgent, setActiveAgent] = useState("");
  const [logs, setLogs] = useState<string[]>([]);
  const [companies, setCompanies] = useState<Company[]>([]);
  const [report, setReport] = useState("");
  const esRef = useRef<EventSource | null>(null);

  const startMission = () => {
    setLogs([]);
    setCompanies([]);
    setReport("");
    setRunning(true);
    setActiveAgent("supervisor");

    const url = `http://localhost:8000/api/stream?goal=${encodeURIComponent(goal)}&target=${target}`;
    const es = new EventSource(url);
    esRef.current = es;

    es.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.active_agent) setActiveAgent(data.active_agent);
      if (data.log) setLogs((prev) => [...prev, data.log]);
      if (data.companies) setCompanies(data.companies);
      if (data.final_report) setReport(data.final_report);
      if (data.done) {
        es.close();
        setRunning(false);
        setActiveAgent("");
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
    setLogs((prev) => [...prev, "[System] Stopped by user."]);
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
    a.download = "browserpilot_qwen_results.csv";
    a.click();
  };

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100 p-6">
      <div className="max-w-6xl mx-auto space-y-6">
        <header className="flex items-center justify-between border-b border-slate-800 pb-4">
          <div className="flex items-center gap-3">
            <Bot className="w-8 h-8 text-cyan-400" />
            <div>
              <h1 className="text-2xl font-bold">BrowserPilot</h1>
              <p className="text-xs text-slate-400">100% Local Autonomous Agents (Playwright + Qwen 2.5 3B)</p>
            </div>
          </div>
          {companies.length > 0 && (
            <button
              onClick={downloadCSV}
              className="flex items-center gap-2 bg-emerald-600 hover:bg-emerald-500 px-4 py-2 rounded-lg text-sm font-medium"
            >
              <Download className="w-4 h-4" /> Export CSV ({companies.length})
            </button>
          )}
        </header>

        <section className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3">
          <label className="text-xs uppercase tracking-wider text-slate-400 font-semibold">Mission Goal</label>
          <div className="flex flex-col md:flex-row gap-3">
            <input
              value={goal}
              onChange={(e) => setGoal(e.target.value)}
              disabled={running}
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
              <button
                onClick={startMission}
                className="flex items-center justify-center gap-2 bg-cyan-600 hover:bg-cyan-500 px-5 py-2.5 rounded-lg text-sm font-semibold"
              >
                <Play className="w-4 h-4" /> Launch
              </button>
            ) : (
              <button
                onClick={stopMission}
                className="flex items-center justify-center gap-2 bg-rose-600 hover:bg-rose-500 px-5 py-2.5 rounded-lg text-sm font-semibold"
              >
                <Square className="w-4 h-4" /> Stop
              </button>
            )}
          </div>
        </section>

        <section className="grid grid-cols-2 md:grid-cols-6 gap-2">
          {AGENTS.map((agent) => {
            const isActive = activeAgent === agent.id;
            return (
              <div
                key={agent.id}
                className={`p-3 rounded-lg border text-center text-xs font-medium flex items-center justify-center gap-2 ${
                  isActive
                    ? "bg-cyan-950/60 border-cyan-400 text-cyan-300"
                    : "bg-slate-900 border-slate-800 text-slate-400"
                }`}
              >
                {isActive && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                {agent.label}
              </div>
            );
          })}
        </section>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 flex flex-col h-96">
            <h2 className="text-sm font-semibold text-slate-300 mb-3 flex items-center gap-2">
              <Globe className="w-4 h-4 text-cyan-400" /> Live Agent Stream
            </h2>
            <div className="flex-1 overflow-y-auto font-mono text-xs space-y-1.5 text-slate-300 bg-slate-950 p-3 rounded-lg">
              {logs.length === 0 && <span className="text-slate-600">Ready to run locally on Qwen...</span>}
              {logs.map((log, i) => (
                <div key={i}>{log}</div>
              ))}
            </div>
          </div>

          <div className="lg:col-span-2 bg-slate-900 border border-slate-800 rounded-xl p-4 flex flex-col h-96">
            <h2 className="text-sm font-semibold text-slate-300 mb-3 flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400" /> Verified Companies ({companies.length})
            </h2>
            <div className="flex-1 overflow-auto">
              <table className="w-full text-left text-xs">
                <thead className="text-slate-400 border-b border-slate-800 sticky top-0 bg-slate-900">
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
                      <td className="py-2.5 pr-3">
                        <span className="px-2 py-0.5 rounded bg-slate-800 text-cyan-300">{c.category}</span>
                      </td>
                      <td className="py-2.5 pr-3 text-slate-300">
                        <div>{c.email || "—"}</div>
                        <div className="text-slate-500">{c.phone || ""}</div>
                      </td>
                      <td className="py-2.5">
                        <a href={c.website} target="_blank" rel="noreferrer" className="text-cyan-400 hover:underline truncate block max-w-[180px]">
                          {c.website}
                        </a>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        {report && (
          <section className="bg-slate-900 border border-slate-800 rounded-xl p-5">
            <h2 className="text-sm font-semibold text-slate-300 mb-3 flex items-center gap-2">
              <FileText className="w-4 h-4 text-amber-400" /> Executive Report
            </h2>
            <pre className="whitespace-pre-wrap text-xs text-slate-300 font-sans leading-relaxed bg-slate-950 p-4 rounded-lg border border-slate-800">
              {report}
            </pre>
          </section>
        )}
      </div>
    </main>
  );
}
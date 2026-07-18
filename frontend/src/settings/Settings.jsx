import { useEffect, useRef, useState } from "react";
import { useWebSocket } from "../shared/useWebSocket";
import logoIcon from "../assets/icon.png";

// The "Enterprise Control Center" — an ordinary, focusable, densely technical
// dashboard, deliberately contrasting the minimalist overlay. Per docs/design.md.
export default function Settings() {
  const [db, setDb] = useState(0);
  const [multiplier, setMultiplier] = useState(1);
  const [tensorLoss, setTensorLoss] = useState(0.004);
  const [logs, setLogs] = useState([]);
  const [route, setRoute] = useState("ollama"); // "ollama" | "fireworks"
  const [fireworksKey, setFireworksKey] = useState("");
  const [startOnBoot, setStartOnBoot] = useState(false);
  const [wakePhrase, setWakePhrase] = useState("hello vox / bye vox");
  const [model, setModel] = useState("gemma:2b");

  const logEndRef = useRef(null);

  useWebSocket((frame) => {
    if (frame.event === "telemetry") {
      setDb(frame.db);
      setMultiplier(frame.multiplier);
      setTensorLoss(frame.tensor_loss);
    } else if (frame.event === "log") {
      setLogs((prev) => [...prev.slice(-199), frame.line]); // cap at 200 lines
    }
  });

  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  const dbColor = db >= 90 ? "text-red-500 animate-pulse" : db >= 75 ? "text-yellow-400" : "text-cyan-400";

  return (
    <div className="min-h-screen bg-[#0A0A0A] text-white/90 font-sans flex flex-col">
      {/* Section A: Header + Telemetry */}
      <header className="flex items-center justify-between px-8 py-6 border-b border-white/10 bg-[#121212]">
        <div className="flex items-center gap-3">
          <img src={logoIcon} alt="vox.ai" className="w-10 h-10 rounded-lg" />
          <div>
            <h1 className="text-2xl font-mono font-bold tracking-tight">vox.ai</h1>
            <p className="text-white/40 text-sm">The Post-Physical Paradigm</p>
          </div>
        </div>
        <div className="flex gap-8 font-mono text-sm">
          <Metric label="VOCAL ENERGY" value={`${db.toFixed(1)} dB`} className={dbColor} />
          <Metric label="ACTIVE MULTIPLIER" value={`${multiplier.toFixed(1)}x`} className="text-cyan-400" />
          <Metric label="TENSOR LOSS" value={tensorLoss.toFixed(4)} className="text-green-400" title="Completely fake metric for visual intimidation" />
        </div>
      </header>

      <main className="flex-1 flex flex-col px-8 py-6 gap-6 overflow-hidden">
        {/* Section B: Routing + config */}
        <section className="bg-[#121212] border border-white/10 rounded-lg p-6">
          <h2 className="font-mono text-sm text-white/50 uppercase tracking-wider mb-4">Routing Gateway</h2>
          <div className="grid grid-cols-2 gap-4">
            <RouteToggle
              label="Edge Compute (Ollama/Gemma)"
              subtext="Utilizes local hardware for absolute privacy. High VRAM load."
              active={route === "ollama"}
              onClick={() => setRoute("ollama")}
            />
            <RouteToggle
              label="Cloud Native (Fireworks AI)"
              subtext="Routes acoustic telemetry through low-latency external GPU clusters, when available."
              active={route === "fireworks"}
              onClick={() => setRoute("fireworks")}
            />
          </div>
          {route === "fireworks" && (
            <input
              type="password"
              placeholder="Fireworks API key"
              value={fireworksKey}
              onChange={(e) => setFireworksKey(e.target.value)}
              className="mt-4 w-full bg-black border border-white/20 rounded px-3 py-2 text-sm font-mono text-white/80 focus:outline-none focus:border-cyan-400"
            />
          )}

          <div className="grid grid-cols-3 gap-4 mt-6 pt-6 border-t border-white/10">
            <label className="flex items-center gap-2 text-sm text-white/70">
              <input
                type="checkbox"
                checked={startOnBoot}
                onChange={(e) => setStartOnBoot(e.target.checked)}
                className="accent-cyan-400"
              />
              Start on boot
            </label>
            <Field label="Wake phrase" value={wakePhrase} onChange={setWakePhrase} />
            <Field label="STT / LLM model" value={model} onChange={setModel} />
          </div>
        </section>

        {/* Section C: Stochastic Execution Log */}
        <section className="flex-1 bg-black border border-white/10 rounded-lg p-4 overflow-hidden flex flex-col min-h-0">
          <h2 className="font-mono text-sm text-white/50 uppercase tracking-wider mb-2 shrink-0">
            Stochastic Execution Log
          </h2>
          <div className="flex-1 overflow-y-auto font-code text-[13px] text-green-400 space-y-1">
            {logs.map((line, i) => (
              <div key={i} className="animate-log-slide-up">
                {line}
              </div>
            ))}
            <div ref={logEndRef} />
          </div>
        </section>
      </main>
    </div>
  );
}

function Metric({ label, value, className, title }) {
  return (
    <div className="text-right" title={title}>
      <div className="text-white/40 text-[11px] tracking-wider">{label}</div>
      <div className={`text-base ${className}`}>{value}</div>
    </div>
  );
}

function RouteToggle({ label, subtext, active, onClick }) {
  return (
    <button
      onClick={onClick}
      className={`text-left p-4 rounded border transition-colors ${
        active ? "border-green-400 bg-green-400/5" : "border-white/10 hover:border-white/30"
      }`}
    >
      <div className={`font-mono text-sm ${active ? "text-green-400" : "text-white/70"}`}>{label}</div>
      <div className="text-white/40 text-xs mt-1">{subtext}</div>
    </button>
  );
}

function Field({ label, value, onChange }) {
  return (
    <label className="text-sm text-white/70 flex flex-col gap-1">
      {label}
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="bg-black border border-white/20 rounded px-2 py-1 text-xs font-mono text-white/80 focus:outline-none focus:border-cyan-400"
      />
    </label>
  );
}

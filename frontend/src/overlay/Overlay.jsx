import { useEffect, useRef, useState } from "react";
import { useWebSocket } from "../shared/useWebSocket";

// States per docs/design.md: DORMANT (invisible), ENGAGED (glass pill, cyan aura,
// pulsing waveform), EXECUTION (flash on injection), DISENGAGED (red, fade out).
export default function Overlay() {
  const [state, setState] = useState("DORMANT");
  const [flashKey, setFlashKey] = useState(null);
  const [db, setDb] = useState(0);
  const [disengaging, setDisengaging] = useState(false);
  const flashTimer = useRef(null);
  const disengageTimer = useRef(null);
  const prevState = useRef("DORMANT");

  const { send } = useWebSocket((frame) => {
    if (frame.event === "state") {
      // Backend only knows DORMANT/ENGAGED/PROCESSING. The red fade-out on "bye
      // vox" (ENGAGED -> DORMANT) is a purely client-side transitional render —
      // hold the pill visible with disengage styling for one animation beat
      // before actually collapsing to invisible.
      if (prevState.current === "ENGAGED" && frame.state === "DORMANT") {
        setDisengaging(true);
        clearTimeout(disengageTimer.current);
        disengageTimer.current = setTimeout(() => setDisengaging(false), 300); // design.md: 300ms
      }
      prevState.current = frame.state;
      setState(frame.state);
    } else if (frame.event === "typed") {
      setFlashKey(frame.key);
      clearTimeout(flashTimer.current);
      flashTimer.current = setTimeout(() => setFlashKey(null), 400); // design.md: 400ms recovery
    } else if (frame.event === "telemetry") {
      setDb(frame.db);
    }
  });

  useEffect(() => {
    const off = window.voxBridge?.onManualToggle(() => {
      send(state === "DORMANT" ? "engage" : "disengage");
    });
    return off;
  }, [state, send]);

  if (state === "DORMANT" && !disengaging) {
    return <div className="w-screen h-screen" />; // fully invisible pill
  }

  const isExecuting = !!flashKey;
  const isDisengaging = disengaging;

  return (
    <div className="w-screen h-screen flex items-center justify-center">
      <div
        className={`
          w-[320px] h-[80px] rounded-full flex items-center gap-3 px-6
          bg-[rgba(15,15,15,0.9)] border
          transition-all duration-300
          ${isExecuting ? "border-cyan-400 shadow-[0_0_24px_4px_rgba(0,255,255,0.5)]" : "border-white/10"}
          ${isDisengaging ? "border-red-400/40 scale-95 opacity-0" : "opacity-100 scale-100"}
          animate-slide-up
        `}
      >
        <Waveform db={db} active={state === "ENGAGED" || isExecuting} />
        <span className="font-mono text-[13px] tracking-wide text-white/90 whitespace-nowrap">
          {isExecuting ? `[ INJECTING: ${flashKey.toUpperCase()} ]` : "TYPEWRITER MODE: ENGAGED"}
        </span>
      </div>
    </div>
  );
}

function Waveform({ db, active }) {
  // Idle independent oscillation per design.md; reactive spike snaps toward 24px on loud input.
  const spike = Math.min(1, Math.max(0, (db - 40) / 50)); // 0..1 scaled from ~40-90dB
  const bars = [
    { base: 8, amp: 4, dur: "1.2s" },
    { base: 11, amp: 5, dur: "0.8s" },
    { base: 7, amp: 3, dur: "1.5s" },
  ];
  return (
    <div className="flex items-end gap-1 h-6">
      {bars.map((b, i) => (
        <span
          key={i}
          className="w-1 rounded-full bg-green-400"
          style={{
            height: `${Math.max(b.base, spike * 24)}px`,
            animation: active ? `vox-bar-pulse ${b.dur} ease-in-out infinite` : "none",
            boxShadow: active ? "0 0 6px rgba(74, 222, 128, 0.7)" : "none",
          }}
        />
      ))}
    </div>
  );
}

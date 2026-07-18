import { useEffect, useRef, useState } from "react";

// Connects to the Python backend bridge on :8080 and reconnects on drop.
// `onFrame` is called with every parsed JSON event frame.
export function useWebSocket(onFrame) {
  const [connected, setConnected] = useState(false);
  const wsRef = useRef(null);
  const onFrameRef = useRef(onFrame);
  onFrameRef.current = onFrame;

  useEffect(() => {
    let cancelled = false;
    let retryTimer = null;

    function connect() {
      const ws = new WebSocket("ws://localhost:8080");
      wsRef.current = ws;

      ws.onopen = () => !cancelled && setConnected(true);
      ws.onclose = () => {
        if (cancelled) return;
        setConnected(false);
        retryTimer = setTimeout(connect, 1000);
      };
      ws.onerror = () => ws.close();
      ws.onmessage = (event) => {
        try {
          const frame = JSON.parse(event.data);
          onFrameRef.current?.(frame);
        } catch {
          // ignore malformed frames
        }
      };
    }

    connect();
    return () => {
      cancelled = true;
      clearTimeout(retryTimer);
      wsRef.current?.close();
    };
  }, []);

  function send(cmd) {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ cmd }));
    }
  }

  return { connected, send };
}

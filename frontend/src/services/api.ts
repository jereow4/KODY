import axios from "axios";

const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";

export async function generateImage(payload: { prompt: string; width: number; height: number; model: string; async_task?: boolean; streaming?: boolean }) {
  const resp = await axios.post(`${API_BASE}/v1/generate`, {
    prompt: payload.prompt,
    width: payload.width,
    height: payload.height,
    model: payload.model,
    async_task: payload.async_task ?? false,
    streaming: payload.streaming ?? false
  }, { timeout: 120000 });
  return resp.data;
}

export async function getTaskStatus(taskId: string) {
  const resp = await axios.get(`${API_BASE}/v1/tasks/${taskId}`, { timeout: 30000 });
  return resp.data;
}

export function connectTaskWebSocket(taskId: string, onMessage: (data: any) => void) {
  const base = import.meta.env.VITE_API_WS_BASE || "ws://localhost:8000";
  const ws = new WebSocket(`${base.replace(/^http/, "ws")}/v1/stream/${taskId}`);
  ws.onopen = () => console.log("ws open");
  ws.onmessage = (ev) => {
    try {
      const data = JSON.parse(ev.data);
      onMessage(data);
    } catch (e) {
      onMessage({ raw: ev.data });
    }
  };
  ws.onclose = () => console.log("ws closed");
  ws.onerror = (e) => console.error("ws error", e);
  return ws;
}
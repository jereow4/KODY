import React, { useState, useEffect } from "react";
import { generateImage, getTaskStatus, connectTaskWebSocket } from "../services/api";

interface Props {
  setImageData: (b64: string | null) => void;
  setLoading: (v: boolean) => void;
}

export default function PromptForm({ setImageData, setLoading }: Props) {
  const [prompt, setPrompt] = useState("");
  const [width, setWidth] = useState(512);
  const [height, setHeight] = useState(512);
  const [model, setModel] = useState("fast");
  const [asyncTask, setAsyncTask] = useState(true);
  const [streaming, setStreaming] = useState(true);
  const [taskId, setTaskId] = useState<string | null>(null);

  useEffect(() => {
    if (!taskId) return;
    setLoading(true);
    let cancelled = false;
    let ws: WebSocket | null = null;

    if (streaming) {
      ws = connectTaskWebSocket(taskId, (data: any) => {
        if (data.type === "preview" && data.image_base64) {
          setImageData(data.image_base64);
        }
        if (data.type === "final" && data.image_base64) {
          setImageData(data.image_base64);
          setLoading(false);
        }
      });
    }

    // Polling fallback for final result if web socket not used
    const poll = async () => {
      while (!cancelled) {
        try {
          const status = await getTaskStatus(taskId);
          if (status && status.image_base64) {
            setImageData(status.image_base64);
            setLoading(false);
            break;
          }
        } catch (e) {
          // ignore
        }
        await new Promise((r) => setTimeout(r, 1500));
      }
    };
    poll();

    return () => {
      cancelled = true;
      if (ws) ws.close();
    };
  }, [taskId]);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setImageData(null);
    setTaskId(null);
    try {
      const resp = await generateImage({ prompt, width, height, model, async_task: asyncTask, streaming });
      if (asyncTask) {
        setTaskId(resp.task_id);
      } else {
        if (resp.image_base64) setImageData(resp.image_base64);
      }
    } catch (err) {
      alert("Generation failed: " + (err as Error).message);
      setLoading(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <textarea
        className="w-full border rounded p-2"
        rows={3}
        placeholder="Enter a prompt..."
        value={prompt}
        onChange={(e) => setPrompt(e.target.value)}
      />
      <div className="flex gap-2 items-center">
        <select value={model} onChange={(e) => setModel(e.target.value)} className="border rounded p-2">
          <option value="fast">Fast</option>
          <option value="hq">High quality</option>
        </select>
        <input type="number" value={width} onChange={(e) => setWidth(Number(e.target.value))} className="border rounded p-2 w-28" />
        <input type="number" value={height} onChange={(e) => setHeight(Number(e.target.value))} className="border rounded p-2 w-28" />
        <label className="flex items-center gap-2 ml-2">
          <input type="checkbox" checked={asyncTask} onChange={(e) => setAsyncTask(e.target.checked)} />
          Async
        </label>
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={streaming} onChange={(e) => setStreaming(e.target.checked)} />
          Streaming
        </label>
        <button className="ml-auto bg-blue-600 text-white px-4 py-2 rounded">Generate</button>
      </div>
    </form>
  );
}
/* Kid Globe News — on-device English speech recognition (Whisper tiny.en, or base.en with ?m=base).
   Used for 🎤 follow-read when the browser has no working speech service (e.g. tablets without Google).
   Everything is loaded from this website: no other site is contacted. */
import { pipeline, env } from "./transformers.min.js";

const here = new URL("./", import.meta.url).href;
const MODEL = new URL(import.meta.url).searchParams.get("m") === "base" ? "whisper-base.en" : "whisper-tiny.en"; // worker.js?m=base
env.allowRemoteModels = false;
env.allowLocalModels = true;
env.localModelPath = new URL(here).pathname; // a path, not a full URL: transformers.js skips local-file checks for http(s) URLs
env.useBrowserCache = false;   // the site's service worker already caches these files
env.useWasmCache = false;
env.backends.onnx.wasm.wasmPaths = { mjs: here + "ort-wasm-simd-threaded.jsep.mjs", wasm: here + "ort-wasm-simd-threaded.jsep.wasm" };
env.backends.onnx.wasm.numThreads = 1; // GitHub Pages cannot enable cross-origin isolation, so no threads
env.backends.onnx.wasm.proxy = false;

let asr = null, loading = null;
const files = {};
function progress(p) {
  if (p.status === "progress" && p.file) { files[p.file] = [p.loaded || 0, p.total || 0]; }
  else if (p.status === "done" && p.file && files[p.file]) { files[p.file][0] = files[p.file][1]; }
  else return;
  let a = 0, b = 0; for (const [l, t] of Object.values(files)) { a += l; b += t; }
  postMessage({ type: "progress", loaded: a, total: b });
}
function load() {
  if (!loading) loading = (async () => {
    const t0 = performance.now();
    asr = await pipeline("automatic-speech-recognition", MODEL, { dtype: "q8", device: "wasm", progress_callback: progress });
    // warm up once so the first real answer is quick
    await asr(new Float32Array(16000));
    postMessage({ type: "ready", ms: Math.round(performance.now() - t0) });
  })().catch(err => { loading = null; postMessage({ type: "error", where: "load", message: String(err && err.message || err) }); throw err; });
  return loading;
}
let queue = Promise.resolve(); // one recognition at a time (live preview + final answer share the model)
self.onmessage = e => {
  const m = e.data || {};
  if (m.type === "load") { load().catch(() => {}); return; }
  if (m.type === "run") {
    queue = queue.then(async () => {
      try {
        await load();
        const t0 = performance.now();
        const out = await asr(m.audio, { return_timestamps: false });
        postMessage({ type: "result", id: m.id, text: (out && out.text || "").trim(), ms: Math.round(performance.now() - t0) });
      } catch (err) { postMessage({ type: "error", where: "run", id: m.id, message: String(err && err.message || err) }); }
    });
  }
};

// UI thread: never does heavy computation. It only posts data to the worker.
const runButton = document.querySelector<HTMLButtonElement>('#run')!;
const out = document.querySelector<HTMLPreElement>('#out')!;

const worker = new Worker(new URL('./worker.ts', import.meta.url), { type: 'module' });

worker.onmessage = (event: MessageEvent<{ ms: number; checksum: number }>) => {
  const { ms, checksum } = event.data;
  out.textContent = `Worker + WASM 完成\n耗时: ${ms.toFixed(2)} ms\n校验和: ${checksum.toFixed(3)}`;
  runButton.disabled = false;
};

worker.onerror = (event) => {
  out.textContent = `Worker 错误: ${event.message}`;
  runButton.disabled = false;
};

runButton.addEventListener('click', () => {
  runButton.disabled = true;
  out.textContent = '计算中…';
  const n = 1_000_000;
  // Transferable ArrayBuffer: zero-copy handoff to the worker.
  const data = new Float64Array(n);
  for (let i = 0; i < n; i++) data[i] = i * 0.5;
  worker.postMessage({ buffer: data.buffer, n }, [data.buffer]);
});

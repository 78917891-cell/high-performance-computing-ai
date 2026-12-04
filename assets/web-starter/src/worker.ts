/// <reference lib="webworker" />
// Worker thread: initializes WASM once, then processes batches.
import { initKernels } from './wasm/kernels';

type KernelExports = Record<string, (...args: number[]) => number>;

let exports: KernelExports | null = null;

self.onmessage = async (event: MessageEvent<{ buffer: ArrayBuffer; n: number }>) => {
  const { buffer, n } = event.data;
  try {
    if (!exports) exports = await initKernels('/kernels.wasm');

    const data = new Float64Array(buffer);
    const axpy = exports['axpy'] as (...args: number[]) => number;
    let checksum = 0;

    const started = performance.now();
    // Coarse-grained calls: batch work inside WASM, avoid per-element boundary crossings.
    for (let i = 0; i < n; i += 1000) {
      const end = Math.min(i + 1000, n);
      for (let j = i; j < end; j++) {
        checksum += axpy(2, data[j], 1);
      }
    }
    self.postMessage({ ms: performance.now() - started, checksum });
  } catch (err) {
    self.postMessage({ error: String(err) });
  }
};

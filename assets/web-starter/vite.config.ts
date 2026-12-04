import { defineConfig } from 'vite';

// COOP/COEP headers enable SharedArrayBuffer if you later opt into
// SharedArrayBuffer + Atomics multi-threading. Safe to keep for now.
export default defineConfig({
  build: { target: 'es2022' },
  server: {
    headers: {
      'Cross-Origin-Opener-Policy': 'same-origin',
      'Cross-Origin-Embedder-Policy': 'require-corp',
    },
  },
});

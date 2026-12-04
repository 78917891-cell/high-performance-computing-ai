// TypeScript 薄壳：只负责加载 WASM 并把控制权交给 Rust。
// 业务逻辑、状态、计算、DOM 事件与渲染全部在 rust/src/lib.rs 中实现。
import init, { App } from './wasm/perf_web_core';

await init();
new App().mount();

# Web 高性能构建手册（Rust-first）

目标：**用性能最高的语言实现网站**——Rust 承担全部业务逻辑、状态、算法与渲染内容，编译为 WebAssembly；TypeScript 退化为仅负责 WASM 初始化与 DOM 挂载的薄壳；绝不阻塞主线程。

## 1. 强制默认技术栈

| 层 | 选择 | 理由 |
| --- | --- | --- |
| 业务逻辑 / 状态 / 算法 | **Rust** → WASM | 性能最高、内存安全、可跨 Web/桌面复用 |
| DOM 绑定 / 事件 / 渲染内容 | **Rust**（web-sys） | 连 UI 控制流也在 Rust，TS 不写业务逻辑 |
| TypeScript 薄壳 | 约 5 行 | 只做 `init()` 与 `App.mount()` |
| GPU 并行 | WGSL (WebGPU) | 由 Rust 管理资源，不退回 JS |
| 构建 | wasm-pack + Vite | release 配置 LTO/opt-level=3 |
| 调度 | Web Worker / transferable ArrayBuffer | 长任务移出主线程 |

**例外**（必须在回复中说明）：DOM/CSS 动画等浏览器原生表现层；用户明确要求保留的既有 JS 生态集成。

## 2. 何时 Rust-first（何时可降级）

**必须 Rust-first**：用户要求"性能最高/正式实现"、计算密集应用、需要跨 Web/桌面复用核心、已有 Rust 团队或资产。

**可降级为 TS 主导**：DOM 密集且无计算热点、纯 CRUD、用户明确要求保留既有 JS 架构。降级时需说明性能取舍。

**内置 kernel 编译器不是"性能最高"方案**：它只用于无工具链时的教学/验证，不得作为正式交付。

## 3. 跨语言边界规则（关键）

1. 一次调用传输大块数据，禁止循环里逐元素跨界。
2. Rust 侧用 slice 视图操作 WASM 线性内存，避免来回复制。
3. 长任务放进 Worker，用 `postMessage` 传 transferable ArrayBuffer，零拷贝。
4. `wasm-bindgen` 暴露粗粒度 API（一次处理整批数据），不要细粒度单点函数。
5. 预分配 buffer 复用，避免频繁分配触发 WASM 内存增长。

## 4. Rust-first 架构

```
index.html（最小壳）
  └─ src/main.ts（5 行）
       ├─ await init()          // 加载 WASM
       └─ new App().mount()     // 控制权交给 Rust
            └─ rust/src/lib.rs   // 状态、事件绑定、渲染、计算全部在此
                 └─ rust/src/kernel.rs  // 纯计算内核 + 单元测试
```

`mount()` 用 `web_sys` 在 Rust 内查询元素、绑定 click 事件、写回结果。TypeScript 侧没有任何业务代码。

## 5. 两种编译路径

### 路径 A：Rust-first（正式路径，默认）

```bash
python scripts/init_rust_project.py ./my-fast-site
python scripts/setup_rust_toolchain.py --check
python scripts/setup_rust_toolchain.py --install --yes   # 仅在缺失且磁盘足够时
cd ./my-fast-site
npm install && npm run build && npm run dev
```

`npm run build` 内部执行 `wasm-pack build rust --target web --out-dir ../src/wasm --release`，再 `tsc` + `vite build`。

手动单次编译：
```bash
python scripts/compiler.py check
python scripts/compiler.py wasm --crate ./rust --target web --release --out ./src/wasm
python scripts/compiler.py build --crate ./rust --tsconfig ./tsconfig.json
```

### 路径 B：内置 kernel 编译器（零依赖 fallback）

无需 Rust、无需联网，把 JSON DSL 表达式直接编译成可运行的 `.wasm`：
```bash
python scripts/wasm_kernel.py --example > kernels.json
python scripts/wasm_kernel.py kernels.json -o public/kernels.wasm --gen-ts src/wasm/kernels.ts
```

默认嵌入 URL `/kernels.wasm`（对应 Vite `public/`）。Git Bash / MSYS 下覆盖时用 `//kernels.wasm`，避免单斜杠被改写成 Windows 路径。

DSL：
```json
{
  "kernels": [
    { "name": "axpy", "params": ["a", "x", "y"], "expr": "a*x + y" },
    { "name": "norm", "params": ["x", "y"], "expr": "sqrt(x^2 + y^2)" }
  ]
}
```
支持 `+ - * / ^`（`^` 仅非负整数常量指数）、一元负号、`sqrt/abs/neg/min/max`，全部 f64。

## 6. 项目初始化

- **正式**：`python scripts/init_rust_project.py ./my-fast-site` → 复制 `assets/rust-web-starter/`（Rust 主体 + 5 行 TS 薄壳 + `.gitignore`）。
- **原型**：`python scripts/init_project.py ./prototype` → 复制 `assets/web-starter/`（零依赖 WASM 内核 + Worker 调度）。

## 7. 性能验证清单

- [ ] `cargo test --manifest-path rust/Cargo.toml` 全绿（手工独立核算期望值）
- [ ] `npm run build` 真实退出码 0
- [ ] Lighthouse / Performance panel 确认主线程长任务消失
- [ ] WASM gzip 后体积合理（release + LTO）
- [ ] benchmark 对比纯 JS 实现，确认净收益
- [ ] 跨边界调用次数已压到最少
- [ ] 用 Node.js 或浏览器实跑 WASM 核对数值（axpy(2,3,4)=10、norm2(3,4)=5）
- [ ] 所有失败如实以 RED + 真实退出码报告，不掩盖

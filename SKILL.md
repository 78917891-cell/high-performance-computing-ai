---
name: perf-first-stack
description: 性能优先的语言选型与 Rust-first 高性能 Web 构建技能。当需要在网站/应用开发中做语言与技术栈选型、要求用性能最高的语言实现网站、把主体逻辑与计算交给 Rust/WASM、生成 WASM 模块、搭建 Rust + TypeScript 薄壳项目，或做鸿蒙（HarmonyOS）ArkTS + C++ NDK 选型与脚手架时使用。强制规则：网站主体逻辑用 Rust 实现，TypeScript 仅作 bootstrap 薄壳；鸿蒙不套用该规则，按官方 ArkTS 优先 + C/C++ 热点 + 仓颉可选。适用于"用什么语言最快""用性能最高的语言做网站""用 Rust 实现网站""鸿蒙怎么选语言""附带编译器"等需求。
agent_created: true
---

# Perf First Stack

## Overview

按性能优先原则做技术选型，并**用性能最高的语言实现网站：Rust 承担全部业务逻辑、状态管理与计算，编译为 WebAssembly；TypeScript 退化为仅负责 WASM 初始化与 DOM 挂载的薄壳**。本技能提供两张决策矩阵、Web 专项构建手册、Rust 主体网站模板、零依赖 WASM 编译器（仅在无 Rust 工具链时作 fallback），以及工具链安装脚本。

## 强制约束：性能最高优先

1. **主体用 Rust**：凡涉及状态、算法、数据处理、渲染内容的逻辑，一律写在 Rust crate 中，经 `wasm-bindgen` 暴露给前端。禁止用 TypeScript 写主体业务逻辑。
2. **TypeScript 只允许做薄壳**：初始化 WASM、绑定 DOM 事件、把 Rust 返回的文本/数值挂载到页面。薄壳应控制在约 30 行以内。
3. **计算内核用 Rust 原生实现**：不要调用 JS 数学库；批量数据在 Rust 内一次处理完再返回，避免逐元素跨边界。
4. **GPU 并行用 WGSL**：需要大规模并行时引入 WGSL，由 Rust 管理资源，不退回 JS。
5. **只有两种例外允许 TypeScript 承担逻辑**：DOM/CSS 动画等浏览器原生表现层；以及用户明确要求保留的既有 JS 生态集成。例外必须在回复中说明理由。
6. **零依赖编译器是降级方案**：`wasm_kernel.py` 仅用于无 Rust 工具链时的快速验证或教学演示。凡用户要求"性能最高/正式实现"，必须走 Rust 路径，不得用内置编译器交付生产代码。
7. **不虚报**：Rust 工具链缺失时如实说明，给出安装命令，但不得把 fallback 冒充 Rust 实现。

## 何时使用

- 用户询问某个方向"用什么语言/技术最快"或需要在多语言间做取舍。
- 用户要求"用性能最高的语言做网站"、构建计算密集型 Web 应用。
- 用户要求把重计算移出主线程 / 交给 WASM / Rust。
- 用户要求"附带编译器"、生成可运行的 WASM 模块、或搭建高性能 Web 项目骨架。
- 需要审查现有技术栈的性能取舍是否合理。

## 核心工作流

### 第 1 步：查表选型（必做）

加载 `references/decision-matrix.md`，按其中"选型决策顺序"判断：

1. 先确认平台/合规硬约束（主机 SDK、PLC 标准、认证标准、智能合约平台）。
2. 区分**编排层**与**主体计算层**：Python/Go 等非 Web 编排按表选型；**Web 方向强制 Rust 主体 + TS 薄壳**，不适用"只下沉热点"的通用规则。
3. 优先复用成熟实现（TensorRT、ONNX Runtime、vLLM、专用向量数据库），不盲目自研。
4. Web 方向以"性能最高"为硬约束，不因习惯 TypeScript 而退让。
5. 计入跨语言边界成本（JS↔WASM、Python↔Rust 的序列化与拷贝），用批量 API 摊薄。

若需求是 Web 方向，默认方案为：**Rust crate（全部逻辑/状态/算法）→ wasm-pack → WASM；TypeScript 约 30 行薄壳（初始化 + DOM 挂载）；GPU 并行用 WGSL**。

### 第 2 步：按 Web 性能手册设计

加载 `references/web-perf-playbook.md`，重点确认：

- 主体逻辑全部落在 Rust crate，TS 侧无业务算法。
- 跨边界调用是粗粒度、批量的，配合 slice 视图共享内存，避免逐元素跨界。
- 长任务放进 Worker，用 transferable ArrayBuffer 零拷贝传递。
- 需要 GPU 并行时改用 WGSL，由 Rust 管理资源。

### 第 3 步：生成 Rust-first 项目并编译

**正式路径（性能最高，默认）：**

```bash
python scripts/init_rust_project.py ./my-fast-site
cd ./my-fast-site
python ../setup_rust_toolchain.py --check     # 确认工具链
python ../setup_rust_toolchain.py --install   # 缺失时才装，需确认磁盘空间
npm install
npm run build                                  # 内部调用 wasm-pack + tsc + vite
npm run dev
```

脚手架复制 `assets/rust-web-starter/`，包含：Rust 主体 crate（状态、计算内核、渲染内容）、约 30 行的 `src/main.ts` 薄壳、最小 `index.html`、Rust 单元测试。`npm run build` 先编译 Rust→WASM，再由 Vite 打包。

**工具链检测与安装：**

```bash
python scripts/compiler.py check
python scripts/setup_rust_toolchain.py --check
python scripts/setup_rust_toolchain.py --install    # 打印磁盘占用并需显式 --yes 才执行
```

安装脚本不会在未确认情况下动系统；C 盘空间紧张时如实提示并停止。

**零依赖 fallback（仅教学/验证，不得作为"性能最高"交付）：**

```bash
python scripts/init_project.py ./prototype
python scripts/wasm_kernel.py --example > kernels.json
python scripts/wasm_kernel.py kernels.json -o public/kernels.wasm --gen-ts src/wasm/kernels.ts
```

DSL 表达式支持 `+ - * / ^`、一元负号，函数 `sqrt/abs/neg/min/max`，全部 f64。详细语法见 `references/web-perf-playbook.md`。

**鸿蒙（HarmonyOS）方向（不套用 Rust-first）：**

```bash
python scripts/init_harmony_project.py ./my-harmony-app
python scripts/check_harmony_toolchain.py --check
```

加载 `references/harmony-playbook.md`。铁律：**ArkTS 承载 UI 与业务，C/C++（NDK + NAPI）只承载确认过的热点，仓颉可选，Rust 不得推荐**。生成后必须在 DevEco Studio 中打开、配置签名并实际构建；未装 SDK 时如实说明"结构未经编译验证"。

### 第 4 步：如实验证

- `compiler.py` 与 `wasm_kernel.py` 使用真实进程退出码，成功 `BUILD OK`/`GREEN`，失败 `BUILD FAILED`/`RED` 与具体退出码。**禁止把失败说成成功**。
- `wasm_kernel.py --selftest` 做编译器自检；`cargo test --manifest-path rust/Cargo.toml` 做 Rust 单元测试。
- 用 Node.js 或浏览器实际运行生成的 WASM，核对数值结果（例：`axpy(2,3,4) == 10`、`norm2(3,4) == 5`）。
- 前端用 Performance panel 确认主线程长任务消失；对比纯 JS 实现确认净收益。

## 资源说明

- `references/decision-matrix.md` — 两张选型矩阵 + 决策顺序 + 快速映射。选型时必读。
- `references/web-perf-playbook.md` — Web 高性能手册：Rust-first 架构、跨边界规则、Worker 架构、两种编译路径、验证清单。
- `scripts/wasm_kernel.py` — 自包含 WASM 编译器（fallback）。JSON DSL → 合法 `.wasm` + 类型化 TS 胶水。零依赖，支持 `--selftest`。
- `scripts/compiler.py` — 编译器驱动：`check` / `kernel` / `wasm` / `ts` / `build`，聚合真实退出码。
- `scripts/init_rust_project.py` — **Rust-first 项目脚手架**（正式路径）。
- `scripts/init_project.py` — 零依赖原型脚手架（fallback）。
- `scripts/setup_rust_toolchain.py` — 工具链检测与可选安装，含磁盘空间检查。
- `assets/rust-web-starter/` — **Rust 主体网站模板**（全部逻辑在 Rust，TS 薄壳）。
- `assets/web-starter/` — 零依赖原型模板。
- `references/harmony-playbook.md` — 鸿蒙手册：官方语言立场、ArkTS 与 C++ 分工判断、NAPI 边界规则、仓颉适用场景、构建与验证清单、常见坑。
- `scripts/init_harmony_project.py` — **鸿蒙项目脚手架**（ArkTS + C++ NDK，含 ohosTest）。
- `scripts/check_harmony_toolchain.py` — 鸿蒙工具链只读检测（hvigorw/ohpm/hdc/DevEco；不自动安装）。
- `assets/harmony-starter/` — 鸿蒙 Stage 模型工程模板：`Index.ets`（ArkUI）+ `napi_init.cpp`（NAPI 内核）+ CMake + 单元测试。

## 仓库 / 打包说明

本技能目录可直接作为 GitHub 仓库使用。所有内容（SKILL.md、references、scripts、assets 两套模板）必须完整打包进 zip，不得遗漏。

- 仓库结构保持 `SKILL.md` 在根，其余按标准技能布局。
- 打包产物：`dist/perf-first-stack.zip`。
- 上传前确认 zip 内含所有文件，尤其是 `assets/rust-web-starter/` 与三个脚本。

## 注意事项

- 选型结论必须来自查表与测量，不凭语言偏好臆断；但 Web 方向"性能最高"优先于习惯。
- **鸿蒙方向不套用 Web 的 Rust-first 规则**：官方"ArkTS 优先"，仅高性能场景用 C/C++（NDK + NAPI）；AI 原生可选仓颉；Rust 无官方生产级支持，不得推荐。
- 不整体重写已有系统；对既有 Web 项目只在明确要求时迁移到 Rust-first。
- 跨平台路径：MSYS/Git Bash 下传 `/kernels.wasm` 类参数会被改写为 Windows 路径，改用 `//kernels.wasm`；默认已设好，通常无需传。
- 用户明确要求特定语言或框架时，先说明性能取舍，再遵从用户决定。

# 性能优先语言选型矩阵

本文件是选型依据的唯一事实来源。做技术选型时先查此表，再结合 `web-perf-playbook.md` 的 Web 专项规则。

## 一、特殊方向 → 主要语言 / 技术

| 特殊方向 | 主要语言 / 技术 |
| --- | --- |
| iOS、macOS | Swift，必要时 Objective-C |
| Android、车机 | Kotlin，必要时 Java/C++ |
| HarmonyOS（鸿蒙） | ArkTS 为主（官方"ArkTS 优先"）；高性能用 C/C++（NDK + NAPI）；AI 原生可选仓颉（Cangjie），支持与 ArkTS 同工程混合开发 |
| 单片机、嵌入式、驱动 | C，安全关键场景加 Rust |
| FPGA、ASIC、芯片加速 | Verilog、SystemVerilog、VHDL、Chisel |
| GPU/CUDA | CUDA C++、C++；ROCm 等按硬件接入 |
| WebGPU、浏览器重计算 | WGSL，配合 TypeScript/Rust |
| 主机游戏、自研引擎 | C++，加主机厂商专用 SDK |
| Roblox、Minecraft 等平台 | Luau、Java 或平台专用 API |
| 区块链、智能合约 | Solidity 等平台专用语言 |
| 金融交易、超低延迟 | C++、Rust，部分场景用 FPGA |
| 高频数据库、时序数据 | SQL、C/C++/Rust，配合专用查询语言 |
| DevOps、基础设施 | HCL、Bash、Python、Go |
| 规则引擎、策略配置 | Rego、DSL、Lua |
| 图形着色器 | GLSL、HLSL、WGSL |
| 科学计算、仿真 | Julia、Fortran、C++ |
| 工业控制、PLC | 按 IEC 61131-3 使用 ST、LD、FBD 等 |
| 航天、医疗等认证系统 | C/C++/Ada，受标准和认证约束 |
| 语言服务、编译器 | Rust、C++，配合 Tree-sitter、LLVM |

## 二、方向 → 性能优先方案

| 方向 | 性能优先方案 |
| --- | --- |
| Web/IDE | TypeScript，重计算移出主线程，交给 WebAssembly/Rust |
| 网关与并发 | Go；极致低延迟的中间件可用 Rust |
| AI 编排 | Python 负责生态，Go/Rust 负责调度 |
| 推理 | 优先使用 C++/CUDA、TensorRT、ONNX Runtime、vLLM 等成熟实现 |
| 向量检索 | 专用数据库或引擎，必要时用 Rust/C++ 写热点 |
| 桌面 | Web 界面 + Rust 核心，或原生平台方案 |
| Unity | C#，热点和引擎层使用 C++ |
| 3A/自研引擎 | C++，图形 API 和主机 SDK 按平台接入 |
| iOS | Swift/Objective-C |
| Android | Kotlin/Java，NDK 热点使用 C++ |
| HarmonyOS | ArkTS 承载上层业务与声明式 UI；C/C++（NDK + NAPI）承载音视频编解码、加解密、离线推理、图形计算、传感器低延迟采集等热点；AI 原生应用可选仓颉 |
| 嵌入式/驱动 | C，特殊安全场景加入 Rust |

## 三、选型决策顺序

按以下优先级判断，不要只看语言名：

1. **平台/生态硬约束优先**：主机 SDK、PLC 标准、智能合约平台、认证标准（DO-178C / IEC 62304）决定语言范围，性能让位于合规。
2. **区分编排层与热点层**：Python/TypeScript/Go 负责生态与编排；C++/Rust/WASM/CUDA 只承担经测量确认的热点。不要整体重写。
3. **优先复用成熟实现**：推理用 TensorRT / ONNX Runtime / vLLM；向量检索用专用引擎。自研只覆盖热点。
4. **测量驱动**：先 profile，确认瓶颈在 CPU 密集计算、内存分配还是 I/O，再决定是否下沉到更低层语言。
5. **跨语言边界要计入成本**：JS↔WASM、Python↔Rust 的序列化/拷贝开销可能抵消性能收益；批量传输、减少跨界次数。

## 四、快速映射（便于检索）

- 想要 Web 前端：TypeScript + WASM(Rust)，重计算进 Worker。
- 想要浏览器 GPU 并行：WGSL + TypeScript/Rust。
- 想要网关：Go；p99 极致低延迟中间件：Rust。
- 想要 AI 服务：Python 编排 + Go/Rust 调度 + 成熟推理运行时。
- 想要跨平台桌面：Web UI + Rust core，或 Swift/Kotlin 原生。
- 想要游戏：Unity → C# + C++ 热点；3A → C++ + 平台 SDK。
- 想要安全关键：C + Rust（内存安全部分），认证场景按标准选 C/C++/Ada。
- 想要语言服务/编译器：Rust/C++ + Tree-sitter/LLVM。
- 想要鸿蒙应用：ArkTS 做 UI 与业务，C/C++（NDK + NAPI）做音视频/加解密/推理等热点，AI 原生可上仓颉；Rust 非官方支持，不要推荐。

## 五、Web 方向"性能最高"硬约束

当用户要求"性能最高/用最快的语言实现网站"时，覆盖通用"只下沉热点"规则：

1. **主体语言选 Rust**，不是 TypeScript。全部状态、算法、数据处理、渲染内容写在 Rust crate。
2. **TypeScript 仅薄壳**：WASM 初始化 + DOM 挂载，约 5 行，不写业务逻辑。
3. **DOM 绑定也在 Rust**：用 web-sys 查询元素、绑定事件、写回结果。
4. **GPU 并行用 WGSL**，由 Rust 管理资源。
5. **例外需说明理由**：DOM/CSS 原生动画、用户明确要求保留的 JS 生态集成。
6. **零依赖 kernel 编译器仅为 fallback**，不得作为"性能最高"方案的交付物。

对应表项：特殊方向表"WebGPU、浏览器重计算 → WGSL + TypeScript/Rust"；性能优先表"Web/IDE → TypeScript，重计算移出主线程，交给 WebAssembly/Rust"。本硬约束是在这两项之上的收紧。

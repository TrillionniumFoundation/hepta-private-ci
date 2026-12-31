# NDU 有理盒域单调性：原生组件交付

**唯一一次冻结资格实际通过。** 这份 2003 字节 HIA 源已通过既有直接机器码后端生成 object/ELF，真实完成 9380 次五 u64 ABI 调用，全部与精确有理参考一致；另 32 个 host 拒绝对照没有增加原生派发。独立同行从完整原日志重建了实际输入流、配对及计数，结果一致。没有重跑资格或调整冻结输入。

它补齐的是一个明确数值组件：在已声明的均匀概率、有理 β 和整数盒宽/δ 下，原生判断整个独立坐标盒上的 NDU 条件算子是否保序。它没有计算实际模型 NDU 值，也没有认证真实模型输出、均匀律、浮点 β 上界、Reset、完整费用或金融收益。未改 Runtime PR762、生产指针或任何权重。

## 实际返回与边界

| 项目 | 实际结果 |
| --- | --- |
| 已派发并完成的 ABI | 9380 / 9380 |
| 原日志 | 18760 条，逐 dispatch/return 配对；不是 18760 个实验 |
| 返回 1：满足 profile 判据 | 6022 |
| 返回 0：合法 profile 不满足判据 | 3343 |
| 返回 2：非法原生输入域 | 15 |
| host 类型/宽度/arity 拒绝 | 32，计数未增加；没有逐项 host 日志 |
| n=128，β=1/10，δ=1 | M=10/20/21 通过；M=22/32 不通过 |
| 同 n/δ，保守 β=101/1000 | M=20 通过；M=21 不通过 |
| `(2,5k,6k,3,4)`，k=1…51 | 51 个等号 profile 全部通过 |
| ABI 导出 | 仅 `ndu_box_monotonicity`，五 u64 输入、一个 u64 返回 |

9380 次是参考一致性检查全部成功，不是所有 profile 准入，也不是独立市场样本数。准入必须显式使用 `status == 1`，不允许将非法状态 2 当作真。n=0、过大 u64 等非法输入先返回 2，再无减法或乘法；有效域全部算术 checked。

使用最终数学稿 SHA `12fb844972e1f6b55be82af493f81fec3105423c9430dc60da19531e2e2c6eb8` 的式 (6)：

\[
b^2(n-1)^2M^2\delta\le d^2n^2\delta+d^2(n-1)M^2.
\]

五项声明域为 n∈[1,256]、b∈[0,256]、d∈[1,65535]、M∈[0,256]、δ∈[1,256]。有效域左端小于 2^56、右端小于 2^57。精确 β=b/d 不等于未经绑定的运行时浮点数。Fraction oracle 按归一化式 (2) 计算，没有以 Python 替代原生判决。

## 完整来源

| 工件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| HIA 源 | 2003 | 27fafb7ca2ec3f7286d51aaf27c2d97e8071d94425ff3b84784a3b69f24aa121 |
| 冻结协议 | 6434 | 09f0bb6614034f83e9a00c1be4c02f1a9725d86f5463a043fa36cc3536bc61b7 |
| 实际 qualification | 6661 | 37f5a185a57d2c53c4652e58a33173ca17d040844c6dc21d321d13302e5cc6f0 |
| 原 observations | 2833251 | 9dfd29492342ab0a6bdf68a50da0aaad326a67bc7500712ef275fc86fc73347e |
| observations 无损 gzip | 107670 | 87ee926c8ab514ff62982da370462e6ed4dc9d988ad1f243f1454ace0099a562 |
| ELF shared image | 13728 | 8e1e89768c968ba059f74ba1a28a82ddb440da7820cc6673c07376d5aeb6929f |
| 原 object | 2344 | 7980636ffc14726efc0be157e217e121ca1c497aa1facd3945c6d77ffaa345ce |
| 原 build receipt | 4901 | f8c5a6ad88fcb7fb115ddb745e01f4f34cedba0391eb2082f02aac689bca9ba5 |
| 独立结果审查 | 7339 | f1e46148fa9ba75f36f59a9142521b2052ac4e71c3cbce434182ac023bafe900 |

现有 backend 为 `hepta.hia.program.direct-linux-x86_64.v1`，实际 implementation SHA `b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98`，与协议一致。使用已有 linker，未使用 C/Rust/LLVM 代写此判断。实际 ELF 静态读取确认一个定义导出及 `abort` 导入。core 原文件也完整保留，规范化 core SHA 为 `a15cd2d2fe1d4b1fa14ba081d813b76e1d987eff89ac3ed725e0d10381c6dbb9`。

build receipt 的 `native_emitted_not_executed` 是编译阶段的原始状态，未事后覆盖；后续 qualification 与逐调用原日志绑定同一 ELF 才构成执行证据。冻结数学稿、源码审查和协议的执行前时态同样保持原件，本 README 与实际结果记录后续完成状态。

## 执行和资源

原执行 2026-12-30 06:49 UTC，local session 94375，原终态 exit 0。主进程 CPU 2.119642597 秒，driver wall 2.2207473189992015 秒，最大 RSS 25068 KiB；单 CPU affinity，nice 10。每进程地址空间上限 512 MiB，CPU soft/hard 60/70 秒、wall alarm 180 秒、文件 16 MiB、CORE 0。

主 CPU 不包括 linker 子进程 CPU。没有独立 cgroup OOM 日志，不能填造 cgroup OOM 计数。该时间是小整数组件成本，不是完整模型的推理成本或 WSP 加速比。原工具 initial/terminal、执行命令和 root 批准回执均保留；没有第二次 native 资格。

`RESULT_REVIEW_ZH.md` 与 `INDEPENDENT_LOG_READBACK.public.json` 记录同行对全部 18760 行的只读重聚合、9380 次实际参数流 SHA、状态/分类、18 具名项和 51 等号项核对。同行没有重新运行 corpus、Fraction oracle、编译器或 ELF。32 host 拒绝由原冻结 driver 的断言、结果与 stdout 支持；原始日志没有 32 条逐项 host 事件，交付也不伪造。

## 文件与可复核方式

本完整目录保留所有原文件及未压缩日志。相邻 `_public` 目录逐字复制同一源/协议/数学、source/result 两次审查、root 批准与一次工具回执、core/object/ELF、原 build/qualification 和无损 gzip；仅省去可由 gzip 精确还原的未压缩 observations，原长度/SHA 仍由完整清单承诺。

复核无需重新运行模型或 ABI：解压 gzip，SHA 应为 `9dfd2949…3347e`，长度 2833251；检查 9380 个连续配对和冻结流 `1c88920f…c2e8f2`，再对 core/object/ELF/build/qualification/源清单逐 SHA。若另行复现实验，必须建立新的协议/目录并记录新执行身份，不能覆盖本次已冻结结果。

有限资格不是全部 u64 的机器精化证明，也没有解决真实 y 域、p、β 覆盖或参数依赖条件律的认证。不能把它写成已实现完整 native NDU、正式 MCP 质量 gate、模型提升、可信外部评估或生产恢复。模型、solver、训练、拟合、权重编辑、生产和 Runtime CI 改动均为 0。

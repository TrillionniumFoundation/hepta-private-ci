# WSP 原生组件集成合同（待组合资格）

研究快照 `fc62614161cee1a5cfd8913bfeb848f1140fc8a7`；Runtime 快照 `aa8b72e8fd890363229709cb145a10df9bdcf3f1`。本文新增运行/模型/测试均为 0。

## 已有接口及证据边界

| 组件 | 实际输入→输出 | 当前边界 |
|---|---|---|
| [求解与实存 guard][g] | 固定 TRAIN 的 H/q/parent/μ/RMS→原始解→2×48 小端 F32；`posterior_guard.certify`→354 行包络/预算资格 | H/E 过原 μ、预算 4、中心化、q≥0/反对称；仅限实存字节与旧 TRAIN。 |
| [StrictReceiptBackend][r] | `invoke(lease,function,arguments)` / `scalar_batch`→规范回执或 `NativeReceiptError` | 289 项 host 检查，新增 native=0；仅旧 F32/F64 stage、bounded selector 及 scalar-page，未登记下两项新 ABI。 |
| [NDU 门][n] | `ndu128_q16_buffers(readbuf,mutbuf)`：src=2048B（父/候选各 128 个 f64le），dst=8B | 55 native/52 VM；输出 u64=`status|(Cb<<2)|(Cc<<30)`：1 改善、2 下降、0 不确定、3 无效，仅限该 law 域。 |
| [字段原语][s] | `field96_replace(expected,desired,target)->u32`；三个 buffer 各 384B，前两只读、target 可读写 | 230 native/41 VM/两次同 target 恢复。Core 位：0 成功，1 长度，2 失配，4 desired 非有限，8 current 非有限。 |

原生外部 u64 高/低 32 位分别是 ABI/Core 状态，先核 ABI。field96 要求合法存活、非 alias 分配，调用方串行独占 target、保持输入稳定；预检失败不写，中途故障可能部分写。restore 复制原字节，不减 delta；非有限或半写失配不在保证内。**非 atomic/CAS/crash-safe，仅 384B。**已有 fixture 是旧 parent/旧拒绝字段，新候选尚无组合运行资格。

## 必须绑定的身份

待落实的 owner 绑定清单，非已部署 API：

`op_id、parent_full_sha、owner_generation、field 的 array/archive SHA 与 shape/dtype/写集、task/data/mask/clock/objective/protocol/source SHA、父子 law 顺序/概率/f64le SHA、code artifact/lease generation、quality receipt SHA`。

owner 与 code lease 世代分别精确比较。后者是规范 u64 十进制**字符串**；回执整数拒绝 bool/float。核 artifact id/uri/SHA、termination_confirmed、状态及 buffer 次序/种类；这些不证明 law 来源或模型质量。

线路身份：

- **posterior 字段**：HCSN array SHA `3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff`，EWMA `8bbe7ec9ea32734e398ac07b72245404aad479d8d9bb73e0c20f7aa3d4da8a2e`；原 family PROTOCOL SHA `45bf8fde3283597fc6a6c7981721f36c84b9318ed302ab3f178827a92a852f54`。
- **decoder law**：父 checkpoint SHA `712e4f2632e4a0efa78ad1b3cf5f2d199baaaff5ddf7a43e20872db5f48701ed`；[任务协议](PROTOCOL_ZH.md) SHA `f49a466bc3ad1e8b122cd10eb026d56e16bf769870869a59f18494f0e435404b`；FINITE_LAWS SHA `448c22b723bedcd18fb0b73aa71aeb63f455d41b8104582b98ba438342c4fc50`。候选/输入见 [RESULT](actual/RESULT.json)；逐 law 核 case/parent/split/f64le SHA。

decoder law 为 image64+speech64、均匀 1/128，`Yimage=-.25-MSE`、`Yspeech=-.25-.5*MSE`，`F=mean-.1*(sqrt(1+population_var)-1)`。Y∈[-2.25,-.25]；Q16 阈值 1282 保证 ΔU>1e-8，不确定不接受。**完整 law 资格不能移植至 posterior、Pocket4 或其他模型/任务/概率/目标；384B stage 不适用于此大型 FP64 decoder。**

## 可评审的集成顺序

1. **冻结。** 原 owner 绑定 op_id、parent/head、世代、完整写集、原字节快照、数据暴露和任务门。求解/存储/guard 分别保留来源及拒绝。
2. **隔离 stage。** 调用适用原语，读回全字节核候选 SHA。新增 ABI 须补专属严格回执及组合资格。坏回执维持 unknown/reservation，不能记为已完成拒绝或恢复。
3. **质量。** 受控 runner 从最终候选执行完整模型，产生同任务/输入/时间/mask 的父子 law；数学域相符才调 NDU 门。另核原任务、强基线、保护组、预算与统计合同；不自动授权采用。
4. **决定/恢复。** 原 owner 再核 parent/世代/op_id，提交完整 artifact/head。已知拒绝恢复原快照并核全模型 SHA/输出；UNKNOWN 查询原身份。此组合的 journal、跨进程恢复、并发提交互斥及 installed 链路未闭合。

public-ml 的 source 是独立子进程还是 ipykernel 尚未核实；os.execv→64MiB 监督器须先确认进程隔离，禁止在活 kernel 试探。installed v9 仍 UNKNOWN；组合生产事务及全 HIA 自主 WSP 未闭合。

[g]: positive_belief_residual/joint_positive_v1/README_ZH.md
[r]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/aa8b72e8fd890363229709cb145a10df9bdcf3f1/experiments/weight/hia_native_receipt_20261231_bd719/README_ZH.md
[n]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/aa8b72e8fd890363229709cb145a10df9bdcf3f1/experiments/weight/hia_ndu_gate_20261231_bd7197/README_ZH.md
[s]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/aa8b72e8fd890363229709cb145a10df9bdcf3f1/experiments/weight/hia_field96_stage_restore_20261231_bd7197/README_ZH.md

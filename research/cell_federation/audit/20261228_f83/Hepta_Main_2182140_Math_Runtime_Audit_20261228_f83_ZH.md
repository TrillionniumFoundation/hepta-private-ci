# main 2182140 增量：GPU scan、振荡、HIA 与运行时复审

固定基线为 `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`，审阅终点为 `2182140cc7345f7901e5e6541736449bcb6163ce`。本附录与 editing / encoder 的独立报告配套；其他线程已有实验不计成本轮新执行。

## 1. 完整增量目录

Git compare 返回 300 条文件记录，未列完全部增量。核对两个 root tree 后，只有 research 与 tools 子树不同；codex-rs 和其他根目录项未变。三个相关递归子树均 truncated=false。完整差集为 14 个提交、新增 **412 个文件**，无修改或删除：research 371 个、tools 41 个，Git blob 长度合计 14,913,906 字节。

research 分组为 editing 281、encoder 12、inventory 3、oscillation 7、runtime 56、scan 12。完整清单原件 `MAIN_DELTA_2182140_INVENTORY_V1.json` 为 91,681 字节，SHA-256 `d4488926d008fb65583da008e6b9022a5e2941e2202985ff6aed190d421a7a97`。目录覆盖不等于每行源码的语义证明；实际全文审阅范围由各自 READSET 与本报告列明。

## 2. GPU scan 的收益与范围

[GPU 原报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/research/hcsn_continuation_20261228/scan/GPU_RESULT_ZH.md)记录 AMD Radeon 890M、Python 3.14.4、PyTorch 2.13.0 + ROCm 7.14。API 名为 cuda，硬件不是 NVIDIA。

80 条 qualification 通过；固定四尺寸、四实现、七次正式测量，共 112 次，另有 32 次 warmup。比较的是**给定仿射系数的 scan 前向加一次一阶反向**，中位数如下。

| B / T / D | 顺序 ms | 旧并行 ms | 线性工作量树 ms | 树加手写反向 ms |
|---|---:|---:|---:|---:|
| 2 / 128 / 64 | 32.223 | 5.471 | 9.321 | 5.894 |
| 4 / 512 / 128 | 211.208 | 28.411 | 20.591 | 14.039 |
| 2 / 2048 / 128 | 1385.148 | 66.784 | 30.722 | 20.382 |
| 1 / 8192 / 128 | 10382.479 | 136.837 | 48.450 | 30.581 |

最长尺寸相对旧并行实现约快 4.47 倍，增量设备峰值内存从 288.084 MiB 降到 88.002 MiB；顺序实现约 40 MiB。最短尺寸反而比旧并行实现慢约 7.74%。完整 benchmark wall 为 152.664 s，未完整测量 host 内存。

新树的组合次数少于 2T，工作量从旧构造 O(T log T) 降到 O(T)，并行深度仍为 O(log T)。浮点重排满足给定误差门，不是逐 bit 一致。该计时不含系数形成、稠密投影、完整任务 loss 或 optimizer。手写 adjoint 仍是 BP 实现，不能把结果写成全模型免 BP 或端到端训练快 4.47 倍。

## 3. 振荡器的条件性推导

[振荡 THEORY](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/tools/hcsn/oscillatory_continuation_20261228/THEORY.md)分析两状态、常边界的自主 ODE。Call / Risk 字段来自建模选择，不等于金融原论文 ODE。向量场在有关边界为 C1，未取得 C2；没有硬 reset 或 refractory。

在精确非恒定周期轨道存在、横截条件成立、完整返回映射可微且 `1−R_q≠0` 时，隐函数定理给出局部周期分支。移动截面与事件时间导数都须进入推导，不能只求固定终止时刻的状态导数。

[已执行结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/research/hcsn_continuation_20261228/oscillation/RESULT_ZH.md)有一次约 16.07 s 执行、21 项检查、129 次 IVP、225,066 次 RHS 回调、32 次物理扰动返回。周期约 21.0630535202，横向乘子约 0.5188286885，shooting 残差约 9.77e-11，横截速度约 0.02434279556。忽略事件时间修正会把返回导数误算成约 0.9855891493。

浮点记录未给出周期轨道精确存在的区间证明、全局统一收缩常数或多 cell 同步/学习证明。单点横向乘子不同于一个完整状态域上的统一增益界。

### 与本任务收缩 circuit 的关系

自主周期轨道有中性相位方向。周期为 T 时，轨道每个相位点都是时间 T 流映射的不动点；若该映射在整个状态域严格收缩，不动点唯一，便不可能同时包含非恒定周期轨道。离散严格收缩映射也不能有长度大于一的周期，因为其 k 次迭代仍严格收缩。

因此，本任务 `κ=111/128` 的完整反馈状态收缩结论不能直接套在该自主振荡器上。可研究共同相位之外的横向状态与相对相位，或加入外部时钟/相位锚；每条路线都需重新界定耦合、输入、时延、相位漂移及受检验状态空间。已有记录提供了局部研究对象，尚未完成这项连接。

## 4. HIA 的实际边界

[运行时记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/research/hcsn_continuation_20261228/runtime/README_ZH.md)确认选定 direct-linux-x86_64.v1 Core v1–v9 有 54 个整数、布尔和借用字节操作。历史 F64 字节事务不等于 F64 算术；另一条 Rust F32 API 声明也不是这条 HIA 路线的新执行证据。

固定 Q24 renewal 内核已有 **6,426 个状态对、12,852 个标量返回、25,706 条日志**，driver wall 14.511 s，逐项符合冻结整数参考。这项实际运行与新 exp 方案分开。

[native exp THEORY](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2182140cc7345f7901e5e6541736449bcb6163ce/tools/hcsn/native_exp_20261228/THEORY.md)给出 u64 区间算法：Q24 输入 x∈[0,16]，先令 y=x/64，以七阶下界、八阶上界和定向整数舍入形成区间，再做六次平方。Q30 尺度下初始宽度至多 2，最终至多 191，中点误差至多 96/Q；实数输入先舍入成 Q24 时，还要加输入误差 1/(2S)。给定中间整数小于 2^63，越域应拒绝。

固定提交有源码、推导和预声明协议；本次未取得新 exp 原生执行回执。它不覆盖矩阵、RMS、sigmoid 或 divided difference，不能当作浮点 HCSN profile 的完整替换。

## 5. 对剩余工作的影响

GPU scan 提供了长序列内核优化；HIA renewal 提供了明确整数内核的同语义证据；振荡推导补上了事件时间和移动边界导数。三者的数值域、成本范围和稳定性对象不同。后续集成应保留这些身份，并在完整 cell 输入输出和真实任务上评价收益。目前这些结果都未证明自动形成新 foundation model 或独立可结算的 useful-work。

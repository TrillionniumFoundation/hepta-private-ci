# HX / renewal / theta memory 的 HIA 接口规格

日期：2026-12-29。**状态：待实现的集成规格，不是已实现或已部署能力。**
固定仓库基线为 `26b5b860643ba82f8ce475b364257d4a92e355b2`。本次只读核对 7 个源码/证据文件，并重新调用连接服务的 `hia_describe(manifest/backend)`、`hia_read`；没有构建、原生执行或修改运行时。完整回执与文件身份见 [HIA_INTEGRATION_EVIDENCE_20261229.json](HIA_INTEGRATION_EVIDENCE_20261229.json)。

后续主干已记录软件 F64 GEMM 和显式 SSE2 scalar/GEMM profile 的实际执行进展，见 [LATEST_PFT_HIA_ADDENDUM_ZH.md](LATEST_PFT_HIA_ADDENDUM_ZH.md)。下面关于缺少浮点指令的判断专指本次连接服务返回的确切发布 profile；其他有执行证据的 profile 应分别记账。

## 1. 当前可复用能力与具体缺口

| 当前实现 | 本轮实际确认的能力 | 新接口必须补足的部分 |
| --- | --- | --- |
| HIA backend `hepta.hia.program.direct-linux-x86_64.v1` | 当前发布的整数、布尔、字节缓冲区及所有权指令；v1 标量 ABI，v2 显式 readbuf/mutbuf 快照。当前 profile SHA256 为 `18cdaa12f5fec3c6068fba5ee203b800fa9b6032a997038638e7c06d2b2f2b76`，与昨日留存身份一致 | 当前发布契约没有 F32/F64 算术、exp/log/erf、矩阵/SVD 或自动微分指令。HX 特殊函数、系数准备及训练导数先保留在已核验宿主实现；另一个 backend 若提供这些能力，须另取确切 profile 和执行证据 |
| `direct_stem_20261227/hia_renewal/native_renewal.py` | 固定 ELF 的两个 Q24 标量函数，输出 `(boundary_readout, ready)`；系数顺序 `(db,g,rb,da,ra)`；整数更新有独立参考及逐次实际返回留存 | 新 HX 通道准备、累计事件数、memory 状态以及批处理 ABI 均未在该 ELF 中实现 |
| 同目录 `profile.json` | Q=`2^24`；系数 floor，状态 nearest/半数向正无穷；期限域 `[.05,1]`；要求 `db+g≤122/125`、`da≤122/125` | 新 HX 参考允许 `dt∈[0,1e4]`；零/很小正 dt 的恒等或近恒等映射不通过旧门。慢记忆模态也不满足该固定逐步收缩率。必须新增 profile，不能删旧门后沿用旧资格 |
| `foundation_20261227/hia_field_operator.py` | 旧 `AnalyticHCSNBank` 的 Q24 插值；表构建、坐标与相位求解仍在宿主 | 旧 Call/Risk 表不是本轮 He–Xiong 的 `E,F,G`。不可只改名称复用为新 HX oracle；新表须绑定参数、坐标、误差及版本 |
| `hepta-infer-core/src/stem_feature_binding.rs` | 绑定模型/预处理/投影/特征摘要，检查 scope、generation、epoch、lease 等上下文；已有不可变共享 Q24 buffer；宽度限 512、数值限 `[-8,8]` | 新 memory/clock/profile 身份须进入上游 pipeline 身份；更宽状态须显式投影或新协议。该纯模块不认证调用者，不能把摘要匹配当作生产授权 |

上述 Q24 renewal 历史证据包含 6,426 状态对、12,852 原生标量返回；这是已有保存记录，本次没有重跑。14.511 秒包括 Python 参考核验及持久日志，不能作为纯算子吞吐量。

## 2. 第一阶段：宿主准备 + 独立有界原生状态核

建议新建独立目录 `tools/hcsn/hia_hx_memory/`，保留旧 profile 不变。以下是接口要求，函数名尚未对应已发布实现。

| 接口 | 输入与输出 | 必须拒绝或明确记录的情况 |
| --- | --- | --- |
| `prepare_hx_channels_v1`，宿主 F64 | `theta[9], x=log(V/b)`；输出 `b,E,F,G`、`(E/(E+b),G,F)`、3×10 特征 Jacobian、全局停止域余量 | 绑定原 R11 kernel blob；检查原参数域、`x∈[1e-4,3]`、有限值、`0≤G≤F≤1`、正边界和两条停止充分条件的数值余量。明确余量是浮点准入，不是严格区间包围 |
| `prepare_renewal_map_v1`，宿主 F64 | 有界通道、神经时长；输出五个仿射系数、量化前后误差与状态域证据 | 金融到期 `m` 与神经时长 `dt` 分开；`F` 被选为有界神经率，不宣称它是原模型瞬时 hazard；`G` 不标成 vanilla put |
| `renewal_q24_v2`，拟新增 HIA 核 | 两个 Q24 状态及五个系数；输出新状态；显式支持 `dt=0` 恒等映射和近恒等流 | 新门至少为非负、`db+g+rb≤Q`、`da+ra≤Q`；允许行和达到 Q。输入与中间乘加必须有整数范围检查；不能把非收缩步改标成旧 `122/125` profile |
| `event_count_v1`，先留宿主 F64 | 输出每步 `N=integral h*a dt` 和累计事件数 | `0≤N≤dt`，可以大于 1；不是 `[0,1]` 的概率槽。原生化前另定单位、累计上界、整数位宽及溢出拒绝 |
| `memory_bank_v1` | 必填 `law_id`、正 rates/weights、初值、时钟、时长及驱动；输出 mode 状态和加权读出 | 两种 law 的量纲、输入形式和误差预算分别声明，见下一节；不可用布尔开关或隐式裁剪混淆 |

五个 renewal 系数可由新 F64 `frozen_step([0,0],channels,dt)` 的状态输出及 `state_jacobian[:2,:2]` 取得，并以独立矩阵指数核对。该步骤需要新适配器；当前 `frozen_step` 返回值本身并非已经接入 HIA 的调用。

近恒等步的误差预算按实际递推累计：若单步系数量化/舍入误差界为 `epsilon_k`、实际状态映射行和界为 `q_k≤1`，则记录

\[
e_{k+1}\le q_k e_k+\epsilon_k.
\]

不能对 `q_k=1` 的步套用旧的固定收缩稳态误差界。对现有“系数 floor、最后状态 nearest”规则，归一化有界状态下可以分别从三个和两个系数误差推导边界/ready 的单步预算；最终预算须由新实现的确切舍入规则和整数累加次序给出。

## 3. memory 的两个独立 profile

| law_id | 真实状态法则 | HIA 表示要求 |
| --- | --- | --- |
| `reciprocal_convolution_v1` | `dq_j=-omega_j*q_j*dt + u*dt + dU`；端点 impulse 在衰减/驱动更新后加入 | 原测试允许有符号驱动、脉冲和状态，持续输入的目标核增益随时间增长。必须声明有限时域、TV/幅度预算、带符号格式与量程；现有 unsigned `[0,1]` Q24 不能直接承载 |
| `normalized_lowpass_v1` | `dq_j=omega_j*(s-q_j)dt`；输入和初值在 `[0,1]` 时保持该域 | 可选有界 Q24 profile，但须支持衰减系数接近 1。量化后可以令互补系数精确为 `Q-decay_q` 来保持凸组合；其新误差须单独记录 |

正权重和为 1 只给原 relaxation 的 `r(0)=1`；原卷积 DC 增益是 `sum(w/omega)`。单位 DC 增益低通的 impulse kernel 是 `-r'_N`。两种 law 的状态不能只凭 shape 相同互换。

模式数、rate/weight 内容、law、初态与时钟 profile 均参与身份绑定。F64 构造器的 `1e-12..0.1` 误差声明不能原样带入 Q24：量化权重、衰减与累加误差必须加入总预算；精度不足就拒绝该 profile。权重总和、零化的小权重及大范围 rates 的处理必须显式。若通过同一时钟缩放，`dt` 是局部可积正速度的积分；不同状态相关时钟不能使用同钟收缩证明。

## 4. 身份、编辑与训练接口

单次请求至少绑定：原 HX kernel blob；本轮 renewal/memory 源码摘要；native ELF/profile；数值格式与舍入；神经与金融时间单位；state 顺序；memory law/rates/weights/初值；checkpoint、generation、scope/principal、输入和输出状态摘要。旧 `native_renewal.py` 和 profile 绑定旧 Torch model SHA `ae37b71c...`，本轮长 dt 补丁必须重建来源绑定并重跑对应资格，不能沿用旧绑定声称覆盖新模型。

直接权重编辑保留为宿主固定特征线性求解。HIA 可承担有界数值应用、版本绑定和原生执行；当前接口没有把语言知识转成正确目标 `Y` 的机制。对最终**序列化并按执行 dtype 物化**的候选，重新检查实际更新范数、`K@candidate-K@theta`、目标残差和独立质量门。特征、clock、law 或恢复状态改变后，旧保留行保证作废。原无正则 synthetic readout 的 held-out 门失败；后续独立验证选择的正则化候选通过其新标量留出任务，详见 [选择实验](../../tools/hcsn/theta_edit_selection_20261229/)。该候选尚未取得 HIA 执行或全模型任务资格。

BP/二阶资格保留在浮点参考链。Q24 rounding 是离散映射，不能直接沿用 F64 导数并标成实际整数程序的精确导数。若以后采用 surrogate/STE 或另一个浮点 HIA backend，必须单独命名并核验其前向、VJP/JVP、二阶路径及误差。现有 F64 payload 字节传输也不等于 F64 算术执行。

## 5. 可执行的交付顺序与验收

1. 实现宿主 HX→五系数适配器，冻结输入域、数值格式及来源；用当前 NumPy/SciPy 参考核对，不先宣称 native。
2. 新建支持恒等/近恒等的 Q24 renewal profile，执行实际原生调用。必含 `dt=0`、极小 dt、`h=.25` 等率点及两侧、声明的长 dt、域端点和非法输入；逐步比对整数参考及 F64 误差递推，保存真实返回。
3. 分别实现 lowpass 与有符号有限时域 convolution profile，测试长短时钟、零输入、正负 impulse、端点时序、慢模态、权重归一化、量程拒绝和整段轨迹误差。
4. 增加批处理 readbuf/mutbuf ABI，固定端序、布局、长度及状态码；服从当前 profile 的单 buffer 1 MiB、workload buffer 总量 32 MiB 限制。先验证批量与逐标量结果一致，再测量去除持久日志成本的 kernel 时间及包含宿主准备/传输的端到端时间。
5. 将合格输出接入现有 Stem owner，通过 generation、lease、epoch 和所选 Head 校验；旧状态/缓存必须重绑。保持现有 owner 的授权边界，不新建旁路。

每一阶段的成功只覆盖冻结的 source/profile、输入域、精度和硬件。Colab 的 CPU/CUDA 浮点资格与上述 HIA 原生资格分别报告；当前 cloud_driver 没有执行 HIA 核。

## 6. 固定来源

以下链接均为同一固定提交，Git blob 另见证据 JSON：

- [Q24 renewal 驱动与留存](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py)，blob `71ac2beeba7a6b6e6ce4822243f590689d516352`。
- [旧 Q24 profile](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/tools/hcsn/direct_stem_20261227/hia_renewal/profile.json)，blob `633884042b4eb3a6e9f250789bda2739166f7de9`。
- [旧 Call/Risk 表插值](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/tools/hcsn/foundation_20261227/hia_field_operator.py)，blob `7c7dcd97822358cc8e0ddffcfec52c3c0a8b3480`。
- [共享 Stem/Neuron 绑定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/codex-rs/hepta-infer-core/src/stem_feature_binding.rs)，blob `1830ff2ead109637e9995b0f81b0b32e29cdc860`。
- [历史实际原生返回资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/research/hcsn_continuation_20261228/runtime/NATIVE_RETENTION.md)，blob `4dae67914328091b4a4c93c75c94003dd9ad617d`。

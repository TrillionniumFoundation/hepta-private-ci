# 真正 96×3 HIA 整数 actor：预声明资格协议 v1（候选，尚未执行）

## 1. 本批交付与禁止混淆的范围

本批提供数学证明、权重格式准备器和可接入已合格 native backend 的控制组件。尚未执行格式准备、模型、HIA 编译或资格，也没有生成真实 actor 的 HIA artifact。ABI loader、真实常量 codegen、单路径集成执行器及资格 driver 仍须另批写好、独立审阅并预先发布；本文件不能冒充这些工件已完成。

| 文件 | 本批功能 |
|---|---|
| `quantization.py` | 公共域、精确离线格式选择、输入量化、逐整数与精确实数 oracle、整数动作证书 |
| `guarded_actor.py` | 576 责任菜单、native/F64 回退控制与分项费用/墙钟记录；没有编译器/loader |
| `prepare_profiles.py` | 对已有 18 个 actor 的身份冻结与 weight-only profile 准备；不导入生成器 |
| `THEORY_ZH.md` | 输入域来源、符号/overflow/误差/margin/预算证明及不等价边界 |

这是既有 handwritten-digit text/image 微型研究的 greedy actor；不声称文字/声音/图片/视频全模态大模型已经训练，不重训 θ 或 φ，不把本研究当新的 unseen-cohort 证据。18 个 actor 全部报告，不按任何数据挑一个格式或 actor。原 1536 MAC MLP actor 不被冒称为此 288 MAC 整数核。

## 2. 权重、源码和数据隔离

权威保留身份取自 `active_budget_20261220/SOURCE_FREEZE.json`，固定 SHA256 `7966f6ef71e5835d242f3ac17dee343d5a06af5b3bb3079642641326c6a0f74b`。种子为 1103/2207/3301，arm 为 confidence/state/blind；raw/pre 的 training manifest 与每个 `{seed}_{arm}.npz` 同时核对旧 freeze 和该训练 manifest 的对应 `files` 项。pre 折回源码另核对其 manifest 的 `preconditioned_source_sha256`。

新的 weight-only identity freeze 只读取/哈希 5 个本批文件、8 个相关旧 source/freeze、20 个参数资产（18 个 actor NPZ、2 个 training manifest），合计 33 个身份。它不读取或哈希任何训练/validation/test/external 数据文件，也不解码参数数组。旧 freeze 文本内虽含旧数据摘要，读取摘要不等于访问对应数据。

`prepare` 仅解码每个 actor 的 `weight` 和 `bias` 两个数组，共 36 个参数数组；不打开 `initial_*`、`standard_*`、均值/尺度或任何样本。Python 3.12.16、NumPy 2.3.5 是预声明资格环境。版本不符保留失败，不静默切换格式或推断已通过。

静态审阅接受后，先执行唯一 `freeze` 身份命令，发布五个源文件与 SOURCE_FREEZE，再授权 `prepare`。两种命令均要求输出不存在：

```bash
python prepare_profiles.py freeze --raw RAW_TRAINING --pre PRE_TRAINING --output SOURCE_FREEZE.json
python prepare_profiles.py prepare --raw RAW_TRAINING --pre PRE_TRAINING --freeze SOURCE_FREEZE.json --output NEW_PROFILES_DIRECTORY
```

prepare 前后复核相同 33 项及新 SOURCE_FREEZE 本身的 SHA；失败也尝试保留末次身份或实际身份读取错误。每个 profile 记录原 NPZ hash、原 F64 参数的精确 hex、整数系数/bias、共同尺度、全部列容量界、精确有理数误差和逐对整数 margin 阈值。MANIFEST 绑定全部 profile 的 SHA/字节数及实际 Python/NumPy 版本，STARTED/FAILED 保留实际执行史。公开摘要只报告真实完成状态，不把 source freeze 当成执行资格。

## 3. 固定量化与新动作合同

raw96 的逐字段域见 THEORY。快域 r∈[-1024,1024]；更大或更负但有限的 r 直接 F64，不 clipping。其它字段违域、NaN/inf 或参数非有限拒绝。候选尺度只有 `s={12,16,20,24,28}, t=0..30`，共同分母 `D=2^(s+t)`；三列不能各自缩放后直接比较。

先按精确存储参数计算 155 个候选的全域误差与整数容量，再依 `(max(E),sum(E),−s,−t)` 选定。权重/bias 的格式准备在任何输入解码之前完成并发布；没有可行格式就是失败。不得以之后观察到的 margin、回退率、精度、validation NDU 或性能来改域、尺度、阈值。

候选整数动作按 STOP/T/I 索引 0/1/2，在真实合法菜单内取最大值、同分取较早索引。只有 `gap≥floor(D(Ea+Ek))+1` 对每个竞争者成立时接受 native 动作；唯一合法 STOP 自动满足该条件。其它情形执行旧 F64 数值顺序。证书仅针对精确实数线性 argmax；不保证旧 F64 点积→softmax→argmax 在所有输入相同，也不保证 logits/probabilities/随机 actor law 或 NDU regret。

旧顺序无 temperature、无 clip：arm masking 后 F64 `x@W+b`，非法项 −inf，减 max，exp，除 sum，最后 np.argmax。资格中的旧参考必须使用原冻结参数与原 frozen_generator.softmax；不得仅与新 helper 自我比对。native 快路不计算或返回“等同旧 softmax”的概率。

## 4. 待绑定的真正 HIA 核与 ABI

由独立 `hia_direct_actor_qualification_20261221` 线核实固定 Hepta a2bc7 的 hosted-direct shared API。其合成核小域只验证公共构建/ABI 入口；真实格式、真实常量和大得多的 q 范围必须重新生成、资格和绑定。默认 MCP describe 的旧失败状态、旧 unsigned selector ELF 或 signed-F32 rank adapter 都不能替代本核。

ABI 请求为 96 个 little-endian 二补码 i64 的 768-byte borrowed read buffer，独立 24-byte mutable output buffer，输出顺序是三个 i64 累积，正常状态 u32=0。输入/输出长度先精确验证；每个输入与该 profile 的 ±Q_i 做有号比较；全部检查完成才执行 288 次逻辑 signed checked multiply-add。所有中间和先验≤2^62−1。真实源码、编译器 commit、lowering 参数、linker 身份、导出符号/borrow extent、ELF/共享工件 SHA、ABI 报告 SHA 与 profile SHA 要形成闭合 manifest。

新的 Python adapter 必须真正调用这个核，持有输入/输出 buffer 的完整调用期、禁止别名、核对返回长度/状态，并绑定 artifact 原件。`GuardedActor` 只消费已核验 adapter 和身份；传入几个 SHA 字符串本身不是已运行原生核的证据。Python integer oracle 不得被装成 native backend。每次核失败、返回错误长度/状态、越界输出或进程异常都保留；不换实现、不自动重试、不转成貌似正常 STOP。隔离子进程和原始日志属于后续 driver 必须实现的事项。

## 5. 完整物理资源合同

每次控制预留 C=576：正常 native=288；native 后 F64 回退=576；域外直接 F64=288。每条实际记录同时列出 native integer MAC、F64 MAC 和合计。量化、域检查、packing、FFI、margin 比较、bias 加法、非线性、采样和日志的非 Linear 工作另记，计时不能省略它们后宣称快路加速。

整请求必须在 draft 前检查 B≥6368。当前菜单用 `spent+576+refiner+next_stop_reserve≤B`，第一精修的 next_stop_reserve=576，第二精修为 0。未使用的预留释放，实际 spent 只加已正常执行的 288/576。两个精修之后强制停止；STOP 返回原 token/image、不重新采样。当前保守菜单可能比先获知快路结果再放宽菜单更窄；本版本不实现这种自适应放宽。

两种坐标单独报告：physical 的 r=(B−actual_spent)/18000，virtual18k 的 r=(18000−actual_spent)/18000。不得把实际回退费用排除在下一状态的 spent 外。新费用/菜单与路径相关；不能将旧 320 叶 mass 直接配上另一个常数 actor 费用，就称完成了本合同的 exact-law 评测。

必须分别报告 native cold compile/load/setup、controller 全窗口、仅核调用窗口、F64 回退和资格 shadow。本批不预声明 speedup，不把少量整数 MAC 解释成 CPU/墙钟优势。编译器即使优化零常量，也只报告 288 的逻辑点积规模，不能虚构实际机器指令数。

当前组件 `choose.total_wall_ns` 从已构造的 raw features 进入 choose 起，到决策记录完成为止，包含组件内输入/预算检查、量化、packing、调用、margin、可能回退及记录构造；不含上游 feature/context 构造、生成器、采样、profile 装载或冷启动。后继单路径 driver 必须另包住实际 feature 构造与生成路径，明确嵌套窗口，不能把这些互相包含的时间相加成总成本。

后续正式性能比较还必须包含相同 F64 线性点积后直接 `argmax(masked_logits)` 的基线，并同时保留旧 F64 softmax 基线。对同一 feature/menu 的控制窗口可配对比较；完整路径则分别报告各自诚实费用/菜单/载荷，不能因路线不同只拿整段时间冒充相同工作。省去 softmax 的收益不能归给 HIA 整数核。这个新 canonical greedy-logit 基线与旧 rounded-softmax 的差异也要完整记录；本批只是组件资格设计，不扩展为新的性能运行。

## 6. 预声明后续资格，尚未运行

后续 loader/codegen/路径 driver 与资格脚本必须在执行前另行冻结并发布。本节固定其验收设计；目前没有这些执行结果。

1. 对每个真实 profile 独立复算所有候选、系数、bias、容量、精确误差和 strict 阈值。native 整数核每 profile 固定 197 个数学箱向量：零、全正/全负界、96 个坐标各 ±界、两个交替符号界。arm 零界造成的重复保留，共 3546 次正常核调用。箱向量用于有号整数算术资格，不冒称为生成器可达语义状态；动作误差证书仍要求 raw 语义域。
2. 功能拒绝资格覆盖精确长度不符、i64 最小/最大值及某一 q 超界，输出初始 sentinel 和状态全部留存。checked overflow 的独立探针沿用独立 ABI 协议在子进程执行，不能把域外崩溃当域内性能。没有任意内存探测或网络动作。
3. 输入编码用 exact Fraction oracle 比对 online ldexp/round，覆盖正负零、正负半格及邻值、次正规数、r=−1024/−1/0/1/1024、紧邻快域外值、很大但有限的 r、NaN/inf。证明所需的离散 one-hot/used、被 arm 置零字段和 mask/tie 情形单列；整数 gap 正好等于误差阈值边界必须回退。
4. 真实生成器资格只取既有 prepared train_inputs 的前两条（旧资格标识 1059/205）；冻结输入文件/三个 checkpoint 的精确 SHA，但不打开原 train.npz、任何 targets、validation、test 或 external。18 actor×2 input×2 coordinate×15 个预算：`5791,5792,6080,6367,6368,10143,10144,11871,11872,14783,14784,15071,15072,18000,36000`。计划 1080 个请求，288 个在 draft 前 admission 拒绝，792 条实际路径；仅在全部 profile/native 前置通过时才执行。记录每层 shape/MAC、全部决策/mask、输出载荷、RNG 顺序和费用，任何失败保留且停止，不补跑以凑计数。
5. 负 virtual r 与很大 physical B 的控制接口用显式合成 spent/B 验证，标明不属于这两条微型生成轨迹。用于单路径的 generator 仍为冻结 F64，只执行选择的 refiner；greedy actor 不消耗采样 RNG。此阶段不算奖励、不重训、不选择策略。
6. 每次实际控制另计算一次冻结旧 F64 数值 shadow、一次精确实数 oracle；每次 native 正常调用还计算独立整数 oracle。三个“是否一致”分别报告，不合并为一个 passed。native 输出与整数 oracle、通过证书的动作与精确实数 oracle 必须完全相同；旧 F64 动作差异全部保留，它们不是本新合同宣称已排除的事件。发现差异后不得悄悄调格式或叫作全域等价，须交 root 评估下一版。

旧 F64 shadow 每次另有 288 F64 MAC；整数/有理数 oracle 各有 288 个相应算术乘累积，另记操作类型、数量和墙钟。诊断计费不计入部署策略的物理预算，因为它不参与输出选择；但整个资格的真实计算/时间报告必须包含它们，不能把资格整窗当原生部署延迟。

## 7. 接受、失败与尚未关闭项

本批可接受的是源码/数学候选；形式准备完成也仅意味着这些固定权重存在经证明安全的格式。还缺真实常量 HIA build、ABI 功能资格、profile/kernel/loader 身份闭合、单路径执行与逐调用 numeric/ledger 资格。当前组件没有替代这些事项。

任何身份变化、没有可行格式、native 算术差异、误差证书被精确 oracle 推翻、预算超支、STOP 改载荷、非法 menu 或 RNG 违规都是停止门。保留第一次失败、stdout/stderr/exit、开始/终态/前后身份，不静默修改冻结源。新的旧 F64 动作差异、回退率高、费用或速度变差均如实报告；不会把它们改写成模型等价或性能通过。

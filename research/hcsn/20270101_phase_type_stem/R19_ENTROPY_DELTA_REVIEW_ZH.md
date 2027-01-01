# R19 固定 7026 增量审阅：熵控制与 scheduled-clock 的资格边界

## 结论

固定提交为 `7026d578211b64b042a3f3f02b930129f1b0693f`，亲本为 `3ac3bc7ffbc1b2d4d6538e1d370786b1a690e0bf`。本审阅没有继续追踪 main，也没有导入或调用任何候选、参考模型、资格驱动；只读取源码、理论、冻结输入和原始输出，并核对文件身份与记录。

新增成果属于 `entropy_control_20270101` 的解析活动漂移控制。它直接使用旧 `TransientLaw`，不调用 `ScheduledLaw`，因此与此次 scheduled-clock 精确年龄退出修复是不同消费者、不同资格面板。两项工作可并存；新旧案例、检查数和精度结论不能相互继承。

本次核验支持“已有一次本地 CPU 固定 34 案、3265 条检查通过”的准确陈述，不能改称 Colab 成果。还有一个明确的共同上游风险：新熵控制消费者仍继承旧核心对 `h−age` 的 F64 相等误判。该风险不推翻已执行的 34 个固定案例，但没有被它们覆盖。后续修复须另立源版本与资格，不能回写旧档案。

## 1. 固定源身份和覆盖范围

本轮审阅工作目录保存 22 份从固定提交直接读取的原件，均重新计算 Git blob SHA-1 并与返回身份一致。[来源清单](R19_ENTROPY_DELTA_SOURCE_MANIFEST.json) 记录每份文件的 SHA-256、字节数、固定 URL 和读取身份；`FETCH_RECORD.json` 保存有界路径历史、头部提交和读取错误。

| 源 | 7026 身份 / 作用 |
|---|---|
| `scheduled_clock.py` | Git blob `4dab1f65d77fe2da0e1a2cd41e10edb946157da2`，与本轮修复原像相同 |
| `scheduled_clock_20270101/NUMERICAL_CONTRACT_ZH.md` | Git blob `a47f8d0f9d66ae7dfd04725f4474fa97264b78a7`，与本轮修复原像相同 |
| `transient_reference.py` | SHA-256 `06c42cb344ffdb3e682c413ce5abf0943c6682006170e14b42abdbe3fe4a3363`，旧共享核心未变 |
| `entropy_control.py` | SHA-256 `a3d967fb331c975a9a8f38d8eec6db12da9c5839d4410bcdcd2f88484c8e3594` |
| `qualify_entropy_control.py` | SHA-256 `0a1378976b504d02d0365a35f654b28e8a4fd899e057e7d0f29214bb9516a003` |
| 独立 100 位参考 | SHA-256 `daad507d120bb10e0a704f09621d801e8f4cc023e062250a8b732bea88fde6ec` |

路径历史中，`e46051c…` 引入熵控制源与理论；其后补入独立参考、资格驱动、原始审阅和冻结合同，`3ac3bc7…` 发布实际本地科学档案，`7026d578…` 整理实际状态和精确复现说明。这里只审相关增量，不把路径检索称为全仓语义审计，也不由提交时间推断执行前冻结的绝对时间可信性。

读取两处猜测的 `REFERENCE_PROTOCOL.json` 路径返回 404，原错误保留。实际协议位于已核验归档的 `frozen_input/REFERENCE_PROTOCOL.json`，已按原字节另存 `REFERENCE_PROTOCOL.from_science_archive.json`。不存在的展开路径不等于缺失科学输入。

## 2. 新控制子族及其严格条件

活动状态为 `dX=(-β+u)dt+sqrt(2D)dW`；到零后触发、进入确定物理年龄，再经固定 `h` 释放至 `a`。控制只作用活动漂移，目标包含共同常数终值 `g`、有符号逐事件费用 `κN`，以及与扩散匹配的二次能量 `λu²/(4D)`。

利用完整有限计数律 `p_n`，其变换为 `ψ=Σ exp(−κn/λ)p_n`、`V=g−λ log ψ`。Gibbs 最优路径律、`u*=2D ∂x log ψ` 与 HJB 符号相符。该最优性属于指定的有限能量弱控制族；理论说明了有界正密度、活动段 Brownian 表示及首达/释放边界的粘合。零控制基线与最优值比较采用相同目标，控制能量已计入。

反向方程必须区分无控制参考律与最优控制律；二次驱动项的符号随所用路径律改变。经典活动 PDE 仅用于正距离、正剩余时间内部，不能外推到触发与终端相遇的角点。已有年龄状态当前控制始终为零，即使预测窗口跨过将来的释放时刻。

这些条件不包括任意运行费用、非一致相位终值、幅度受限或离散动作、可控扩散、状态依赖时钟、未知观测律、多 cell 相互作用。资格只计算解析初态输出，没有执行实际闭环轨迹、HIA 原生控制或外部设备任务。

## 3. 本次独立核验了什么记录

`verify_retained_evidence.py` 仅使用标准库读取原件与归档，不导入科学模块。其执行日志保留；[记录核验](R19_ENTROPY_DELTA_EVIDENCE_VERIFICATION.json) 记录核验范围。以下均由原记录重新计数或逐字节比较得到，而非照抄 STATUS：

- 科学归档为 134608 字节、155 个普通文件成员，SHA-256 为 `1384faa354948041c1dc462d4dbb81eb3896e3e0d380272521b332a8434e700d`。全部成员与发布 manifest 的字节数和哈希一致。
- 归档包含 9 份冻结输入、142 份科学输出和 4 份执行元数据/日志。8 个输入角色逐项符合清单与运行 INPUT_IDENTITIES；其中 7 个已展开角色与 7026 源逐字节相同，独立参考协议从归档核验。
- 原始 CHECKS 流水与 RESULT 的 3265 条记录逐项相同，全部记录为通过；34 个完成 ID 与冻结 CASES 顺序一致。
- CALLS 共 184 行：92 次 entered，68 次返回，24 次预期拒绝。每次 entered 恰好有同名同编号终态；24 次失败均属于固定 guard，并有相应通过记录。
- 逐案摘要绑定的 136 份原文件（34×case/candidate/reference/kernel-calls）均核验哈希；摘要关键数值与候选原件一致。
- 记录中实际最大完整事件上界为 8；实现上限 64 没有得到 64 层资格。
- 普通门的最大记录 scaled error 为 `1.1337464852955441e-13`，对应稀有尾中间计数案 `V_xx`。按记录中的实际值、参考值和尺度重算一致。

本地原 RECEIPT 记录请求 `hcsn-f7fe-entropy-control-local-v2`、提供者 `local_workspace_cpu`、退出码 0、进程已回收。科学 wall 为 `2.419993040000918` 秒，CPU 为 `3.506888264` 秒；外层进程 wall 为 `2.5867265920005593` 秒。本审阅没有再次联系执行提供者，不能独立替代其运行时取证。

当前 STATUS 明确原 Colab v1 暂停且无科学派发；本地结果不改变历史未知云状态。54 成员历史归档及三份连接失败原件未在这次有界审阅中重新逐项核验，不能把发布方的历史核验声明算成本次独立完成项。

## 4. 新数值合同的实质

| 条件或门 | 实现 / 资格中的含义 |
|---|---|
| 正温度 | 必须为 normal binary64；物理扩散等仍受旧核心域约束 |
| 完整计数 | 完整上界至多 64，超过即拒绝，不截断 |
| 费用跨度 | `abs(κ/λ)×K <= 512`，非零费用比下溢拒绝 |
| 正概率差 | 以 CDF 差或存活差选择较可解析表达；差非正、非有限或不超过两项和的 `2^-20` 时拒绝 |
| 稀有存活 | 单独用 erfcx 等表达保留正存活概率，不以 `1−已舍入为1的CDF` 代替 |
| 熵能量 | 小费用用稳定散度核；非退化、非零费用下 KL 或温度缩放后正能量被算成零则拒绝 |
| 普通门 | 通常 `abs(a-r)/(1+abs(r)) <= 2e-10`；PDE 残差使用各项绝对值之和加一 |
| tiny 门 | 额外 `1e-6×abs(reference)+1e-30`，用于两 tiny 案的 KL、能量及零控制差额 |
| rare 门 | 正计数行、配分函数、活动导数与最优矩额外 `1e-8×abs(reference)+1e-110`；价值类另有绝对门与 Mills 界 |

两稀有案原始 `p_0=1.7781352944734e-42`、价值 `96.1330086779236` 均保留。倾斜概率出现 `1.0000000000000029`，不是精确概率保证；资格允许有限误差，并未为美化数据夹断。tiny 两案的 baseline/value 在 F64 下相同，稳定能量仍约 `2.693e-21`；不能把直接相减的零当成真实差额。

这些规则处理的是熵控制表达的数值域；它们没有增加或改变 `ScheduledLaw` 的时钟、物理年龄、活动时间合同，也不是整个计算链的向外区间误差证明。

## 5. 新消费者继承的未闭合年龄边界

`entropy_control.py` 第 119–120 行调用 `core.TransientLaw`。固定核心第 129 行先做 F64 `remaining=h−coordinate`，第 130 行把有效时间设为 `max(0,time−remaining)`，第 136–137 行由浮点相等返回 reset 原子。

对于正常二进制输入 `h=1, age=2^-54, T=1`，精确退出时间是 `1−2^-54`，终时已有严格正活动窗口 `2^-54`。但 round-to-nearest-even 下 `1−2^-54` 舍入为 1，旧核心进入“恰好退出”分支。该静态问题与已实际复现的 ScheduledLaw 问题同源；7026 熵控制新增消费者没有进行精确分类，因此仍继承它。本审阅没有为这一新消费者追加数值调用，后续复现应保存在独立修复目录。

34 案只有 8 案是已有年龄输入，`h=.25`，年龄为 `.0625` 或 `.125`；相关 `h−age` 精确可表示，未覆盖上述例。guard `age_rounding`（驱动第 285–286 行）检查的是释放前年龄相加舍入至 h 的另一种情况，不能替代“正活动窗口被误判为 exact exit”的检查。独立 100 位参考采用精确 binary64 输入转高精度，具备区分本例的表示基础，但该例没有在原面板中执行。

修复 ScheduledLaw 不会改变旧共享核心；修复共享核心又会改变所有直接依赖它的消费者身份。应分别保存原像、冻结新增门、记录新执行。旧 34 案、3300 检查、以及 ScheduledLaw 的 17 新案 / 94 构造兼容检查，均不得自动转移给新核心。

## 6. 对 HCSN 干细胞架构的意义

新子族可作为明确费用语义下的解析控制器官，或作为受约束赋权的参考目标。它展示了首达/reset/物理年龄机制保留后，仍能构造特定非线性控制问题的解析变换；该贡献不依赖训练梯度。

它没有交付新的通用权重模型、语义 encoder/decoder、未知任务费用识别、细胞间耦合控制或 HIA 生产消费者。与多尺度 HCSN、非衰减 facts/program、belief 状态及 typed role 器官的推荐架构相容，但不关闭通用 foundation、全模态设备任务、开放世界校准或自主 RSI 验收门。

## 固定来源

- [7026 提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7026d578211b64b042a3f3f02b930129f1b0693f)
- [entropy_control.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7026d578211b64b042a3f3f02b930129f1b0693f/tools/hcsn/stateful_linear_operator_20261231_r19/entropy_control.py)
- [THEORY_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7026d578211b64b042a3f3f02b930129f1b0693f/tools/hcsn/stateful_linear_operator_20261231_r19/entropy_control_20270101/THEORY_ZH.md)
- [NUMERICAL_CONTRACT_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7026d578211b64b042a3f3f02b930129f1b0693f/tools/hcsn/stateful_linear_operator_20261231_r19/entropy_control_20270101/NUMERICAL_CONTRACT_ZH.md)
- [原 RESULT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7026d578211b64b042a3f3f02b930129f1b0693f/tools/hcsn/stateful_linear_operator_20261231_r19/entropy_control_20270101/local_validation/scientific_result/RESULT.json)
- [完整科学归档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7026d578211b64b042a3f3f02b930129f1b0693f/tools/hcsn/stateful_linear_operator_20261231_r19/entropy_control_20270101/local_validation/science_bundle.tar.gz)

执行中曾发生工作区断连；恢复后完成保存与纯文件核验。除此以外，没有重跑科学测试、修改既有源码/协议/结果或推送提交。

本页的工作目录路径指审计留存副本；发布目录仅收录本审阅、来源清单与记录核验。原科学文件可由清单中的固定 GitHub URL 读取。

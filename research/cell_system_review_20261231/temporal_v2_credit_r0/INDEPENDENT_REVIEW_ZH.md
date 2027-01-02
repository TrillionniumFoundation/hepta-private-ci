# Temporal V2 信用参考的独立只读复核

日期：2027-01-01。审阅代理：phasepair_integration。

## 结论

Q61/Q24 尺度、完整有理值的向零截断、shadow 的一阶/二阶递推、覆盖整个候选 τ 区间的曲率上界及有限编辑误差界相互一致。独立闭式 oracle 使用历史乘积及其求导，未复用生产参考的 eligibility 递推。上述判断限定于固定输入、固定初始化和固定事件时钟的数值参考。

发现一项可修复的动作身份校验问题：数据类的数值相等不保证规范序列化身份相同。已保存 R1 使用规范构造函数，不受这项静态反例影响；生产接线前应修复并另记新验证结果。

本复核未执行 verify.py、未 import 或运行被审阅模块、未重跑数值面板、未执行 Rust/HIA、未修改冻结文件。执行记录仅按已有原件读取；源码哈希核验不是新增实验。

## 审阅对象与证据身份

固定生产基线：`747f4508bd3147420d70e255229300176401e75d`。

冻结目录：`/workspace/scratch/d053ce4c7cc7/typed_credit/research/cell_system_review_20261231/temporal_v2_credit_r0`。

| 文件 | SHA-256 |
|---|---|
| RESULT_R1.json | 4c33f27d243e9161af959f96e488633d00d0bb2d6b609366f0b68cd4b12ecf26 |
| temporal_v2_credit.py | 07a3d51ce8ed30cba07831c1288e6ca20fbf7dc2473d2316467e1368b2ae9883 |
| verify.py | 4c29372b3e9a1901369207d1c3078f2e6323c24ebf424f3c6bbfecb74de29602 |

三项均重新读取实际文件字节并与根代理冻结值一致。另逐份核对 `typed_credit/source` 中的六份完整源文件，其字节数、SHA-256、Git blob 均匹配 SOURCE_BINDING.json：temporal_trace_v2.rs、phase_pair_numeric.rs、cell_journal_eligibility.rs、cell_journal_plasticity.rs、identity.rs、digest.rs。

R1 是 276326 字节的实际结果原件，记录 passed、1.3847305569943273 秒、16 条合成输入历史、78 个候选比较，以及当次两份代码摘要。R0 完整原件缺失；EXECUTION_HISTORY 明确保留的仅是工具输出级摘要。本复核不把 R0 重新构造为完整记录，不累加 R0/R1 计数，也不增加 owner adoption 数量。

## 发现：动作身份校验应绑定重算的规范对象

位置：`temporal_v2_credit.py` 的 `compare_tau_edit`，当前判断为：

```python
original = action_credit(run, credit.sequence)
if credit != original or feedback.action_subject_digest != credit.subject_digest():
    raise ValueError("stale or altered action/config/lineage")
```

`ActionCredit` 没有独立严格字段验证，数据类相等使用 Python 字段的 `==`。因此，若规范首事件的 `monotonic_micros` 为整数 1，把信用对象的该字段改成布尔值 True，两个数据类仍数值相等。然而 `subject_digest()` 的 JSON 序列化分别写入 `1` 和 `true`，产生不同身份。调用者若同时提供变更对象的反馈 subject，现有两项条件均不拒绝。后续 feedback time 范围检查不会严格验证 credit 的原时刻类型。该反例来自静态语义分析，本审阅未执行它。

影响范围：规范 producer 产生的 R1 数值没有变化；问题涉及对外暴露研究入口时声称拒绝 altered action subject 的严格程度。不能据此认定现有生产 owner 已受影响，因为本目录尚无生产接线。

建议在后继修订中由重算对象固定规范 subject，并同时比较传入信用和反馈：

```python
original = action_credit(run, credit.sequence)
original_subject = original.subject_digest()
if (credit != original
        or credit.subject_digest() != original_subject
        or feedback.action_subject_digest != original_subject):
    raise ValueError("stale or altered action/config/lineage")
```

如果此类型进入外部反序列化入口，还应增加类型/范围的严格校验。行为验证应至少覆盖原时刻 1 被替换为 True 或 1.0 且反馈 subject 同步变更的拒绝，同时保留规范信用的成功路径。任何新执行均应使用新记录编号和文件名，保留 R1 原件身份。

## 数学与实现核对

### 尺度和舍入

输入字 d 的实值为 d/2^24；存储状态 S 的实值为 S/2^61。因此 F=2^37、首事件 S=Fd、读出 trunc₀(S/F) 正确。实现没有把 Q24 投影再送回 Q61 状态。平方读出误差除以 width·2^48，将 Q24 字的平方转回实值的均方误差。

积分先计算 τ(old−drive)/(τ+h) 的向零商及带符号余数，再按完整值的符号修正一单位。这与冻结 Rust 的实现相同，避免错误地只截断偏移量。合法范围内 |old|、|drive|≤2^64、τ<2^37、h≤2^64−2，τ(old−drive) 的绝对值小于 2^102，分母小于 2^65，处于原 i128 算术范围内。Python 的大整数不会掩盖该有效域内的中间溢出问题。

### 一阶与二阶响应

未量化 shadow 系数 a=τ/(τ+h)，a′=h/(τ+h)^2，a″=−2h/(τ+h)^3。代码在同一旧 shadow 上计算 e′=ae+a′(y−d) 和 r′=ar+2a′e+a″(y−d)，与逐步求导相同。首事件对 τ 无依赖，两个初值为零。

这些响应属于未量化的离散隐式 Euler，不是连续 ODE 的精确解，也不是量化整数程序的导数。PROOF 和 README 已明确这一边界。每坐标保存常数个递推量不代表 Fraction 分子/分母具有常数位宽；后续 HIA 仍需独立的有限精度表示和向外误差传播。

### 全区间曲率界

对固定间隔 h>0，a 随 τ 单调增加，而 |a′|、|a″| 随 τ 单调减小。故 upper_tau 给出 a 的上界，lower_tau 给出后两者的上界。每步 shadow 是以前输入的凸组合，使用先前输入的最小/最大值确定 |y−d| 的统一上界有效。

曲率递推先更新 second，仍读取旧 first，再更新 first；它对应证明中的 M_n=A_n M_(n−1)+2D_n T_(n−1)+E_n C_n，没有误用新的 T_n。归纳界覆盖整个实 τ 区间，有限参数采样只是检查实现；README 将二者分开陈述，未把 201 个采样说成全区间证明。

### 量化与有限编辑界

每次 Q61 完整值向零截断的误差小于 1/F，状态半径 B_n=a_n B_(n−1)+1/F 正确。h≥1 给出 a≤τ/(τ+1)，从零初值归纳可得 B≤(τ+1)/F。每个 Q24 读出再增加小于一字的误差。

候选 τ 从原首事件重新初始化，未复用旧配置的 checkpoint。用基线和候选两端的量化半径，加上两个 Q24 投影误差，以及整个连接区间上二阶导数界产生的 Taylor 余项 M·Δτ²/2，得到代码中的有限响应界。首事件半径、tangent、实际编辑响应皆为零，投影项特别取零正确。

### Oracle 独立程度

整数 oracle 直接对完整有理数 (τ old+h drive)/(τ+h) 使用 Fraction/int，独立于被测的商、余数和符号修正实现。闭式 shadow oracle 展开所有历史输入的乘积权重，并通过乘积的对数导数求一阶响应，独立于在线 eligibility 递推。有限差分仅使用闭式值，允许 Fraction 的非整数 τ。

中心或单边间隔 h 的差商，与中心/端点的一阶导数之间均可用 hM/2 控制；代码在参数端点选择单边差商，其余选择中心差商，所用二阶导数界区间包含全部取值。

现有 oracle 独立验证值和一阶导数，不应扩称为独立闭式二阶导数等式检查。二阶递推在本复核中通过解析求导核对，面板中还做有限的曲率包络采样。数值参考及其 oracle 都是 Python；源文件摘要匹配不等于 Rust/HIA 跨语言执行验证。

## 身份与生产边界

配置摘要的 domain、两个 32 字节摘要、generation/width/τ/37 四个大端 u64 与冻结 Rust 一致；非零代际范围与原 Generation 类型一致。输入前缀摘要包括真实输入字、prediction、NDU 摘要、输入摘要、序号和时刻，以及调用者提供的 scope/objective/body/runtime/clock epoch/run/writer epoch。合法未来观察只扩展哈希范围之外的后缀；参考入口仍会先验证整个提供的 transcript，且最多接受 512 事件。

反馈主体必须关联动作，时间不得早于动作且不超过明确延迟限额。这些是调用者数据的一致性条件；source_header_digest、writer epoch 和 clock epoch 不是该脚本认证的 owner 事实。当前实现没有从已见证历史读取输入、没有重读生产 lineage/fence、没有创建候选 generation/config 的生产定义、没有产生 Evaluation/Selection/NextUse 或采用 receipt。

返回的有限编辑结果没有单独保存完整 Feedback 或其摘要。现有 R1 通过代码、固定随机种子和原始输入面板可复现，但不能仅凭单条比较记录独立查看其 target、反馈到达时刻和延迟策略。生产证据接口应保存规范 Feedback 及其 owner 绑定，而不是把当前结果字典直接升格为采用凭证。这是后续接线要求，不改变 R1 原件已经记录的实验范围。

固定平方读出目标不同于生产整数平均绝对预测误差信号，也不同于全系统 NDU。tau 编辑可改变后续动作和观察分布；固定驱动反事实不能证明真实未来净效用。文件已保留改善、恶化、相等、量化平台和成本反转，且显式报告 owner adoption 为零、真实未来效用为空。

本轮应把数值推导参考记为已完成审阅，并把规范动作 subject 收紧及真实 owner/HIA 接线分别保留为后续工程事项。

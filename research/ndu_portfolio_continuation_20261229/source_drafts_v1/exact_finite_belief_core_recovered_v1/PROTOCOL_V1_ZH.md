# 精确有限联合 belief 更新核心：V1 源码合同

状态：SOURCE_ONLY。只写源码、人工核式、AST 与文件身份；没有导入候选、构造案例的 Fraction、调用 update、求根、模型、媒体或训练。当前补上声明的有限联合模型内从 `(S,b,a,y)` 到新 belief 的最小接口；不是新的理论最优性声明，也不是自然 encoder 已接通。

## 1. 依据与独立边界

依据 ROOT 已接受的 `BELIEF_NDU_CONTROL_V2_ZH.md` 式(3)–(4)以及 `APPROXIMATE_BELIEF_POLICY_V1_ZH.md` 的零支持、共同策略与未知误差边界。两篇原文、冻结和 ROOT 接受门的完整 bytes/SHA 放入 `SOURCE_PINS_V1.json`，不改原稿。

此核不计算 NDU、critic、费用、风险、梯度或策略。准确实现有限输入的 Bayes 代数不能证明原输入是实际世界的后验/联合律。学得的 posterior、真实联合核、统计覆盖和完整物理成本在结果中仍为 `None`；SHA 绑定不认证来源真实性。

原神经 encoder→初态仍需独立适配器：它要提供同一实际 episode 的可见证据、mask、task/model/history 版本及一份本核允许的精确 prior。将浮点网络输出转成有限有理 prior 的量化、误差与零支持策略是新的接口，不由本核静默实现。HCSN 真实生成状态、owner epoch/预算、原生 HIA 图和 decoder 仍未由本包实现。

## 2. 唯一公开调用与精确输入

`exact_finite_belief_v1.exact_update.update(request)` 为唯一计算接口；没有 CLI、文件读取、网络、数据库或自动落盘。导入该模块只定义常量/函数/类型，不执行案例。

`request` 必须为普通 `dict`，键集合恰为：

| 键 | 值 |
|---|---|
| schema | `hepta.exact-finite-belief.request.v1` |
| hidden_states | 1–8 个唯一 ASCII token 的 tuple，同一有序空间用于 x 与 x′ |
| actions | 当前可见状态的 1–8 个唯一合法动作 token tuple |
| outcomes | 1–16 个唯一 `(next_visible_state, observation)` token 对的 tuple |
| prior | 长 N 的 tuple；每项必须 `type(value) is Fraction` |
| kernel | tuple，形状 `[A][N][N][Y]`，语义 `K[a][x][x′][y]` |
| selected_action | actions 中的一个精确 token |
| observed_outcome | outcomes 中一对，或预测模式的 `None` |
| context | 恰有 task_sha256、model_generation_sha256、history_sha256、visible_state、step |
| origins | 恰有 prior_sha256、kernel_sha256、action_sha256、observation_sha256 |

token 长1–64、字符集合 `[A-Za-z0-9_.:-]` 且首字符为字母或数字。SHA 为64位小写十六进制。step 是普通 int，范围 `[0,2147483647)`，拒 bool。观察为 None 时 observation_sha256 必须 None；实际观察时必须有语法有效来源 SHA。其他来源不得未知、None 或空值。

dict 先核固定长度/键集合；tuple 先核维度，再遍历系数。拒 list、Fraction 子类、float、int/bool 概率、负数、>1、非规范有理表示、分子或分母超过64bits。所有来源字段、已选动作和观察字母表先检查，再进行概率复制或 Bayes 算术。核不猜未知字段、不补 epsilon、不把未知观察插入字母表。

每项 Fraction 复制到独立对象，顶层与来源/上下文 dict 转成不可变 tuple 快照。正常公共 API 下不借用调用者的可变容器；不保证抵御调用者恶意修改 Python 私有属性、monkeypatch 或同进程代码执行。来源字节/实际可见时序仍须上游核验，本核不授予读取 future target 的权限。

## 3. 归一化与联合更新

在结构和逐项检查后，先绑定完整输入的 canonical bytes/SHA，再检查：

`sum_x prior[x] == 1`，且对全部动作及全部当前 hidden state，有 `sum_(x′,y) K[a][x][x′][y] == 1`。

等式为 Fraction 精确相等，不容差、不除以一个“近似总和”修正。其他未选动作也必须有完整合法行。原动作集必须对隐藏状态共同合法；核只验证所声明列表，不能从一份表证明真实执行权限。

对已选 a，逐项计算：

\[
m_y(x')=\sum_x b(x)K_a(x,x',y),\quad q_y=\sum_{x'}m_y(x'),\quad
b_y(x')=m_y(x')/q_y\;(q_y>0).
\]

直接使用一份联合观察键与联合核，不接受“先分别给音频、文字、帧、视频似然再相乘”的接口。同源四份证据的重复计数不是本核的模型。

所有 q 与正质量 posterior 均再次精确核和为1。q=0 时 reachable=false、posterior=None，绝不作0/0、均匀占位或把它算成已观察样本。最终结果只有三种：

| status | 含义 | posterior / next_visible_state / next_step |
|---|---|---|
| PREDICTED_ONLY | 未提供实际观察 | 全部 None；各预测分支仍完整保留 |
| UPDATED | 实际观察在声明字母表且 q>0 | 精确 posterior；该分支 s′；step+1 |
| SUPPORT_MISMATCH | 实际观察在字母表但 q=0 | 全部 None；保留预测表及实际 observed_q=0 |

观察键根本不在字母表时，提前抛 `UNKNOWN_OBSERVABLE_OUTCOME`；这是合同域不匹配，不猜其概率。SUPPORT_MISMATCH 也不自动 fallback、改变核或增加费用/备份时钟。调用者必须停止该精确模型路径或另行采用已冻结的合法失败合同。step+1 是离散更新索引，不声称新增一次免费 NDU backup。

## 4. 完整身份和不可变证据

结果为 frozen `BeliefResult`，含有序 q、各 posterior、reachable、观察状态、来源绑定、完整 input_record bytes、result_record bytes 与结果 SHA。内部计算 request/prior/kernel/action/observation 五份内容 SHA；kernel 内容包含全部动作/状态/观察排序和全部系数。完整 request 还包含全部 context/origins。

canonical 使用 sort_keys、紧凑 ASCII JSON、禁止 NaN；Fraction 编成 `[分子十进制字符串,分母十进制字符串]`，不走 float。input_record/result_record 各最多1MiB。两份是证据 wire，不能直接把 JSON 字符串对当作 update 的 Fraction 输入；未来重放器须另行严格构造并绑定原 wire。

外部 origins 是已声明来源引用，当前 `provenance_authenticated=false`。controller 应把正确的实际 history/action/observation 原件与返回 request/result SHA 一起提交；本核不验证原件存在、签名、owner 防回滚或观测权限。旧结果不能只改 model/history 标签复用。

## 5. 有界逻辑工作与错误

工作在发生前计数；超过 cap 不退款。全部概率复制、显式规范 gcd、归一、预测、分母除法、canonical/hash 均计入返回 work。未选动作的输入归一验证也收费。valid 最大形状下的上界如下：

| 直接操作 | 上界 |
|---|---:|
| coefficient_checks / canonical_gcd_calls / fraction_copies | 各8200 |
| zero_constructions | 实际最多226，硬帽256 |
| fraction_additions | 9496 |
| fraction_multiplications | 1024 |
| fraction_divisions | 128 |
| normalization_checks | 82 |
| support_checks | 16 |
| canonical serializations | 实际6，硬帽7 |
| SHA calls | 6 |
| serialized bytes / hashed bytes | 4MiB / 3MiB |

9496 = 输入行8192 + prior8 + prediction1024 + 各q128 + posterior归一128 + q总和16。不是逐动作全部预测，Bayes 只对一个 selected_action；完整核身份/归一仍覆盖A动作。0分支不执行 posterior 除法。

输入64bit并不意味着中间结果也只有64bit。单个 q 有最多64个分母<2^128的乘积项，取其共同分母 L<2^8192；有效概率下 q=Q/L、m=M/L，0≤M≤Q≤L。posterior=M/Q 经约分后分子/分母也≤8192bits。16个 q 的朴素累加用共同分母乘积保守界131072bits；内部每个 Fraction 返回结果检查这一硬帽。无效输入归一最多128项、数值≤128，其中间位数也低于该帽。

8192是最终有理数和共同表示的界，不是 Fraction 库内部临时交叉乘积的界。除法在约分前可出现保守9216bit的分子/分母；一般库内部步骤不逐条计量。上述是有理表达式大小和直接 Python 层操作界，不是整数 limb 指令量或 wall-time 上界；integer_limb_work/physical_cost 保持 None。结果 wire 各概率最多约2467十进制位，最多153个有理值（144个预测字段，加9个实际观察重复字段）及有界metadata在1MiB帽内；实际编码仍检查长度，不因理论上界绕过门。

`result_record.work_before_result_encoding` 明确是写该 record 前的快照；`BeliefResult.work` 才包括最终 record 编码与结果 hash。外层将其写盘时的 I/O/包/owner 成本另计，不能写成免费planner。

已识别的输入/工作错误抛 `BeliefContractError`，携带固定 code、当时 work 和可用时的 request_sha256；无效输入未必能生成完整 canonical record。异常不会返回可提交状态。未知系统异常及外层 deadline 原样传播，本核不吞掉它们；此核不写文件，外层资格必须先保留有界输入，再完整保存拒绝/异常与部分结果。硬杀/盘满不保证最后 JSON。

## 6. 固定手工资格设计，尚未执行

`MANUAL_CASE_PLAN_V1.json` 固定8个功能案例、20个拒绝案例，共28个未来调用；每例1次 update，无自适应换样。8功能包含零支持合同失败，不把它当成一个可继续的自然模型结果。

案例前置源码/输入/原件清单必须另冻结；所有来源 SHA 要在未来资格用实际案例输入原件绑定，不能把占位摘要当已认证数据。正例预期由手工代数固定，资格可另写独立整数/有理参考，但当前没有参考求值/执行入口。未来 proposed 上限：1 CPU、AS256MiB、内部60秒、完整树90秒、外层120秒；source+RUN+route 末审后只有 Runtime 执行。

当前没有重复的理论求解器、NDU actor/critic 或自动训练环。未来同一冻结 critic 的 continuation 矩应基于 `(s′,posterior)` 上的完整 critic 值与本 q；本包未提供隐藏状态均值冒充该矩的捷径。自然模型误差和完整反馈误差仍须分别满足两份依据稿的条件，未被 exact 算术自动校准。

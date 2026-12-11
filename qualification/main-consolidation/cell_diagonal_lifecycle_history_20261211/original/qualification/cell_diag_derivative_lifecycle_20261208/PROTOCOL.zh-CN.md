# diag-SSM 导数 trace 的生命周期验证

这是一个新的研究模块验证，输入、参数和独立 BPTT/有限差分 oracle 来自 #8211 的两个既有 diag-SSM 案例。它不增加独立任务样本数，不复跑旧 11-case campaign，不调用优化器，不产生 EVAL/采用或外部授权。实际算子仍固定 #8202 的 `60f4d38498221be8083edd5e7ab19b8c7fcc8de8`。

## 1. 数学对象与 batch

batch=2 明确是两个独立的 recurrent state 行，各自维护 h 和逐参数 e；共享同一组固定模型参数，最后按已固定 sample weight 汇总两行的参数梯度。它不是把两个状态行混成一个“单序列”。每次 advance 同时核对 stream ID、连续 ordinal 和顺序固定的 row IDs。

对编码器参数 p 的所属隐藏坐标 j(p)，实际 diag-SSM 给出：

    n = tanh(x Wx + bx), α = sigmoid(decay)
    h' = α h + (1−α)n
    e'[p] = α_j(p) e[p] + B_j(p),p

Wx、bx、decay 的即时项分别是 `(1−α)(1−n²)x`、`(1−α)(1−n²)`、`(h−n)α(1−α)`。e 为 `[batch, P_encoder]`，没有构造 H×P dense sensitivity。每个状态行的 e₀=0、h₀=0 与参数无关。源代码 `_step` 提供实际 n、α 与前态，研究模块只补导数递推。

terminal λ 和四个 head 参数组的直接梯度由冻结 head 的真实 `_head`、真实稳定 `_coarsened_loss_and_gradient` 及链式法则得到。encoder 梯度为 `Σ_rows λ_row[j(p)] e_row[p]`。该证明针对固定参数、固定输入、固定本地目标的实数递归；本轮只在已验证的普通浮点域比较数值误差，不声称任意浮点映射处处可微或所有有限 decay 都严格收缩。

## 2. 固定来源与生命周期

模型身份包含真实源码 SHA、完整 config 与运行维度、optimizer step、所有参数的形状/dtype/原字节；另固定 encoder layout 和 owner 映射。外部预冻结 PLAN 提供预期身份。每个公开操作都复核当前模型，参数/head/layout 改变会被拒绝。原 Model 方法没有被 monkeypatch；独立 profiler 通过真实函数 code object 计量调用。

h/e、stream/row IDs、ordinal、前缀摘要、running/pending/taught 阶段和教学 ticket 在同一 canonical snapshot 中保存。恢复必须使用调用方在读取前已经固定的 SHA。body 与调用方现场自算 SHA 的一致性不能证明可信保管。本模块没有外部签名、可信时间、反回滚或全局一次性 ledger；恢复旧 pending snapshot 仍可能产生相同 proposal，未来 owner 必须按事件身份去重。

模块私有保存状态数组，对外只给复制的 h/e。caller 仍须遵守单线程无并发参数写入；Python 对象边界不被描述成对恶意同进程代码的隔离。

## 3. 教学身份与正文分开绑定

冻结目标含独立 `evidence_id`、mask/weight 正文字节摘要、action 张量摘要以及真实 loss 版本。head 由整个模型版本固定。ticket 保存 terminal h/e 与 action 的原字节，并记录其 ordinal；随后继续观察不会把新状态替换进旧目标。

本轮的标签正文早已存在于前次合成 fixture；所谓延迟教学仅指在冻结后延迟交付/使用正文，并不意味着本轮获得了新的独立结果观测。相同正文但 evidence ID 不同会拒绝；相同 ID 但 mask 或 weight 不同也会拒绝。目标缺失、label body 缺失或任何正权重行仍全允许时，整个 ticket 保持 pending，不调用 head/loss，不自动铸造零损失教学事件。

原 `_coarsened_loss_and_gradient` 合法支持 all-allowed 的零信息目标及其零损失。本教学接口主动选择更窄的 pending 策略；没有改变或否定原损失合同。

输出仅为带完整身份的原始梯度 proposal 字节。没有参数更新、Q32 量化、优化器步、训练收益声称或 evaluator 签发。

## 4. 两个恢复层级分别计名

每个已保留数据集执行以下固定路径：

1. 主进程推进 5 步，每步落盘 h/e snapshot，在第 2 步另保存外部固定摘要。
2. 主进程在第 5 步冻结目标，立即 teach 得到原始 proposal，并保存 taught checkpoint。
3. 新 Python 进程从该第 2 步 checkpoint 恢复，推进剩余 3 步，必须产生与主进程逐字相同的 terminal pending snapshot。
4. 该子进程继续推进两个观察，再把 pending checkpoint 落盘并在**同一子进程的新对象**中重新读取；此时 active ordinal=7，但教学仍使用被冻结的 terminal ordinal=5。
5. 延迟 proposal 必须与主进程立即 proposal 逐字相同。另读取 taught checkpoint，保留已教阶段；首个数据集验证重复 teach 被拒绝。

第 3 项是新的操作系统进程恢复；第 4、5 项是同进程新对象的持久化重载。它们不等于 production daemon 冷恢复或 owner 已接入。

## 5. 对照、预算与停止条件

两个案例每个 46 个全参数梯度，都对照此前真实 BPTT 和三档全部 138 个 FD 导数估计；本轮不重新计算 FD。即时与延迟方案另要求 proposal 字节一致。第 2 步 h/e 还与前次原始 trace 数组比较。

完整预算为 4 次 Model 构造、8 次源 initial_state、20 次真实 `_step`、4 次 `_head`、4 次原 coarsened loss；源 `forward`、BPTT、fit_step 和新 FD 均为 0。两个子进程分别计量再与主进程相加；构造函数的 None return 与其他方法的非空成功 return 分开记录。17 个明确拒绝例覆盖重复/跳步、错误 stream/row order、encoder/head 版本、layout、h 或 e 的 checksum、恢复 stream、action、目标身份/正文、ticket 和 taught 恢复重复教学。拒绝前后快照必须相同，真实算子调用计数不得增加。

虽然单份导数 trace 只有 O(batch×P_encoder) 个数，本研究每次 identity 检查都会读取源码文件并完整序列化/哈希所有模型参数（包括 head）。冻结 ticket 还保留另一份 terminal h/e，审计快照另占存储。报告将单列这些合同检查与日志开销，不据 trace 维度压缩声称整体 API 已达到最优性能或优于 BPTT。

一次 Colab CPU campaign，使用已安装 NumPy，无依赖下载。运行前冻结全部源码、fixture、计划和外部身份摘要。任何案例失败都保留当前前缀/原错误，不更换 checkpoint、目标、种子或阈值。只读 artifact QA 不算新 campaign。普通案例的通过仍不能推出在线参数更新后的精确性；这种场景须另行拒绝、重放或显式截断，不能继续沿用旧 e。

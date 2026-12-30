# HIA 单轴预检的执行接线补充 V2

本补充保留 V1 Core、汇编、16 个用例和安装契约原字节。没有调用 parser、verifier、lowering、模拟器或原生代码。它修正六参数函数在真实四成员 owner 中的使用范围，不新增执行授权。

## 1. 固定为新模型调用轴

cost 与 remaining_budget 的单位固定为 neural_calls。该入口只用于含至少一个新的真实 image/video/text/speech 模型调用的生成批次；每个调用必须由受信 adapter 的不可变 cost profile 报价。request_mask 的位固定为 T=1、I=2、S=4、V=8，available_mask 必须由本次具体动作及当前真实 phase 导出。模型已经加载只说明能力存在，不说明当前 initialize/readout/advance 合法。相同成员不能在一个批次出现两次。

decision 成员不占自然模态的隐藏第五位，其报价经独立 decision ticket 扣除。STOP、WAIT、cleanup、close、已提交 outbox 重读和 replay 使用原 owner 分支，不送入要求正 neural_calls 的本函数。一次调用返回 1 仅表示这些整数必要条件通过。

另外三个轴 dense_macs、events、output_bytes 可以合法为零。它们必须分别用 checked-add 聚合真实报价、比较各自余额，并与 neural_calls 在同一个原子准入事务中扣除；不能对三个允许零的轴重复调用本正费用函数，也不能把四轴换成一个价格标量后宣称全部满足。

## 2. 完整世代与原子门

真实准入仍要求逐成员完整 run/task/request/capture 身份、全部 Binding、epoch、revision 和 state_digest；拒绝 pending、failed、stopped/phase 不合的请求，并检查 deadline、操作额度、保留字节及 cleanup/close 余量。调用方应从 owner.inspect 与受信 adapter.validate 取得这些字段。调用者填写两个相等字典不证明新鲜性。

已审 restore_portfolio 只增加 epoch，保留 revision。因此旧 worker 的 expected_revision=7 与恢复后 current_revision=7 可以让六参数函数返回 1，即使 epoch 已由 0 变为 1；真正 owner 必须拒绝旧 epoch。这个反例说明 revision equality 只是必要预检，不是完整 fencing。不得静默把 epoch/revision 打包或截断 hash 来隐藏接口缺口。

precheck 与昂贵模型执行之间，仍以原 JointOwner.admit_batch 的事务重检为权威。先通过本函数再无条件派发违反接线合同。已付决策的结果必须来自 committed decision payload，并连接原模型状态锚点、post-decision frontier 与恢复规则；本函数不校验 critic、NDU 值或 paid selection。

## 3. 能证明的进展界

若每次新的生成批次在同一成功准入事务内扣除整数 c_i>=1 个 neural_calls，且不退款，余额满足 B_n=B_0-sum_i c_i>=0。因此成功准入的新生成批次数 n<=B_0，并且 sum_i c_i<=B_0。不同批次可有多个调用；这个界不是墙钟界，也不控制未准入的宿主工作、失败前物理工作或无限 WAIT。那些费用和停止条件由独立配额及实际计量处理。

V1 的 Core 真值命题保持：对合法 u64，输出恰为 mask 子集、正费用且不超单轴余额、revision 相等的合取。其实际 parser/机器码/ABI 一致性仍待限定资格执行。单函数真值与所有 owner 事务逻辑的组合证明是不同层次，不能由前者替代后者。

## 4. 后续可执行资格范围

后续由唯一 runtime 执行者在正式发现的工具合同下准备并冻结资格：原 Core/汇编身份、实际选定后端与 installed manifest、16 个确切 u64 输入、原生输出和独立目标检查。若服务没有对应 profile，记录阻断，不发明浮点或 typed module 接口。所有数值参数仍以不窄化的 u64 wire 形式传输。

本补充不声称 HIA 已实现浮点 NDU、HCSN 前向/反向或整个多模态模型；它将 HIA 的离散控制与持久 owner、实际数值后端的接点具体化。

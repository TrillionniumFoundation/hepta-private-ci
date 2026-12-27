# learned8 → Walsh 初值 → 完整原生递归 NDU：有限资格合同

本包是一项新的、尚未执行的接口数值资格。原 428 成功矩阵、原 pure8、原五个 group-v4 记录模块及其实际结果保持不变。全部十个 learned8 数值候选逐字复制；新代码只提供已保存输入准入、明确的调用观察、有限 study、原件读回和独立执行器。不加入另一个 actor residual 实验。

## 输入与旧结果的关系

输入唯一来自已经保存的两条训练上下文：原 C0 compact 的 63 个数组及原 Walsh 第 2 次 forward 输入的 gain/bias/mix 三块。17 个原参数块保持其实际 F64 原字，新增三个 Walsh 块沿实际原件恢复。旧 42 个 G/M 数组在本资格中是固定数值输入；没有新的 bank、目标、foundation encoder、硬 codec 或评分读取。

原 428 的 journal 只按其原 reader 格式读取一次，选取已实际定位的 `call_000015_return` 和 `call_000434_return`。恢复值是无行为的 dict/tuple/Fraction/ndarray，不构造、重封或运行旧 Tree/Objective。完整旧 journal 的字节身份在读前后核对；旧 archive 此次核完整文件 SHA，成员 SHA/CRC 依赖原始成功 receipt，明确不冒称再次展开旧整 ZIP。新的 pure8 小 archive 则完整流式核两层 ZIP 的每个成员、SHA、CRC、EOF，并与当前五个 group 模块及三个原 readout 资格模块逐字相等。

零混合候选是一棵**新执行**的动态树，用于与上述保存字对照。它仍付完整 learned endpoint 的计算费用，只是不调用新的 C0。比较涵盖 21 节点四状态、16 维读出、四组 head 原值与输出、actor/log-policy/reach 和 innovation p。新 owner/node/tree seal 因新增接口而不同，不要求它们冒充旧身份。

## 固定矩阵与导数

参数数目为 825327 + 792 + 3144 = **829263**，22 块。3144 = 8×8×49 potentials + 8 mixture。potentials 用原 pure 源的固定索引模式；zero mixture 为 0，非零 base 为 1/2，不使用随机搜索或真实目标拟合。

矩阵固定为：zero-mix 动态树 1 棵、非零 base 1 棵、同一联合方向的 ±h、±h/2 共 4 棵动态树，以及同一非零 owner 的 static 根 1 棵。总计 **6 dynamic + 1 static**，2 个 central FD，1 次完整 native cotangent，1 次完整物理 VJP。h=2^-13，第二步长为 h/2；门限保持 `1e-8 + 2e-5 max(|FD|, |analytic|)`。不执行 missing 离散掩码的整树 FD。

联合方向同时覆盖全部 22 参数块与保存 embedding 的切向方向。每块非零并经过原箱约束内部检查。两步长沿同一方向，只认证这一维的局部链式一致性，不推出全空间 Jacobian、Hessian 或全局误差界；分块贡献保存并不排除块间误差抵消。

设原保存叶值为 G_h。只在非零 base 构造一次固定系数 c_h 和一次 anchor H_h^0。四个扰动使用同一个连续扩展

`G_h(theta) = G_h(saved) + sum_m <c_hm, H_hm(theta)-H_hm^0>`。

这不是硬 codec 的路径导数，也不是新自然质量。native recursive cotangents 产生 terminal-quality、actor logits、innovation probability 和完整 state bars；`attach_leaf_bars` 恰一次把 terminal-quality bars 映射到四 head bars，然后新 adjoint 恰一次走 21 节点和 20 边。每个 C0 state seed 已含在四块 carry 内，不再把 preference features 加第二遍。

根 carry 聚合后只执行一次 Walsh initial pullback、一次 project pullback、一次原 input bridge pullback。直接 embedding/missing 条与桥返回按现行顺序分别相加一次，并逐字核对保存返回。missing 的该返回是实现的形式余切，不为连续物理掩码变化作保证。

## M、费用与 static 的限定

固定 M 不随 head/readout 变化。因此本轮不能把 readout/head 的 external CE 形式导数为零解释成风险已改善。native CE pullback 仍被原接口拒绝。实际硬评分和任何采用门都不在本轮。

原参考费用和额外根初值费保持显式：两行额外费为现行 F64 的 (1/2000, 2/2000)，只扣根一次。完整 recursive 根倾斜权重与负权重 fee bar 独立核对。它们是**资格参考费**；旧 `work()` 对未标定新算子的拒绝保留，绝不借此宣称已标定自然训练/部署计算成本。

static 使用同一个完整新 owner 与同一个根状态/读出/head。其根强制 Emit，没有 C0 或第二次反向。原 saved dynamic-root M 包含 16 单位费用，static 15 单位，故单独用 `M_static = M_dynamic exp(-4/2000)`；精确 Fraction 费用差和 F64 exp 参数/返回完整保存。该一次翻译是新数值诊断，不恢复未保存的硬评分，也不拿旧 moment 冒充新 static 硬结果。

## 完整计数与保全

`COUNT_CONTRACT.json` 给出所有 49 个观察标签，合计 2985 次正常调用。其中 1920 个 q_step 各自保存原参数/状态/输入 SHA 意图及完整返回；其余调用保存完整 request 和 return。6 次输入回调、487 次 native 回调、2 次 scope 原件、120 次 C0 回调、10 次 check 原件、4 次 FD scalar 原件和最终完整 result 合计 630 个 snapshot。

所以正常结果必须精确满足：

* captures = 2×2985 − 1920 + 630 = **4680**；
* events = 1920 + 2 final ledger = **1922**；
* frames = **6602**；
* native 命令 HELLO 1、LINEARIZE 100、VJP 20、QUIT 1；
* 120 complete rollout、1920 batched ticks/3840 row ticks、127 nodes/254 node rows；
* 20 edge pullbacks/320 reverse ticks、21 head/readout pullbacks、10 innovation pullbacks。

这是新 pure group-commit 语义，不继承旧逐 tick 或逐 native callback 的同步 ACK 语义。每次独立数组 snapshot 都重新读原字并 SHA；同一 graph 内的对象别名遵旧引用规则。pending、recorded、durable 三个 frontiers 分开，只有整个组 fsync 和连续读回成功才推进 durable。native worker 为同一个纯数值 DENY_ALL 协议；本缓冲声明不扩到外部不可逆动作。

输入恢复包装为一个完整调用，其内部只有原件解析和已保存参数的原构造器准入，源代码可见；这不意味着所有构造器内部算术都被逐操作 spy。没有旧 tree、旧 C0 或旧资格 replay。候选基本算术成本另列 readout ledger，不能用调用标签总数代替硬件计时。

成功必须同时具有新 source/环境/actual root authorization、完整 study 返回、正确实际计数、完整 GROUP_CLOSE、全部 4680 typed captures 一次全 journal 扫描、两层全成员 SHA/CRC/EOF 归档，以及实际 normal exit0/complete/durable 两流。reader 只读数据，不导入或调用数值对象构造器。保留所有返回、失败前缀、OPEN/pending/unknown；metadata 或读回失败不能凭数据尾帧结构完整转为成功。

## 资源与剩余范围

预注册 work600s、child780s、normal900s、CPU450s/451s、AS3GiB、normal1CPU/4GiB、线程各1、nice15；原件准入最多180s。记录 raw cap1536MiB、science ZIP2GiB、outer ZIP4GiB、启动磁盘门7GiB。所有上限都是硬边界，不是保证一定完成。全量 typed 读回计入 work；最终失败保全仍尝试封口，I/O poisoned 不重试。

这些数目基于旧 428 的保存量与明确的新矩阵，是工程预算，不声称已证明任意数据下输出小于上界。实际包/返回/CPU/墙钟与前缀计数会作为原件保存，遇边界即真实失败，不扩大预算继续。旧环境是原 ROG Python3.14.4/NumPy2.3.5；pure8 成功是在独立 desktop codec 环境，源相同而运行环境不同，故本轮重新严格使用 ROG 既有锁，既不安装环境也不冒称它们相同。

本资格完成也不等于：新 head/readout 改善 routing、新硬 CE/NDU 提升、新费用可部署、真实 holdout 泛化或学习成功。它只将当前两条保存输入的连续叶扩展、原生 C0、learned8 与全 carry 反传接成可审计的有限链。

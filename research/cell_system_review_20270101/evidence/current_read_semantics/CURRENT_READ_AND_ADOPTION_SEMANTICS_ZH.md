# 跨 owner 读取与参数采用时刻的形式语义

日期：2027-01-01（America/New_York）。

## 结论与用途

Cell 的权重更新会同时涉及参数 CURRENT、独立选择策略、数据来源、NDU 和原执行授权。实现应分别记录“读取了什么”“这些状态何时共同成立”“哪一次执行获准使用它们”。本节给出一个可复核的条件引理、完整有限调度枚举与三个反例，用于约束参数采用协调器的语义。

连续两轮读取到相同、不可复用的 owner 版本向量，可以证明检查期间存在共同快照。该快照不会自动延长到随后的计算或外部效果。实际执行继续由原 FinalUse、attempt fence、WAL 与取消／恢复协议决定。本文没有向产品增加授权来源，也没有把模型枚举当作 Rust 并发实现的验证。

经典原子快照研究处理从多次局部读取获得一致全局状态的问题；线性化则要求每个操作可解释为在调用与返回之间的某一点生效。这两个概念是以下论证的基础。[1][2] 本文使用最简单的等值双轮读取条件，不声称实现了文献的完整 wait-free 算法。

## 1. 单调版本下的共同快照引理

设有有限个 owner，编号 \(i=1,\ldots,n\)。对每个 owner：

- 读取具有一个明确的原子观察点，返回完整状态绑定 \(v_i\)。
- 任何属于本次声明范围的、版本化 owner 状态变化都会改变该绑定；一个绑定失效后不再复用。自然时间流逝及到期谓词另行检查，不要求时钟推进自动改变版本。单调递增且不回绕的 incarnation／epoch／generation 是实现这一性质的一种方式。
- 状态绑定与其代表的相关 owner 状态必须原子更新；重启也必须改变 incarnation。状态绑定覆盖本次声明所依赖的全部版本化 owner 状态。只绑定 artifact payload、而遗漏撤销表或策略版本，不能满足该前提。

第一轮的观察时间为 \(a_i\)，第二轮为 \(b_i\)。两轮不交错：

\[
\max_i a_i < \min_i b_i.
\]

若每个 owner 的两次绑定相等，即 \(v_i(a_i)=v_i(b_i)\)，则它们在整个区间

\[
I=[\max_i a_i,\;\min_i b_i]
\]

共同成立。

**证明。** 绑定不复用且覆盖相关变化，所以两个相同观察值之间没有相关状态变化。对每个 \(i\)，状态在 \([a_i,b_i]\) 恒定。两轮顺序保证 \(I\) 非空，而且 \(I\subseteq[a_i,b_i]\) 对所有 \(i\) 成立。因此任取 \(t\in I\)，整个版本向量在 \(t\) 同时成立。证毕。

这里使用的是每个 owner 的实际观察点，而不是函数调用开始时间或请求里携带的时间。如果一次文件读取没有稳定字节、完整版本或原子替换保证，须先由原 owner 的读取协议解决该问题。两次摘要字符串相等本身不构成上述前提。

该引理是条件正确性结论。简单双轮读取在持续写入下可能一直失败，不具有自动的 wait-free 进度保证。重试必须受原预算和取消规则约束。

## 2. 共同快照与使用时刻

令 \(u\) 是随后计算的开始时刻，且 \(u>\max_i b_i\)。上面的引理没有约束 \((b_i,u]\) 内的修改。例如一个 owner 的事件顺序为：

1. 第一轮读取版本 0。
2. 第二轮读取版本 0。
3. owner 撤销旧版本并前进到版本 1。
4. 计算开始使用先前保存的版本 0。

两轮检查确实拥有一个一致快照；它们没有证明第 4 步仍获准执行。把检查次数增加到三次或十次，也不会消除最后一次检查之后的区间。

产品可以采用原有的不同执行合同：

| 原执行合同 | 需要绑定的语义 |
|---|---|
| 已获准的在途 lease 在到期前继续有效 | 使用原 lease 的发行／取得线性化点、主体、操作、到期和取消约束；后续撤销如何影响在途执行由原合同决定 |
| 撤销必须在计算提交前生效 | 使用原协调 owner 的条件提交／fence，或在同一受控临界区中校验并提交 |
| 只要求消除异步等待期间已发生的失效 | await 后重读真实 owner，并在原 before-compute 钩子再次检查；准确报告这一较窄保证 |

独立 owner 的顺序校验不能被注释为“跨 owner 原子事务”。已有 journal mutex 也不能在等待远端 issuer 时长时间持有。协调器应复用原 authority 与执行入口，不能用一个新布尔值代替它们。

## 3. 时钟是另一个会变化的条件

即使所有版本都不变，资格也可能因为到期而改变。对于排他到期的抽象合同，读取前 \(t_0<d\)、读取后 \(t_1\ge d\) 已足以构成反例。实际 V2 reader 保留原包容边界：仅在 `now > expires_at` 时拒绝，等于到期时刻仍满足该时间检查。因此对应产品反例使用 \(t_0\le d<t_1\)。脚本分别记录两个合同，修复没有把实际 reader 的边界改成排他到期。

本轮候选的 owner reader 在每次 durable CURRENT 重读后重新取得宿主时钟，再校验 CURRENT、签名者时间和 withdrawal admission。回调接收到第一次重读后的时间；回调结束后的检查继续比较单调性，并在最后一次 CURRENT 读取之后再次取时。保留原回调后时钟回退场景，新增覆盖最后一次 I/O 后才出现的到期和回退。

该修复的未格式化候选身份为：

| 文件 | SHA-256 |
|---|---|
| owner_service_artifact_read.rs | 44d59858d71d7fe0b0cc360a8358b23da76ce31bf132c92455b13a1522b51877 |
| shared_terminal_parameter_artifact_read_tests.rs | 17a206eee44d3e3cf171c9f0fa2d99a099b888bf2a9735dafc6487589abfd640 |

实际测试绑定后续 TESTED_SOURCE_MANIFEST 中的格式化字节，不能把以上候选摘要冒充最终测试源摘要。reader 的共享借用排除通过该服务进行的同时发布／withdrawal 安装；回调仍须遵守有界只读准备合同，Rust 的一般闭包类型没有自动提供效果类型证明。

HostV2 的实际毫秒时钟与部分 owner 的秒级合同须按原接口明确转换，并保留溢出、回退和边界检查。缓存一个旧时间值、或把调用者提供的数字当作宿主实际时间，都不能代替读取后的采样。计算自身的截止时刻仍由原执行路径检验。

## 4. 有限调度枚举

脚本 [validate_current_read_semantics.py](validate_current_read_semantics.py) 对 \(n=1,2,3,4\) 穷举下述模型的所有调度：

- 固定顺序的第一轮 \(n\) 次读取、第二轮 \(n\) 次读取和一次 use；
- 每个 owner 恰好一次独立的版本递增；
- 写入可出现在任意位置，包括 use 之后；写入之间没有额外顺序约束。

调度总数为 \((3n+1)!/(2n+1)!\)。每条调度检查共同中间 cut，并单独记录 use 时已经改变的情况。运行结果为：

| owners | 完整调度数 | 两轮相同而接受 | 中间 cut 不一致 | 接受后 use 已陈旧 |
|---:|---:|---:|---:|---:|
| 1 | 4 | 3 | 0 | 1 |
| 2 | 42 | 19 | 0 | 11 |
| 3 | 720 | 186 | 0 | 138 |
| 4 | 17,160 | 2,474 | 0 | 2,090 |

合计 **17,926 条调度**。这些是并发状态模型的枚举数量，不是学习 episode、Rust 测试数量或生产故障率；表中的比例没有现实调度概率解释。一般 \(n\) 的论证来自第 1 节的证明，而不是有限枚举外推。

完整结果和每个规模的首个 use 陈旧反例见 [CURRENT_READ_MODEL_RESULTS.json](CURRENT_READ_MODEL_RESULTS.json)。同一文件保留了没有 incarnation 的 ABA 反例：两轮都读到 \((0,0)\)，但指定的两轮共同中间区间没有这个状态。操作初始状态本来就是 \((0,0)\)，所以该反例只反驳“共同中间区间必有匹配快照”，不能声称整次操作期间不存在任何可线性化的匹配状态。读取前 1004、读取后 1008、到期时刻 1005 的时间反例则分别按抽象排他合同和实际 V2 包容合同记录。

运行命令为 `python3 validate_current_read_semantics.py --output CURRENT_READ_MODEL_RESULTS.json`。v2 实际命令退出 0；程序 SHA-256 为 `da0c75a8b1c046355e30336e3d71d9b198e5e85eb161ff7e0a976df67cb38004`，结果 SHA-256 为 `b8b0de61d8fd7445f4f27db1226edd674e620ae4d1d63fd15bf0e74bf3c4d579`。v2 使用显式异常检查、实际累计中间不一致数量，并记录 Python 优化标志与 `__debug__`，检查不依赖可被 `-O` 移除的 assert。独立组合计数复核再次得到相同四组调度、接受和陈旧数量；它不增加独立样本数。原 v1 程序与结果仍保存在原始证据中。没有运行 Rust、原生 HIA 或生产执行器。

## 5. 对 Cell 分化与下一代采用的约束

参数 payload 的正确 materialization、独立发布、选择、使用是四个不同状态变化。共同快照引理只服务于读取资格；它不改变发布决定，也不授权一次新执行。

下一代 run 应绑定完整参数与状态定义、原采用决定和新 generation。已有 run 继续使用其已绑定定义，待原 fence／在途规则完成后退出。旧 journal 不能在身份不变的情况下静默换权。对于需要改变后验或资格迹语义的分化，先使用已证明的状态迁移或明确的新段初始化，再让调度器承认新表型。

对当前 HostV2 接入的直接要求是：保留原 acquire、issuer await、FinalUse、before-compute、两份 WAL 和 pending recovery；在这些真实接点检查具体 owner。没有真实输入 producer、独立 selector 或 issuer 安装时，组合接口应明确返回不可用。功能资格和未见任务收益分别验收。

## 参考文献

[1] Yehuda Afek, Hagit Attiya, Danny Dolev, Eli Gafni, Michael Merritt, Nir Shavit. Atomic snapshots of shared memory. *Journal of the ACM*, 40(4):873–890, 1993. [作者保存的正式版本](https://groups.csail.mit.edu/tds/papers/Shavit/JACM93.pdf), [DOI](https://doi.org/10.1145/153724.153741).

[2] Maurice P. Herlihy, Jeannette M. Wing. Linearizability: A correctness condition for concurrent objects. *ACM Transactions on Programming Languages and Systems*, 12(3):463–492, 1990. [作者保存的正式版本](https://www.cs.columbia.edu/~wing/publications/HerlihyWing90.pdf), [DOI](https://doi.org/10.1145/78969.78972).


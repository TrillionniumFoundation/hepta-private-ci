# Trillionnium-Chain：去中心化在线学习与 PoUW 审计

核验日期：2026-12-09（America/New_York）。本报告依据本轮 GitHub 实时分支读取、固定提交源码、已有原始资格回执及本轮实际测试。全文的“条件证据”“本地一次性”“独立真实性”“公开共识资格”采用不同含义，不相互替代。

## 1. 结论与本轮实质交付

Trillionnium-Chain 已经有可复用的原生任务、资金、资源、结果保管与持久化组件，并非只有概念或模拟接口。最新研究候选把真实 native retained-panel 路径接入了具有生命周期风险预算的持久化 mixture ledger。这足以支持继续建设“用户获准轨迹 → 本地 Cell 学习 → 独立候选评价 → 有资金约束的贡献奖励”的系统。

当前证据尚不能证明公共网络已经具备抗 Sybil 的有用学习奖励、完整共识运行资格，或“用户和 Cell 越多就必然形成更强 foundation model”。关键缺口在独立来源与任务抽样、完整真实成本、全局不回退的风险分配与去重、实际采用及原始资金所有者的接合。单机 SQL 正确性和模型算术正确性不提供这些外部事实。[权威状态](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/97fac0fd3fc37bc971be6341bfebd8cd4b070847/config/consensus-mainline.json)、[V2 对接范围](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/97fac0fd3fc37bc971be6341bfebd8cd4b070847/docs/development/HEPTA_RETAINED_PANEL_CLUSTER_JOIN_V2.md)。

本轮具体修复 retained-panel 外部有理数解析：原先可忽略额外数组元素、接受非规范编码，并先解析巨大分子／分母再约分通过小数值边界。随后独立复核又补上整个 specification 的结构检查，防止后续成员缺失字段时先调用前面的 native metadata command。两个原始提交现已发布在独立修复分支：

- `e83ab92b85136f7db6cdfca6f89815fe841dc34b`：有理数输入准入。
- `e88f40b549bc7ed5c27157279fb11ee54b516926`：整个 specification 在读取 namespace／ELF 前准入。

最终 tree 为 `48166a8ad5eb9c712826829a11cdadc969d7a839`。24 项 panel、27 项 ledger、43 项 source-integrity 测试共 **94 个不同测试方法通过**，源码哈希与已提交 blob 匹配，工作区干净。没有 Rust 源码、Cargo manifest/lockfile、HIA 分支或 main 的修改；本 Chain 补丁没有新增 Rust 构建、训练或共识资格。已通过 ProfHepta／HeptaRuntime desktop 渠道创建 [draft PR #1090](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1090)，base 为原 `97fac0fd` 候选分支，head 精确保留 `e88f40b5`；未合并或部署。交付清单见同目录 `DELIVERY_V2.json`，原始复现、测试日志和说明已纳入上述提交；发布回读原件为 `PUBLICATION_REMOTE_ORIGINAL.json`。

## 2. 审计范围和固定基线

本轮审计盘点冻结时实时枚举到 175 个 Chain 分支；本轮后来发布的独立修复分支另行列明，不将旧盘点数冒充发布后的实时数量。该次读取中 main 未移动；相关最新候选为 `fix/chain-usefulness-mixture-current-20261209-0910`，比 main 超前 144 个提交。

| 对象 | 固定提交 | 全部追踪路径 | `trillionnium` 路径 | 其中 Rust 文件 |
| --- | --- | ---: | ---: | ---: |
| main | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | 41,834 | 1,700 | 1,621 |
| 本轮相关候选 | `97fac0fd3fc37bc971be6341bfebd8cd4b070847` | 45,294 | 1,786 | 1,682 |

候选较上一份报告的 `2ef39f13e29ebd34967d27861b581bacf5ae9293` 新增四个提交：持久 mixture、retained-panel V2 接合、有限哈希工作量、CI/source 依赖修正。完成了全部分支名称和全部追踪路径索引，并逐段检查本报告引用的核心路径；没有将索引范围冒充全部分支历史的逐行语义审计。[候选源码](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/97fac0fd3fc37bc971be6341bfebd8cd4b070847)。

## 3. 实际架构与证据层级

| 层 | 已存在的真实组件 | 当前证据能支持的结论 | 尚需实际 owner 提供的事实 |
| --- | --- | --- | --- |
| 任务与资金 | Native Node/M12、funded task、资源 reservation、原始 operation 关联 | 受既有合同约束的本地预留、观察和恢复 | 真实需求、现时权限、原始资金扣留／支付条件 |
| 固定模型执行 | pinned ELF、父／候选 artifact、数值 ABI、固定进程 owner | 实际运行声明的固定 head，与输入及进程记录绑定 | 上游 encoder、训练来源、跨模型语义对齐 |
| Label 与结果保管 | `RetainedPanelOwner`、私有 labels/exposure、reserve/persist/grade/release | 同 UID 本地只消费一次标签面板，拒绝结果替换与已知 exposure 冲突 | 独立标签保管、完整 exposure 历史、真实未见任务 |
| 统计积累 | V1/V2 条件 ledger、完整 cluster、精确资本、风险消耗 | 在声明假设下控制候选误报；本地事务、重复提交及崩溃行为可核查 | 全局 risk owner、不同主机不重复领取预算、可核查 cluster 定义与满足条件均值前提的抽样 |
| 贡献和结算 | 评价服务、改进奖金、资金 lane 与 resource owner 的分离合同 | 现有服务与付款条件可以分别表达 | 真正独立收益、唯一采用模型转换、外部实际付款或交付 |
| 公开共识 | 原生 fork/credit/target/confirmation 组件及形式义务登记 | 可审计候选组件与未闭合条件 | 完整共识运行、work-profile 安全和全生命周期联合保证 |

源码依据：[固定 panel grading](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/97fac0fd3fc37bc971be6341bfebd8cd4b070847/trillionnium/crates/trnm-pon-node/examples/support/hepta_head_grading.rs)、[retained panel owner](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/97fac0fd3fc37bc971be6341bfebd8cd4b070847/trillionnium/crates/trnm-pon-node/examples/support/hepta_head_retained_panel.rs)、[native budget 合同](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/97fac0fd3fc37bc971be6341bfebd8cd4b070847/docs/development/specs/pon/REWARD_BUDGETS_V1.md)。

Retained-panel 的本地生命周期是 ready → reserved → retired。reserve 在 target intent 前消费面板；完成固定进程计算后先持久化，再利用保留的私有 labels 计分，最后通过本地撤销检查释放结果。它不接受任意 caller 提供的成功标志充当一次新执行。但私有 label owner 仍是同 UID 的本地数据库，labels 与 exposure 文件由 operator 提供；流程正确不等于这些数据来自独立用户。[owner 源码](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/97fac0fd3fc37bc971be6341bfebd8cd4b070847/trillionnium/crates/trnm-pon-node/examples/support/hepta_head_retained_panel.rs)。

已有 V2 原始回执记录 14 个真实 native 协议场景、约 325.17 秒、synthetic labels，并写明 `model_calls=0`。固定数值 head 确实被执行；此处的零调用不能改写为“没有 native 计算”。它没有新增独立用户训练收益。回执本身的 head 为 `9d2a030...`，同时单独绑定实际源码与 native tree；不能把该历史回执直接扩张为后来所有源码的完整运行资格。[原 qualification receipt](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/97fac0fd3fc37bc971be6341bfebd8cd4b070847/docs/development/qualification/hepta-retained-panel-v2-20261209/QUALIFICATION_RESULT.json)。

## 4. 最新 mixture ledger 的数学含义

对每个完整 cluster，令父／候选损失与成本分别有有效包络。实现构造保守净收益下界：

\[
L_t=\operatorname{mean}_{i\in C_t}\bigl[p_{i,L}-c_{i,U}
-\rho(C^{\mathrm{candidate}}_{i,U}-C^{\mathrm{parent}}_{i,L})\bigr].
\]

设每臂成本 cap 为 \(C\)、净收益 margin 为 \(m\)，用

\[
X_t=\frac{L_t-m}{1+\rho C+m}\in[-1,1]
\]

更新资本。七个固定账户分别使用 \(\lambda_j=2^{-j}\)，\(j=1,\ldots,7\)。第八账户只用之前完成的 cluster：若已有 \(n\) 项、总分 \(A_n\)，先计算

\[
q=\operatorname{clip}\!\left(\frac{A_n}{2n},0,\frac12\right),\qquad
d=2^{\operatorname{bit\_length}(n+1)},\qquad
\lambda=\frac{\lfloor dq\rfloor}{d}.
\]

没有历史时下注为零。每个账户从一开始且不重启：

\[
C_{j,t}=C_{j,t-1}(1+\lambda_{j,t}X_t),\qquad
M_t=\frac18\sum_{j=1}^{8}C_{j,t}.
\]

采用八个账户的固定加权平均，不是事后选最大的账户。下注规则、权重、成本及分布合同在 trial 身份中冻结。[实现](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/97fac0fd3fc37bc971be6341bfebd8cd4b070847/scripts/dev_clustered_usefulness.py)。

若实际 cluster 净收益 \(Z_t\) 满足有效包络 \(L_t\le Z_t\)，且零假设为

\[
\mathbb E[Z_t\mid\mathcal F_{t-1}]\le m,
\]

则可预测下注使各账户成为非负超鞅，固定平均仍是非负超鞅。对候选 \(j\) 分配

\[
\alpha_j=\frac{\beta}{j(j+1)},
\]

在最低完整 cluster 数以后比较 \(M_t\ge1/\alpha_j\)，可得该候选越界概率不超过 \(\alpha_j\)，累加不超过 \(\beta\)。这里 \(\mathcal F\) 必须包含其他并发候选已经公开的信息；任意选择性抽样总体上的边际平均不能替代上述条件零假设。不同 namespace 若各自使用全部 \(\beta\)，不能自动共享一个全局误报预算。[完整条件与证明](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/97fac0fd3fc37bc971be6341bfebd8cd4b070847/docs/development/CLUSTERED_NET_USEFULNESS_V2.md)。

V2 的自适应账户还解决了 V1 固定激进下注可能无法一致检测小正均值的问题：对无限期限、独立同分布且保守归一化均值 \(\mu>0\) 的数学递推，有 \(\lambda_t\to\mu/2\)，长期平均 log 增长至少 \(\mu^2/4>0\)。实际实现最多 4096 个 cluster，故这不是有限预算内必然发现增益的保证；成本包络过宽时，实际正收益也可能没有正的保守均值。这一证明也不是对恶意数据、全局 Sybil 或付款真实性的保证。[V2 合同](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/97fac0fd3fc37bc971be6341bfebd8cd4b070847/docs/development/CLUSTERED_NET_USEFULNESS_V2.md)。

### 一个已执行的相关复制反例

为精确检查上述前提的意义，本轮另构造共享符号 \(U\in\{-1,1\}\)，两种符号各占概率 \(1/2\)，令 20 项分数全为 \(X_t=U\)。每项边际均值都为零；但观察到首项以后，后续条件均值就是 \(U\)，不满足零假设。若给这 20 个相关副本分别注册 cluster，设置首候选 \(\alpha=1/80\)、最低完整数 20，则正号路径越界、负号路径不越界，边际零均值下的越界概率精确为 \(1/2\)。仅固定 \(1/2\) 下注账户就保证正号路径 \(M_{20}\ge(3/2)^{20}/8>80\)。

将相同 20 项正确放入一个 cluster 后，实际 ledger 只记录一个完成步骤，两条路径均不越界。该控制完整执行了两种符号、两种分组方式的真实 Python/SQLite ledger，所有采用与付款标志仍为 false，模型和 native worker 调用均为零。它不反驳 V2 的条件定理，而是证明“每项边际平均没有收益”与“哈希不同”都不足以授予其条件误报保证。原始脚本和结果分别为同目录 `study_cluster_dependence.py`、`MARGINAL_NULL_COUNTEREXAMPLE.json`；不是独立用户效用实验。

## 5. 哪些情况应拒绝、哪些只能保留条件结果

| 条件 | 已实现或本轮补齐的处理 | 不应错误推出的结论 |
| --- | --- | --- |
| 外部有理数多字段、非规范表示、巨大分量、类型别名 | 本轮在整数解析前明确拒绝 | 内部长精确资本应被截断 |
| specification／member 字段缺失或多余，root 类型错误，数值域错误 | 本轮在 namespace、ELF 或 native command 前拒绝 | 所有之后的运行失败都能提前预测 |
| 源码、ELF、panel commitment 或原模型输入变化 | 既有冻结身份检查拒绝；已消费意图保留 | 更换编码器后仍能沿用旧特征语义 |
| 同一本地 member 重复提交、改写已完成测量、漏交不利成员 | 拒绝重用／冲突／不完整 cluster；不新增风险份额 | 新建 owner ID 就证明是独立任务 |
| 完整成本包络缺失，或观测 CPU 下界超过声明上界 | unresolved；不补零成本，不推进统计资本 | 进程 CPU 下界就是完整训练／通信成本 |
| retention 中没有共同成功，或丢失父模型既有成功 | 当前候选损失按最大损失处罚 | 有限面板上的零回归证明所有旧能力保持 |
| 进程拒绝、超时、崩溃、结果不明 | 保留失败成本与 consumed intent；不重新包装成成功 | Unknown 等于没有执行或允许重新派发 |
| 未达到统计越界 | 保持 open／exhausted 的实际状态 | “没越界”已经证明候选没有价值 |
| 统计已越界，但来源、成本、全局风险 owner 未认证 | 只能输出条件观察；采用和结算标志仍 false | 已取得全局 PoUW、付款或公开共识资格 |

这些拒绝与保留语义来自 [panel controller](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/97fac0fd3fc37bc971be6341bfebd8cd4b070847/scripts/dev_retained_panel_ledger.py)、[ledger](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/97fac0fd3fc37bc971be6341bfebd8cd4b070847/scripts/dev_clustered_usefulness.py) 及本轮修复。前两项引用本轮本地提交，其余依据固定远端基线。

## 6. 与用户目标相关的 PoUW 设计结论

### 6.1 把可验证计算、独立效用和奖励条件分别接合

计算关系可以证明某个模型在一组输入上产生了声明输出。效用评价还需要任务分布、未见数据、合适对照、旧能力保留和完整成本。贡献归因再需要唯一父模型转换、共同来源与重复功能控制。付款最后必须满足原资金 owner 的合约和实际交付。已有合同已经将评价基础服务费、正改进奖金及共识 credit 分开，正确的 `NoUpdate` 评价可以完成评价服务，却不能因此领取模型改进奖金或共识工作量。[现有合同](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/97fac0fd3fc37bc971be6341bfebd8cd4b070847/docs/development/specs/pon/SERVICE_WORK_SETTLEMENT_V1.md)。

一个直接逻辑限制是：只观察相同结果字节的验证器，无法区别该结果来自新计算、缓存还是另一种更快算法。因此模型结果正确不能单独证明实际投入成本或新的昂贵工作。用户希望权重编辑节省训练时间，与按独立模型收益奖励可以相容；不能同时假定“相同有用结果必须耗费同样昂贵计算”。公开共识若依赖工作成本，则必须另行证明带新鲜挑战的完整合法策略成本界，而当前登记仍未闭合。

### 6.2 新 owner／Cell 数量不是独立性或能力增量

当前 member identity 含保留 owner commitment，可阻止同一本地面板换 trial 反复消费；它无法证明不同 owner 不是相同数据、共同控制或已观察任务的重新注册。全局风险份额必须由独立持久 owner 分配，并将跨节点、重启与恢复历史接合，不能让 operator 自报一个新 digest 就重置风险。[V2 namespace 的实际范围](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/97fac0fd3fc37bc971be6341bfebd8cd4b070847/docs/development/HEPTA_RETAINED_PANEL_CLUSTER_JOIN_V2.md)。

同理，Cell 数量增长应接受功能重复、单模型等效正则、强单教师／普通模型、跨任务留出及净成本控制。可奖励的对象宜绑定一次明确的采用转换及其增量价值；不应直接按克隆进程数、哈希数量或重复轨迹数量增加贡献权重。这是从当前身份与效用范围推出的设计要求，尚不是代码已提供的全局等价判断。

### 6.3 近期应接真实 owner，而非增加肯定字段

接入链应把获准任务／轨迹的 admission、独立评价数据 custody、成本观察和一次性风险份额交给相应 owner；执行阶段保留全体试验和失败结果，评价通过后由模型 owner 原子采用，再让原资金 owner 检查奖励条件。链上适合保留版本、承诺、挑战及最终裁决；私有轨迹与持续梯度／参数求解不必逐 token 上链。这是本审计对现有组件接合方式的推导，并非一个已经完成的公开网络部署。

## 7. 公开共识尚未闭合的 13 项原始义务

以下 IDs 逐项来自当前 `joint-consensus-qualification-v1.json`，状态均为 `open`，总体为 `HOLD_NO_GO`。它们是已登记的具体证明缺口，不能用本轮输入解析修复、单机统计测试或 native 面板成功代替。[完整登记](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/97fac0fd3fc37bc971be6341bfebd8cd4b070847/config/pon/joint-consensus-qualification-v1.json)。

| 义务 ID | 所需闭合证据 |
| --- | --- |
| `adversarial-credit-tail` | 声明资源模型下，包含适应性选择及全部分支的攻击者 credit 上尾界 |
| `all-legal-resource-cost` | 覆盖全部合法算法／策略、预处理、复用、失败、取消与未发布工作 |
| `chain-growth` | 将有资格的诚实进展连接到实际 eligible native chain growth，计入停机与延迟亏损 |
| `chain-quality` | 稳定区段诚实 credit 占比；块数比例和业务纳入需各自推导 |
| `common-prefix` | native 跨节点前缀失败、初始库存与适应性确认起点到尾事件的对应 |
| `complete-delivery` | 数据可用性、传输、排队、完整验证、状态就绪与 eligible delivery 的界 |
| `dynamic-participation` | 经认证的 bootstrap/currentness 与参与资格，保留加入债务和退出义务 |
| `honest-progress-tail` | 与攻击者模型相同环境下，有效合格诚实进展的下尾界 |
| `joint-initial-state` | 相关经典／量子辅助与残余状态的界，不能通过 epoch／restart 清零 |
| `lifetime-composition` | 适应性起点、选择、reorg/restart、环境及密码失败的全生命周期合成 |
| `mixed-resource-calibration` | 公开 credit 使用的实际资源包络，不能用未经证明的统一平方根替换 |
| `native-to-model` | 两类 native owner、完整有效性、target、时钟、选择和恢复到共同模型的对应 |
| `time-target-credit` | 父链导出 target、native 时间资格及累积 credit 的联合过程证明 |

权威状态同时保留 `runtime_implemented=false`、`work_profile_qualified=false`、`active_consensus_implementation=null`、`public_testnet_ready=false`、`release_ready=false`。这些表示完整资格尚缺，并不否定仓库已有原生执行组件。[状态文件](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/97fac0fd3fc37bc971be6341bfebd8cd4b070847/config/consensus-mainline.json)。

## 8. WSP 数学门的独立交叉审阅

另行审阅本轮 `weight_work` 的冻结线性读出定理：对 \(A=[G;K]\)、\(B=[0;R]\)，存在更新的充要条件 \(\ker A^\top\subseteq\ker B^\top\) 正确；独立约束行的 Gram 解给出固定坐标下唯一最小 Frobenius 范数更新。\(d-\operatorname{rank}A\) 是参数自由维数，不是独立语义或函数的数量。复制坐标可增大参数空间或缩小参数范数，而不增加可表示函数。有限 guard 约束也不推出全域保留或统计风险保证。

独立检查发现 Python verifier v2 对畸形输入仍存在 zip 截断：不等宽 edit key、空 guard 行、零输出宽度三个输入被 verifier 接受，solver 正确拒绝。这没有推翻线性定理，也没有使已有 153 个合法案例失效。负责该模块的 agent 已修复 v3；本分项重新验证三个反例均被拒绝、13 项 Python 测试及原 153 个冻结案例全部通过，输入 freeze 保持 `41df75ec9e658c350834cf85c5196b34e9f67f8d7be49477faf346cdc853467b`。本审阅没有执行新增 native 运行。

原反例记录在同目录 `WEIGHT_REVIEW_COUNTEREXAMPLES.json`；修复后独立结果为 `WEIGHT_REVIEW_V3.json` 与 `WEIGHT_ORACLE_REVIEW.json`。v3 oracle SHA256 为 `8cf30f796dab1ba46551b019ad3156f85b44ac69933774336243ed2a9d28c940`。

传输恢复后，weight 分项已对原生同一 binary 实际执行当前 v3 的 13 项测试及 153 个冻结控制，job `1a25dcd8fb4-10ced-133` 成功 exit 0；完整 `REPEAT_RESULT.json` 和控制原件均已读回。这个版本闭合与初次 v1 oracle 的 Rust 8／153 记录分开保存，仍然只是有限精确代数资格，没有模型训练、BP 速度比较或全域保留结论。证据见 `weight_work/native_v3_snapshot/`。

## 9. Git bundle 与实际交付边界

`chain-rational-admission-v2.bundle` 保留两个原始提交 ID，需要父提交 `97fac0fd3fc37bc971be6341bfebd8cd4b070847`。bundle 为 15,874 字节，SHA256：

`3d72e83d8f519ae8bc1a6a31e1265bc3ed2e6eebc39de46743ad0a4dd09f3632`

`git bundle verify` 已通过，导出分支为 `refs/heads/fix/chain-pouw-audit-20261209-4379`，指向 `e88f40b549bc7ed5c27157279fb11ee54b516926`。通过原始 bundle 导入 Git 对象和引用能够保留提交 ID；重新应用 patch／mbox 后再提交通常会改变 committer 元数据和 ID。发布应继续遵守仓库 AGENTS 的 ProfHepta／HeptaRuntime 渠道和原始 preflight，不需要改写保护、强推或触碰 HIA。

### 本轮实际发布结果

首次 desktop shallow clone 在 360 秒后明确超时，保留 job `1a25dcef048-10ced-14c` 的失败原件，没有把这次尝试记为成功导入。随后按仓库允许的同一 ProfHepta／HeptaRuntime 本地 GitHub API 渠道，上传 21 个唯一 blob、两棵精确 tree 与两个原始 commit；原作者／committer 时间偏移也逐项保留。服务器返回的 commit ID 正是 `e83ab92b85136f7db6cdfca6f89815fe841dc34b` 和 `e88f40b549bc7ed5c27157279fb11ee54b516926`。对象阶段 job `1a25ddba0e3-10ced-20e` 成功，之后新 ref／draft PR job `1a25ddf52f4-10ced-27d` 成功，PR作者、draft/open、base/head 均已回读核对。

发布前又在未变动的已提交源码运行 `--dev` 和针对准确新 ref 的 `--push` preflight，均为 26 packages PASS。没有将失败 clone 伪称完整远端 checkout，也没有声称远端重跑了 94 项或 Cargo。完整发布原件 5,490 字节，SHA256 `d3d1aa9f83cb9394ccd99872dfde220c17dd7dbd664ab3a8b090dbf8813587a0`；对象阶段原件 9,342 字节，SHA256 `69ca0d544b36464dc959a4acd3bebdfd1823ea91e0b75b67fffcc0f80282ef20`。精确字节读取记录见 `PUBLICATION_READBACK_MANIFEST.json`。

该 draft PR 仍需进入既有集成流程；当前主线和原候选分支并未因创建 PR 而自动取得输入修复。原 source-pinned enrollment 继续使用原控制器字节，本文没有放宽其身份契约。

本轮已关闭并验证外部输入准入的具体缺口，同时完成了一次 WSP verifier 的独立反例审查和修复复核。独立轨迹真实性、完整成本、全局风险／去重、真实学习净收益和 13 项共识义务仍需各自证据；报告不将它们标为已闭合。

# 数学定义、proposal 与实际接受范围

## 1. 同一个实际生成图

每行先按原源码生成公共 parent400、四模态当前 raw/output、readout 与五动作预测器。Stop 使用实际公共输出；每个 paid mode 的两个原 law 分支各执行16真实 physical ticks，然后只执行该 mode 的 active candidate，把当前 raw/output 正确 carry。固定 gain、duration、mask、event law、原23块参数与价格源不变。没有以缓存回报代替新输出。

两行各有 Stop+4×2=9节点，共18完整四模态 bundle。原 `natural400_media.compose` 消费完整输出数组，返回真实序列化 bytes、解码与可见性检验。原 `exact_reward` 在新输出封存后消费同一已曝光目标，给四个精确 Fraction `q_m` 与

`q_joint = (sum(q_m)/4 + min(q_m))/2`。

字节 Levenshtein、原 Python rounding、mask、分母、缺失值和 min 语义完全由继承原函数执行；本包不写替代近似硬评分。

## 2. 原 J 与新四个 gross H

J 仍由原 `gc_objective.evaluate` 执行：原 terminal fee 在 native C0 子侧一次扣除，current fee 在原 C0 位置，dynamic-root 与 critic/preparation 费用沿原层次处理，Stop按原 static15费用。action/context均保留原 raw-log F64 CE，不额外宣称其有限字为归一化实数 CE。

H_m 使用同一生成图、同一已冻结实际路由返回和 event log words，对真实 `q_m` 分别执行原 GC 新 normalized CE：每个节点保留 raw及zero两路再相减，event→action→context三层完整返回。H不扣现金。J和H的角色不同，不能用 H 的归一化结果替换 J。

每个候选内部，actual hard与SSE proposal使用同一已生成图和同一固定 policy 返回；reverse才把其完整 policy/value耦合链传播到共享参数。不同候选重新计算实际 graph/policy，不能把旧policy或旧hard表作为after。

## 3. 平滑方向不等于硬梯度

新72seal、完整typed回读后，按原三份导出全SHA/原ABI恢复原 `SmoothTerminal`：固定 labels、目标码、mask、原SSE/softmin定义不变。其 output-only `evaluate` 可消费真实GC输出，不需要伪旧Frame。

原 joint surrogate 为 `mean(q)/2 + softmin(q)/2`，对每个模态质量的系数为 `1/8 + posterior_m/2 ≥ 1/8`。每个模态质量仅依赖该模态输出，所以联合 output gradient 除以其正系数可恢复该模态 surrogate output gradient；这是原实数表达式在F64中的proposal计算，不是硬codec梯度或严格机器导数证明。raw/state直接terminal seed为零；其祖先链由真实GC reverse累积。

唯一一次原五列reverse包含J及四H surrogate列；本次只用J的11块参数梯度。设其最大绝对分量为M，方向 `d=g/max(1,M)`，固定step1/16。原 `modal_proposals.propose` 同时生成全部11块，记录 raw proposal 后才作原box投影（drive±16，其余±4），逐块保存clipped/changed词。原预测器权重的梯度包含路由链；原native偏好映射、基础模型和innovation owner不更新。

不声称box投影后一定沿上升方向。若梯度为零、舍入不变、投影饱和或真实硬质量下降，仍保留同一已声明after生成并可能HOLD，不补方向、不改阈值、不多步搜索。

## 4. 唯一实际门

令 before/after 完整返回为 `(J,H_T,H_I,H_A,H_V)`。仅当

`J_after > J_before` 且 `H_m_after >= H_m_before` 对四m全成立，记录 `ACCEPT_LOCAL`。

这是对实际有限binary64返回词的精确比较，不使用新增容差；双方完整字另存hex。它不证明对应精确实数区间严格分离，更不保护未经评价的样本或每行单独质量。没有真实有效改进时保存HOLD以及原owner/control；接受只保存新局部选择，不改全局checkpoint。

旧V19 hard-floor、数字endpoint exact-word profile和本片门是不同定义。未来若追加严格数字终点实数门，必须用新明确consumer、实际capsule+normal+typed admission和预声明比较规则，不能追认本片已有区间证书。

# FWSP O2 → E6：可执行原语、可表达性拒绝与下一实验预算

## 当前交付和建议

本目录提供一份独立实现的 **FWSP v4 rank-one hard Protected FisherGate（PFG）算术内核**，以及尚未执行的 14 项固定功能资格。当前仅 AST 解析通过：**0 资格运行、0 checkpoint、0 Actor、0 新 world、0 拟合、0 原生调用**。

对 E6 的具体建议是把 PFG 编译为三个 continuation 输出的状态条件共同抑制。原共享层和 Belief 行保持不动，只允许写回原 147 个 continuation 词。它检验的是“统一三偏置过于粗糙，能否仅在不值得继续的表示区域提前终止”。它不能恢复原表示已经丢失的费用信息，也不能突破固定表示的 alias 上界。

因此，**不建议直接再开一轮昂贵的固定头部盲搜**。先完成小矩阵资格；若要纳入下一真实实验，应在读取其新 TRAIN 前，把保护空间可行性检查列为前置门。保护空间已经满维、投影信号消失或正负目标属于同一个实际表示类时，记录拒绝并结束该分支。若下一主实验已转向原 4,324 参数的表示编辑，本配方最多作为事先登记的低成本同数据次要臂，不能冒充对表示缺陷的解决。

## 原方法和本任务改造的边界

唯一原方法来源是 [FWSP, arXiv:2611.34612v4, §3.2 / Table 3](https://arxiv.org/html/2611.34612v4)。本次核验的是该固定版本，不声称存在已核对的作者仓库 commit。原配方包括受保护的 Fisher 方向、Euclidean 归一化和 rank-one 线性读出编译；代码是独立实现，不是作者代码逐字重放，更不是其 benchmark 收益复现。

| FWSP 原语 | E6 选择 |
|---|---|
| O1：静态 clipping / row rescaling | 未确认 bit fault 或权重离群损坏，不作为当前语义故障的默认修复 |
| O2：保护子空间中的方向和 rank-one 编辑 | 可用原 147 词实现条件 continuation 控制，先检查可表达性 |
| O3：分布矩的线性对齐 | 尚无外生的 paired clean/shift 依据；不把真实状态差异当成可消除的偏移 |
| O4：带保留项的闭式回归 | 线性代数核心已在既有 E6 研究覆盖，下一创新必须是目标/保护合同而非再做一次相同 ridge |

原论文还区分 hard-projected PFG 与把保留 covariance 仅放入度量的 soft variant。后者不能声称 exact protected-span invariance。本目录实现 canonical hard variant；没有悄悄在满秩或退化时改用 soft fallback。

以下数据划分、Bellman 标签、三路共同抑制、范数菜单、NDU 门和预算是 **Hepta 的新实验设计**，不是论文对 E6 的结论。

## 原语的精确目标

给定正定 \(A\)、对比均值 \(\mu\) 及列正交的保护基 \(Q\)，考虑

\[
\min_{Q^\top d=0}\;\tfrac12d^\top A d-\mu^\top d.
\]

KKT 消元给出

\[
d_0=A^{-1}\mu-
A^{-1}Q(Q^\top A^{-1}Q)^{-1}Q^\top A^{-1}\mu.
\]

若 \(d_0\ne0\)，单位方向 \(\hat d=d_0/\|d_0\|_2\) 是 rank-one Fisher 目标的相应方向。内核用 solve 而不是显式求逆，返回原始解、数值 KKT residual、保护 leakage 和归一化方向。内核不挑保护维数，不读取模型，不执行参数写入。

以下退化须显式保留：

- \(Q\) 有 49 个独立列时，当前 49 维方向域只剩零向量。
- \(Q^\top d=0\) 下投影均值无信号时，不可把一个随机方向当成发现。
- 数值正交容差或小范数阈值只支持数值拒绝，不能替代精确 rank 或全模型不可能性证书。
- 截断 SVD 保护的只是保留的 span。被丢弃的尾部不受“hard protection”承诺；实际原 Actor 的保留条件另验。
- 若目标样本和保留样本的 49 词完全相同，对该目标要求正响应、同时对保留样本要求零响应互相矛盾。先记录冲突质量，不用增加求解步数掩盖它。

在通常的输入构造中，\(A\) 可取两个诊断组 centered covariance 的平均加固定正 ridge；这一步只使用前向特征和解析标签，属于 data-dependent moment fitting，不能称零数据、零标签编辑。

## E6 的 147 词编译

令原隐藏特征 \(\phi(s)=[h(s);1]\in\mathbb R^{49}\)，令三个原 continuation 行为 \(\Theta\)。拟议请求为

\[
\Delta\Theta=-\gamma\,{\bf1}_3\hat d^\top,\qquad
q'_a(s)=q_a(s)-\gamma\,g(s),\quad
g(s)=\hat d^\top\phi(s),\quad a\in\{1,2,3\}.
\]

原 action 索引仍是 0 STOP、1 WAIT、2 READ、3 REPAIR、4/5 SUBMIT。这里三个 continuation 输出不是 Call/Put 两个金融交易通道，SUBMIT_0/1 也不能直接改称市场买卖。

在实数公式中三个 continuation 的内部顺序保持。如果在全部相关状态上 \(g(s)\ge0\)，原来终止的状态不会重新继续，候选继续时仍执行基线的同一个 continuation；只可能更早执行固定 terminal winner。对相同随机转移耦合，可归纳得到候选路径是基线路径的前缀，调用数不增加。

**这不是浮点自动保证。** 实际写回为 \(w'=\mathrm{fl}(w+\delta)\)，三行不同旧词可能导致不同有效改变量；之后原 Actor 的矩阵乘加、tanh 和 argmax 也有各自舍入。故实际门必须逐状态核对：

1. mask 与固定 terminal decoder 输出按原合同保留。
2. 若基线终止，候选必须是相同 terminal。
3. 若候选继续，动作必须等于基线的 continuation。
4. 若基线继续而候选终止，候选必须是原合法 terminal winner。
5. 请求范数与有效 saved-minus-old 范数分别报告；安装预算只认后者的精确 Fraction 检查。

不能用 `old_out + delta @ phi` 替代改后完整 Actor；缓存特征乘法也不计作完整 forward。本内核的 `requested_radius_check` 特意把 `certifies_effective_saved_delta` 固定为 false。

## 如何给“值得提前终止”一个可检验定义

新 TRAIN 的 baseline 条件 PMF 合并成固定 world 混合，先选一次 baseline 全局最优 \(\eta_0\)，在整个诊断集合上固定该值。用完整费用增广 DAG 计算 baseline 的 \(V_{\eta_0}^{\pi}\) 与 \(Q_{\eta_0}^{\pi}\)。这些是评价量，不通过测试集重选。

对 baseline 当前继续的状态，令 \(t_s\) 为原 mask 和首索引 argmax 确定的 terminal winner。定义

\[
A_{\rm stop}(s)=Q_{\eta_0}^{\pi}(s,t_s)-V_{\eta_0}^{\pi}(s).
\]

目标组由正的安全提前终止优势构成；保留和 near-miss 组覆盖负优势的继续状态以及不能重新开启的 terminal 状态。实际 hidden 词、mask、terminal 相同的类应共同处理。如果类内优势符号冲突，不能给同一个 feature 一正一零的相互矛盾标签后宣称“找到了权重缺陷”。可排除该类，但必须报告排除的状态/占用质量以及丢失的潜在收益，不能只公布剩下的容易样本。

实际候选选择动作若在整个有限图上满足

\[
Q_{\eta_0}^{\pi}(s,\pi'(s))\ge V_{\eta_0}^{\pi}(s),
\]

性能差望远镜恒等式给出固定 \(\eta_0\) 的支持效用不下降。因为 \(\eta_0\) 是 baseline 的 pooled 最优阈值，

\[
J(\pi')\ge F_{\eta_0}(\pi')\ge F_{\eta_0}(\pi)=J(\pi).
\]

这只覆盖所证的同一完整 DAG/law 混合。新 world、另一转移 law 或市场部署不能沿用该保证，仍需自己的证据。它也不推出均值和 CVaR 两项各自改善；若产品合同要求各自不恶化，应另设预定门，不能用总体 J 偷换。

## 一个具体、尚未启动的候选合同

建议把以下配置作为父代理可复核的初稿，数据生成前另行冻结：

| 项目 | 初稿 |
|---|---|
| 参数域 | 原 `w2[:3]`、`b2[:3]`；147 词；其他词和 decoder 保持 |
| 输入 | 原 49 维隐藏加偏置；不添加 canonical fee 或外部 risk feature |
| Whitening | TRAIN 两组 centered covariance 均值，加 \(2^{-16}I\) |
| 保护空间 | TRAIN 保留样本的预定 SVD span；固定相对 cutoff \(10^{-6}\)，完整 leakage 另报 |
| 增益菜单 | \(\gamma\in\{R/8,R/4,R/2\}\)，\(R=708199901541993/1125899906842624\) |
| 请求球 | \(\|\Delta\Theta\|_F=\sqrt3\gamma\le\sqrt3R/2<R\)，保存后另验 |
| 基线/消融 | E6；hard PFG；移除保护项的 Fisher；同范数统一三偏置；同一方向目标的 projected Adam4096 |
| 同支持比较 | PFG closed-form 与 49 维 constrained direction objective 的 Adam；不称全网络 BP |
| 选择 | 只用新 selection；原 Actor semantic gate 后按预定 J 规则；固定 tie rule |
| 测试 | 参数/seal 完成后才生成新 test；只评固定家族；失败恢复精确 before bytes |
| 统计 | world 为配对单元、全局 pooled CVaR；区间覆盖的候选/law/grid 总数事先声明 |

四种非零方向各有三个 gain，连 E6 最多 13 个不同模型。selected 标签可能别名，不新增模型；重复模型按完整参数身份去重，但动作/PMF 缓存要单独记账。候选方向如果前置拒绝，保留拒绝原因，不用零向量假冒成功的非零编辑。若全部 selected 与基线完整相同，测试 entropy 之前结束该支线，不需要以新 test 再证明字节相同。

uniform bias 是机制消融，不把旧 v4 的测试重新用于这轮选 gain。无保护 Fisher 用于量化 retention 的作用；它不获得 hard-PFG 的局部不变性。49 维 Adam 只检验相同检测目标的求解效率和最终方向；原 4,324 参数 BP 属于不同支持，若放进同一研究要分开报告。

## 实施和预算顺序

**现在准备好的功能资格**只有三个有理 KKT 参考解、三个退化/无信号例、五个无效输入及三个 147 词请求预算例。独立 Fraction Gauss–Jordan 仅用于小矩阵 oracle，不依赖 NumPy solve 的结果。固定上限为软/硬 CPU 8/9 秒、wall 15 秒、256 MiB、1 MiB 单文件、单线程、nice19。源码/输入 hash 已绑定；尚无运行结果。

真正实验建议复用下一已批准研究中新采样、事前登记的 TRAIN 前向，仅增加 49×49 moments 和至多四个方向的计算，避免为一个额外原语重复采图。若无法在读取新数据前完成共同预注册，应独立新采样；不能事后把 v6 的选择集或测试集改名为 TRAIN。

建议数据预算上限为新 32 TRAIN /16 selection /64 test world，均是上限而非达到正结果的承诺。每个 world 的完整构图/Actor/PMF 工作沿既有可审计分阶段执行器计量；单阶段上限仍应显式设 CPU45/46 秒、wall60 秒、1 GiB，并把拟合、选择、失败和验证成本合计。此处没有测得新阶段耗时，不把 49×49 solve 的便宜误报为端到端成本。

计算资源仍优先 HeptaRuntime 的 Colab/Kaggle。该设计不触发新 readiness、账号、broker 或生产调用；实际运行由父代理按已授权环境和新协议安排。不新增定时任务，不部署。

## 下一实现出口

- `pfg_kernel.py`：canonical hard PFG 公式、三路147请求编译、请求范数证书。
- `qualify_pfg.py`：准备好的小矩阵独立 oracle；只能在协议审查/发布后首次执行。
- `QUALIFICATION_PROTOCOL.json`：源 pin、14固定案例与资源上限。
- 真实参数事务继续使用已审的 head147 saved-word/回滚代码；本目录不另造 checkpoint 格式。
- 新数据 adapter 需要提供 baseline feature、完整费用图、安全优势、类标识和 phase provenance；这里没有读取真实数据或实现未获验证的生产接口。

若前置可行性拒绝，最有用的后续动作是把拒绝证据交给原表示编辑研究，明确需要改变共享表示、放宽保护范围或增加结构。继续重复 147 头部拟合不能替代这些改变。

## 首次执行前的有限幅值拒绝修订

根代理静审发现：有限 raw 的欧氏范数也可能溢出为 inf，旧草稿会归一化成零 unit。新源码显式拒绝非有限 norm、orientation、KKT residual 和 protection leakage，增加一个 A=I、mu=(1e200,1e200) 的固定有限输入负控。原草稿及新稿都尚未执行；旧摘要保留于 REVISION_RECEIPT.json。不声称对全部有限 F64 输入都能返回有效解，超出数值域时应拒绝。

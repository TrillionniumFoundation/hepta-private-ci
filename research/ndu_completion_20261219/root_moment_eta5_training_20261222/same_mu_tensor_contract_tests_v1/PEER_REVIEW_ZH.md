# same-μ Tensor 合同独立窄审

结论：在本次完整阅读范围内，没有发现确定的源码执行或数学接线阻断。此结论不等于16项已运行，也不覆盖本次未读的资格Owner/运行库/请求链。当前 actual H、训练数据身份及训练调用者仍未完成。

## 实际范围与身份

仓 TrillionniumFoundation/hepta-private-ci，交付索引 c28a8f67f77bc82e385654b3ea21a7af6ba48175。完整首末读取11件121409 B，全文相同：三个候选核、16例源、原 model/selected_leaf、Tensor说明、指标差分、SOURCE_MANIFEST/CASES和索引。
三个核依次为 same_mu_contract.py b22f86bbe565137f9391070dc82c67cd98ec9662，selected_metrics.py f4ce93dd92e653436860943a5d4b86250ab9f9c8，full_metrics.py 044bd13298ef711603bbe6a1094a470578bf13e0。完整byte/SHA记录见 READ_IDENTITIES.json。
未全文读取 run_tests、ENTRY_DELTA、bootstrap、recovered_runtime、RUNTIME/EPOCH、freeze/map/request/source-bindings/PROTOCOL；不把其inventory或作者摘要写成已独审。没有 H、import、AST、Tensor运行、exp/log、AD、训练或模型执行。

METRICS_DELTA 对完整原 selected_leaf→selected_metrics 的6hunk、67增9删，已纯文本正反精确重构。原 moment 路径、选择计划、概率/reward图和物理cost来源保留；新增统计没有更换原训练损失。

## 1. P1078 主目标和 C512 约束相互分开

Contract 的非synthetic门严格要求 N1078/m512、唯一真实ID范围及C为训练ID子集；映射按ID，不按cohort数组位置猜配。实际ID/NPZ来源仍由未来训练caller认证，C12只证明生产shape的synthetic情形。
Prepared.form 的 root 是 batch均值 Mhat_X/(N*rho_X)，而非C的均值。只有C命中的行进入约束增量。样本在C外仍贡献完整主目标，C12明确检查该分支。
每列 b_i=(1-epsilon)*sum_h(lambda_h)/m+epsilon*lambda_i。primal约束是 batch均值 1_C*b_X·(vhat_X-v0_X)/rho_X，正好对应 sum_h lambda_h*((1-epsilon)mean_C(delta)+epsilon*delta_h)。没有自归一化importance权重，也没把两个不同mu的极值相减。
point_differences 用 index_add 累积重复ID；dual顶点是同一个稀疏估计的(1-epsilon)mean+epsilon*point。未抽中的一次估计项为零不被宣称是真实差值为零。

## 2. 可预测 λ/proposal 与梯度条件

begin复制并detach固定λ和context proposal，先形成权重后bind；form只用该旧快照，next_dual保存的更新不会改写已经形成的loss。基线和返回诊断表也独立复制。失败ticket被锁定，未完成ticket不能被第二begin覆盖，第一错误不会被后继误用覆盖。
叶proposal只在分母detach；mass与quality均保留梯度。固定cost没有独立参数导数，但期望cost和moment仍保留由mass变化产生的cost*d(p)。C10的两叶解析式覆盖概率、reward、negative_quality、pixel、物理cost五条贡献。
条件无偏的适用前提是：λ/context/leaf提议属于抽样前历史；实际draw按这些正的固定提议分布；不做同批噪声选提议或argmax；有限图在所讨论点可微，或另有明确一致的AD选择规则。源码API仅能检查调用顺序/复制，不能证明外部draw已经发生的时点。文稿对此明确限制，未来fit仍需完整begin→draw→forward→form→backward/Adam→next_dual源码接线。
F64舍入、softmax/排序等非光滑边界、Torch与q+之间的误差不因importance恒等式消失。本审没有为这些额外前提补造认证。

## 3. same-μ与minibatch max反例

手核C11：epsilon=1/512，base=(1,1/2)，current=(7/8,5/8)。两个单独support之差=-1/4096，而delta=(-1/8,1/8)的同mu support=+1/4096。源码约束用后者对应的逐点delta，符号没有混淆。
手核C06：theta=1/8，真实两均值(.5+theta,.5-theta)，噪声(z,-z)取z=±.25。平均noisy max的值比真实max多1/4096；当前被选分支的平均导数为0，真实活动分支导数为1/512。不能将当前batch max当作原总体目标的无偏梯度。
N3/C2重排ID的C01/C02确给统一梯度29687/6144；非均匀context提议(.5,.25,.25)按真实rho加权可恢复相同值，简单三个loss平均不同。重复ID的C03得到point=(0,1/8)、两个vertex=(511/8192,513/8192)。

## 4. 四指标与完整/已选图

列顺序严格为(M_eta5,-quality,pixel,physical_cost/18000)。moment逐叶使用exp[-5*(quality-FEE*cost)]；MAC统计使用原物理cost，未被指数倾斜。quality取负号使非增约束对应质量不降，pixel直接沿同一图像的标准化平方差计算。
错误token的quality为0而pixel仍可为1，C15同时核0与-1/32两种图像梯度。源码没有用quality反推pixel。
selected原五路线各自取样本均值再求和，不额外除5；保留完整mass/q通路。新增pixel只重复必要算术，不额外调用生成器。full_metrics每批只建立一次原tree/actions；STOP/T、I/IT、TI的图像展开分别对齐原10/100/100/10/100叶与cost。
C13的旧/新moment及18参数梯度比较与C14全320非均匀proposal期望比较，源码 oracle 接线有效；它们尚未真实运行。C14采用sum(q*importance)形成独立全叶期望，未把非均匀方案的确定性枚举平均冒充同一个随机估计。

## 5. 有限用例和费用的静态核对

16方法/21指定拒绝名单与CASE表一致；按源调用计数为60 Work、12 reverse、0optimizer。预定线性5479808 MAC、model moment exp1930，以及合成Torch/math各2 exp；这只是本次静态预期，不是实际计量结果。
selected新增登记263*D+969*B、80事件：pixel每叶256槽，mass/q及三指标乘法/均值每叶7槽；五路线target权重955B加汇总/符号/单位14B。full登记34808B+320、44事件，独立pixel含展开统计31932B；与C13至C16的纸面计数相同。
线性/exp/标量attempted和returned在失败路径分开；入口前的预算拒绝不计模型forward；直接primitive失败由其partial ledger和REJECTIONS共同保存。不把这些计数冒充全部ATen操作、backward MAC或实际速度。
Euclidean非负l1投影有明确F64向内修正记录，保存sum<=1不等于实数精确投影。C07也明确有限lambda cap不能证明硬可行；合法负Lagrangian不能被当作moment取log。

## 保留的下一步

真正训练接线仍需认证1078/512 ID和同初始基线、严格draw chronology、完整初末评分及原物理评估。该Tensor包没有改历史九门、已曝光外部样本身份或原负结果，也没有声称新训练/收敛/真实硬约束通过。本窄审足以支持Root继续它所独立审核的有限16资格，不能替Root未读/未跑部分给出通过。

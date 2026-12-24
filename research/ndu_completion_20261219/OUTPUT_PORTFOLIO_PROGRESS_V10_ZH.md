# Hepta NDU 联合输出控制：V10 研究、实现与实际验证

**本轮已完成真实 E96 参考计算、三个真实稀疏正方向的构造与独立检查、固定三候选的 USPS 评测及根级后处理。USPS 三候选全部拒绝；参考层正结果和跨域负结果均保留。** 本页为历史快照，当前入口为[V11](OUTPUT_PORTFOLIO_PROGRESS_V11_ZH.md)；历史快照与失败保存在[全仓审计](OUTPUT_PORTFOLIO_AUDIT_ZH.md)及[V9](OUTPUT_PORTFOLIO_PROGRESS_V9_ZH.md)。最新观察 main 为 fd736034772fe27e3b7717aca8883909eea30843；V9 基点后的四提交属于隐私脱敏，最新提交430文件已分页全量核对，没有本 NDU 研究路径或运行源码变更。科学输入仍绑定各自冻结源，Final Native V3 保持原身份。PR #8660 仍 open、未合并。

## 1. 对原始研究问题的判断

encoder 给出联合生成过程的初始信息，NDU 评价整条生成与完成轨迹，动态控制分配后续计算、精修和停止：这条路线在思想与数学定义上成立。它同时包含生成模型训练和推理时的决策，不只是一层输出排序。

可迁移的 Merton 结构是状态、动态资源约束、控制、终端边界和动态规划。文字、声音、图片、视频之间的互补与冲突应进入联合转移核和共同终端评价；它们没有天然可加的金融份额。模态计算时间与随机风险暴露也需要各自的动力学。固定 HeptaNeuron 解析算子或局部 HIA 操作通过，不能单独证明完整生成系统全局最优。

训练与推理分别写成
\[
H_0^\theta=E_\theta(x;M_{in},M_{req},q,B_0),\qquad
Y_t=G(H_T)+\int_t^T g(H_s,Y_s,Z_s,a_s)ds-\int_t^T Z_s\,dW_s,
\]
\[
\max_{\theta,\phi}\mathcal A_{\mathcal D}
\bigl(x\mapsto Y_0^{\theta,\pi_\phi}(H_0^\theta(x))\bigr).
\]
这里 \(\mathcal A_{\mathcal D}\) 是输入揭示前的根评价算子。风险中性外层才取 \(\mathbb E_xY_0(x)\)；本轮固定 entropic 根取 \(-\frac15\log\mathbb E_x e^{-5Y_0(x)}\)，与联合 moment 定义一致。训练损失、参考导数、Armijo和终端报告须使用同一根目标。[根聚合合同](ROOT_AGGREGATION_CONTRACT_ZH.md)

初态还须保留公开历史、完成义务、剩余资源、偏好及模型版本。推理固定参数后求合法反馈控制；训练改变 encoder、生成转移与控制网络。一般递归 NDU、原仿射 NDU 和固定风险参数的 entropic 子族分别管理。[连续条件模型与独立审阅](continuous_output_portfolio_20261222/v1/)

有限联合核、充分状态、可拼接政策和完整菜单下，可以讨论 Bellman 全局最优。共享参数网络的可实现性、连续模型适定性、真实后端误差和训练的非凸性仍有各自的条件，不能由一次有限控制验证一并消去。

## 2. 严格成本约束已经找到真实可行参数更新

后继严格方向实验保持三个 seed、每个八个步长槽、k-major 次序、第一次五门同时通过就停止。实际运行 16 次，13 次仅 pixel 门失败，接受 7103/k4、8207/k5、9301/k4；另八槽按原规则没有运行。

| seed | 根净 CE 增量，展示近似 | 平均物理路径 MAC 增量，展示近似 | 条件 CE 确定下降的输入 |
|---|---:|---:|---:|
| 7103 | +2.165325728e-10 | −4.497204868e-7 | 396/512 |
| 8207 | +8.892026108e-11 | −1.820369769e-7 | 440/512 |
| 9301 | +1.891377112e-10 | −3.919600395e-7 | 402/512 |

五门为根净 CE 严格增加、平均 quality 非减、平均 pixel error 非增、四分之一参考 Armijo、精确期望路径 MAC 非增。全部判定沿用精确有理数与向外区间。三者平均 correctness 略降；原门没有 correctness 条件，也没有逐输入质量保证。上述结果是固定 512 条训练输入上的总体改善。[完整保存结果核验与三个原 SUMMARY](strict_endpoint_retained_closure_20261222/revision_02/retained_results_v2/)

原科学 child 退出 0，但外层 H `1a2a69c1e46-d253-18aff` 因收尾文件计数错误实际退出 1：显式 expected set 和实际库存均为 678，旧硬编码计数却仍为 676。原后续 size/deadline 门没有执行。此失败及 1,919,665,000 B 原树保留。

独立只读核验 `1a2a6c99788-d253-190fa` 已退出 0、终态与双 EOF 完整，读取 4,929,597,937 B、完成 3317 次完整文件读取，核 678 原文件两遍及所有来源身份。它闭合保存结果的独立核验，没有把原 H1 改写成 H0，也未重跑原科学实验。

原 16 次试验实际新增调用 16,544 次、Dense 6,292,768 次、forward MAC 10,592,931,840；本段新增 reverse 为 0，上游 4,608 次 reverse API 保持计费。求解与验证消耗的计算，和策略分布下的一条推理路径的期望 MAC 是两项不同的量。

## 3. 小收益已有可核的分解

### 3.1 原 64 维参考空间的约束压缩

精确对偶分解已实际执行并发表，H `1a2a6e11108-d253-19447` 退出 0、双 EOF 完整。20,787 个受检 Fraction 结果、最大 7,124 位，六个原输入首末一致；没有新模型、梯度或 LP。[实际对偶分解](root_reference_dual_budget_20261222/v1/actual_result_v1/)

设弱约束旧问题
\[
V=\max_{\|d\|_\infty\le r,\,Ad\ge0}a_0^\top d
=\min_{\lambda\ge0}r\|a_0+A^\top\lambda\|_1.
\]
三个 seed 的 V 仅为无约束盒上界的约 2.75%、1.69%、2.99%。当前接受步的参考预测约占同半径弱约束最优值的 49.84%、49.97%、49.65%。差额可精确分为未用盒空间与约束裕量占用；后一项主要来自 MAC 参考约束。这是旧 64 维线性参考的分析，不是实际非线性网络的全局上界。

### 3.2 上下文风险项

固定上下文概率 p、风险参数 5，记每个上下文的条件 CE 为 C_i：
\[
J=-\frac15\log\sum_i p_i e^{-5C_i},\quad
w_i=\frac{p_i e^{-5C_i}}{\sum_jp_je^{-5C_j}},\quad
\Pi=\sum_i p_iC_i-J=\frac15D_{KL}(p\|w).
\]
因此实际增量满足 \(\Delta J=\Delta\operatorname{mean}(C)-\Delta\Pi\)。

保存区间的精确后处理 H `1a2a6f2b3af-d253-196b7` 已退出 0、双 EOF 完整。三 seed 的风险项增量分别消耗平均条件 CE 增量的约 91.28%、93.82%、89.00%。它解释了平均条件 CE 改善到根 CE 改善之间的差额，尚未识别具体哪些输入主导风险权重。[实际风险分解](context_risk_decomposition_20261222/v1/) · [比例区间的正分子条件修正](context_risk_decomposition_20261222/v1/CONTEXT_RISK_CORRECTION_ZH.md)

LP 约束占用与风险项属于不同分解，不能把上述百分比相乘当作独立因果贡献。风险倾斜权重 w 也不是结算物理 MAC 的 q+ 概率律。

## 4. 下一方法：扩展有价值的控制维度

E96 在原 image_refiner 末层 64 个 bias 之外增加首层 32 个 bias。它保持 encoder 与原上游表，改变 I/TI 图像、I 后 actor 和 IT 文本。E80 增加 encoder 的 16 维 bias，会改变上游与路由，因此必须使用完整叶期望成本；不能沿用 E96 的窄成本恒等式。[参数图与扩块推导](expanded_control_block_20261222/v1/)

对新增盒 \(\|u\|_\infty\le\rho\)，新行 b_0、B：
\[
V_{ext}(\rho)=\min_{\mu\ge0}
\{r\|a_0+A^\top\mu\|_1+\rho\|b_0+B^\top\mu\|_1\}.
\]
令 \(\Lambda_*\) 为全部旧最优对偶，则
\[
V_{ext}(\rho)=V
\iff\exists\mu\in\Lambda_*:\ b_0+B^\top\mu=0.
\]
一个保存对偶的残差非零不能证明扩块有收益。

进一步定义
\[
\Gamma=\min_{\mu\in\Lambda_*}\|b_0+B^\top\mu\|_1.
\]
整个旧最优对偶面可由一个已核旧 primal 点的 slack、互补与箱边界符号线性刻画；当前只涉及三个对偶变量。Gamma 与联合切锥问题对偶。正的有理可行方向可构造严格正参考收益及正半径 rho_0；最优见证给出小半径区间内 \(V_{ext}=V+\rho\Gamma\)。更便宜的充分条件是找到 \(Bz=0,b_0^\top z>0\)。[完整充要条件、反例和有限半径构造](expanded_control_block_20261222/strict_gain_v1/)

这些条件指导接下来的算法选择。它们不保证 binary64 实际存储步、曲率、q+ 量化和原五门通过。特别是零空间方向不增加三个参考约束的一阶裕量，仍可能遇到此前实际 pixel/MAC 的边界二阶效应。

本轮进一步完成稀疏充分条件的构造与独立复审。若 \(\operatorname{rank}([B;b_0])=\operatorname{rank}(B)+1\)，取原序列基I，对非基列j解 \(B_Ic_j=B_j\)，设
\[
\tau_j=b_{0j}-b_{0I}c_j,\quad
z=\frac{\operatorname{sign}(\tau_j)}{\max(1,\|c_j\|_\infty)}
\left(e_j-\sum_{i\in I}c_{ji}e_i\right).
\]
则存在j使 \(Bz=0,\|z\|_\infty=1,\gamma=b_0z>0\)，支持数至多rank(B)+1，三约束时最多四个新增坐标。所有rho>0均有 \(V_{ext}(\rho)\ge V+\rho\gamma,\Gamma\ge\gamma\)。与旧严格裕量方向组合时，零空间分量保留旧一阶裕量。实际存储、曲率、q+与五门仍各自检查。[稀疏证明与独立审阅](expanded_control_block_20261222/sparse_nullspace_v1/)

纯有理构造器和独立保存检查器现已实现：固定3×32输入，原序列/行基，计算全部32列的归一化gamma，最大值同值取最小列号。检查器不导入构造器、不消元，用逆矩阵、完整分解及后选基零系数核验秩和选择，再验证完整方向等式。

固定15项验证H 1a2a765f03e-d253-1a6c8 已实际退出0、三终态与297/0 B双EOF完整。七个手算例子包括五个正方向和两个inconclusive；另有四个输入拒绝、一个返回8191 bit的预算反例、三个保存结果篡改。12次构造API和10次检查API实际合计22447次Fraction返回、51953次登记操作。成功手算最大返回4 bit；超限反例准确返回incomplete。源码和声明运行时首末一致；该15项属于原4096位返回profile。本轮另在三个真实E96矩阵上完成构造和独立检查，使用明示的新返回位长profile，见下文。[求解源码与完整实际结果](expanded_control_block_20261222/sparse_solver_v1/)

E96四核心及driver v2已全文审阅、独立复审并发表。v2修正gzip余量/探针及读/关闭首错保留。资格owner v1的回执把connector观察误当作Git子进程退出值；v2改用真实observed commit、manifest、正常ref全文/blob与ref更新成功，修订经主审和独审，没有伪造git exit。

固定60项资格H 1a2a75524c8-d253-1a45c 已实际退出0，三终态与2002/0 B双EOF完整：15项正常返回、45项指定异常拒绝，无跳过。20项算术、7项成本、6项聚合、9项逐字复现及18项有界IO全部完成。源码和声明运行时首末相同，17测试文件、60行原gzip记录及EOF独立核验；24原件884907 B全部原字节发表。核心323655次Fraction、88389次dyadic操作，owner显式读取1594次109306390 B，bootstrap另计。本次真实模型、reverse和LP为0。[60项完整实际结果](e96_reference_projection_20261222/qualification_actual_v1/)

真实科学 owner 的限定 Torch 虚拟模块准入及恢复运行时已闭合。H 1a2a77b5a06-d253-1a98f 实际退出0、三终态与3480/0 B双EOF完整。三seed×512图=1536图，新增4608次reverse，旧64行、旧MAC切片、每行moment和320叶字值逐项复现；源/运行时首末、模型、RNG、observer和数组恢复均通过。[真实参考计算全部原件](e96_reference_projection_20261222/science_actual_v1/)

实际Dense23040、forward MAC992919552；1135929次Fraction检查、1489920次dyadic输入、67875840次dyadic操作，最大Fraction3969位。driver wall51.937754970s / CPU51.703641135s；父到stdout54.767006973s。原上游4608次reverse另保留，反向MAC保持未定义。27原件27534128 B全部全文核SHA并发表；21文本保持原字节，6个NPZ/gzip以原字节分片保存，附重组程序，未重建压缩流。

### 4.1 三个真实矩阵的稀疏正方向

固定原始单位 B=[quality,−pixel,−anchored MAC]，b0=root。736条规范记录/seed逐项核旧64行及新成本负号。原始B/b0仍限4096位；由至多四列子式和共同分母推导，正确路径返回分数≤31070位，明示采用32768位返回/证明门，原每API 10s/50000 Fraction/200000登记操作保持。[字段](e96_reference_projection_20261222/downstream_v1/FIELDS_ZH.md) · [位长推导](e96_reference_projection_20261222/downstream_v1/BIT_BOUND_ZH.md)

H 1a2a79f1fd5-d253-1af7b 实际退出0、三终态与13521/0 B双EOF完整。三次构造及三次独立检查全部complete/positive，均精确满足Bz=0、b0z=γ>0、||z||∞=1：

| seed | rank(B) | 非零坐标 | γ近似显示 |
| --- | ---: | --- | ---: |
| 7103 | 3 | 0,1,2,16 | 3.186576566e−9 |
| 8207 | 3 | 0,1,2,28 | 6.918068768e−10 |
| 9301 | 3 | 0,1,2,11 | 1.873979918e−9 |

这将前述稀疏充分条件落实到三个真实参考矩阵：\(V_{ext}(\rho)\ge V+\rho\gamma\)、\(\Gamma\ge\gamma>0\)。最优Gamma尚未求出；本次没有选择rho、形成参数字或运行实际端点。原离散q+、曲率与F64舍入仍由后继检验。[全部真实结果及独立源码审阅](e96_reference_projection_20261222/downstream_actual_v1/)

六API合计12327 Fraction、24027登记操作，另有2208规范记录解析，实测最大返回位7467。入口到stdout0.218457355s，80次完整读10139467 B，helper5778 B另列；这是保存矩阵代数步骤的成本。全部14原件1592403 B原字节发表；原十进制大整数JSON不经binary64重序列化。

后继把原严格方向d与新z组合，固定半径及回溯，再核两个参数角色的实际F64存储步 \(\widehat\Delta=\operatorname{fl}(\theta+\alpha v)-\theta\)。32个新bias必须从同一STEP600 checkpoint读取并核角色SHA，隐藏激活不能代替参数字。Armijo使用完整96维实际存储步，根CE、质量、像素误差及物理MAC继续在真实端点验收。

## 5. 分阶段 CE 评价真实对照已完成

新 revision_02 先完成全部 512 行的 quality、pixel、物理 MAC；三项全过后才计算 CE 与 Armijo。便宜门失败时 CE 保持 not_evaluated，错误保持 failed_incomplete。原 24 槽、五门与首过顺序不变，本轮没有加入 baseline forward 缓存。

88 项资格实际通过；装配、metadata、完整源码发布与 prelaunch 均已 actual0。124 件冻结文件通过完整路径映射在同一提交 `25bf188261c28bd02aff01ad4dbac23101ae6a3a` 的正常 ref 下逐件核全文、长度、SHA256 与 Git blob；实际 git ls-remote 随后确认该提交。[完整冻结映射](endpoint_efficiency_20261222/revision_02/frozen_publication_v1/) · [真实准入与 prelaunch](endpoint_efficiency_20261222/revision_02/frozen_publication_v1/actual_admission/)

科学任务 `1a2a70903b1-d253-199f6` 已实际退出 0，持久化终态、stdout 842 B 与 stderr 0 B 的双 EOF 均完整。外层 RESULT 779901 B 已全文核 SHA。原16次试验顺序、三个选点、8192对逐行廉价指标、16384次概率与 Dense 输入输出字节，以及三个接受候选的全部五门均与旧原件一致。13个廉价门拒绝的候选 CE 保持未评价；1536对输入完成 CE。

CE interval 调用从32800降至6150，exp interval从229376降至43008，均减少81.25%；forward仍为10592931840 MAC，新增 reverse仍为0。child墙钟本轮观测从1152.319205251s降至1055.683494932s，约8.39%；child CPU从1148.255241524s降至1050.602776919s。父端历史比较另耗160.597061390s墙钟、155.285345063s CPU；其与保存数组重折叠计时有重叠，不能再次相加。258个旧原件共516次完整读取2738673056 B，未重跑旧模型。

完成最终 RESULT/MANIFEST 写入与实际库存扫描的外层区间为1231.718831708s，728件、1920733006 B。这里只报告一次真实比较及精确计数，不据此宣称重复基准上的稳定加速；该数目是当时的实际库存；后续查明部分 TRACE 已缺失，当前可用性及失败原件见[V11 第7节](OUTPUT_PORTFOLIO_PROGRESS_V11_ZH.md#7-历史-trace-缺失与新的保存值诊断)。完整外层结果、库存与主审比对随本次发布。[真实对照结果](endpoint_efficiency_20261222/revision_02/actual_result_v1/)

baseline forward复用的条件推导也已发表：保持固定确定性身份、次序和费用定义时，结构forward MAC可从10592931840降至6290280448，包含三次首次基线计算，约40.6181%。这尚未做真实缓存对照；如果墙钟进入效用定义，需相应重建控制模型。[基线复用推导](baseline_forward_reuse_20261222/theory_v1/)

基线复用已有最小核心及revision02：每seed第一完整trial闭合后才成为唯一origin，后续复用26物理数组和141节点证据；candidate、评分、law、CE及每trial10条实际witness继续计算。独审发现超限返回字节漏计和close/abort覆盖首错，revision02已在源码层修复并独审通过；原8GiB/3GiB门不变，另明确gzip剩余额度与EOF探针计量。父端37成员数组核验、历史16trial比较和显式恢复profile仍在接线，尚未执行缓存科学对照。

## 6. HIA已完成真实模型副本事务

普通worker的真实12+4和全部499原件已经验证并发表。在此基础上，revision_03 H 1a2a72da831-d253-19ec3 已实际退出0，stdout222 B、stderr173 B完整；stderr保留实际Python语法警告。

本次绑定真实JointLowCost STEP600的21个参数/缓冲角色、119864 B，仅在64字bias范围做替换、提交和逆向恢复。实际64次正向与64次逆向Native，加2次准入，共130 Native、2 Reference、2构建/4linker、5 SMT，13项检查全过。状态为ready→staged→commit→restore，最终全部21角色字节恢复；原104状态、45运行时与4453文件修复树保持。

全部436原件7822083 B已逐成员核对后归档，1596824 B ZIP及9分片完整读回并发表，SHA256为9608666199ddc24a42e35a829d0d469c26bf38582442bfca4da8c817c1ebf7c5。[真实事务与全部原件](hia_real_model_snapshot_20261222/revision_03/)

新正常context、验证、评价、adopt及生命周期已经用于真实模型副本的字值管理。原过期context、created_ns、journal和receipt保留。完整F64模型forward、两个参数角色的E96原生接入、硬件或整批原子CAS、完整模型backend与全局部署收益仍各有后继实现。

## 7. 原件、资源与验证范围

六旧失败诊断的两代 26 原件共 31,918,133 B 已完整发表。主审 全文读回 163 分片并重组 31,948,800 B USTAR，SHA256 为 `05e63a0c817ee384d799104434da8583de91a508997a561609d452f1b81b0eb8`。全部 178 件分组发布后正常 ref 核同。v1 的算术预算失败、r2 的保存数据重折叠成功和六原科学候选拒绝均保留。[全部原件和原失败结果](hard_mac_six_failure_diagnosis_20261222/results_v1/)

Colab 原诊断 `5e92790d-ceae-4cf4-b47e-47f96a344d76` 仍为 UNKNOWN，Kaggle OAuth 的未知效果也保持原身份。现有 Colab status 路由可能补交已持久化的取消意图；空 inventory 或 FIXED_RUNTIME_NOT_FOUND 均不能证明原脚本停止。没有重放未知任务或更换账号来替代原回执。可执行的有限工作在当前已绑定 ROG 环境继续。[原 UNKNOWN 的源码恢复边界](omni_fulltext_20261222/provider_cuda_copy_v1/original_unknown_source_review_v1/)

ba1f 完整模型任务实际 exit1，首错是 official-reference CUDA 目录的来源/权限门。326 原件及失败证据已经完整发表；离线 78 案例、318 检查不能代替真实 GPU 科学任务通过。完整四模态 encoder/codec、同步、联合评价与模型 checkpoint 后续执行继续保留为独立出口。[ba1f 完整原件](omni_fulltext/ba1f_complete_evidence_v1/)

主控制方向仍使用512条训练输入，没有新增未曝光保留集。7103/k4、8207/k5、9301/k4三个原候选已固定；来源43项资格（4正例、39指定拒绝）、源装配和后继恢复运行时均已完成。USPS2007实际评测及根后处理也已完成，负结果详见下文。[固定协议与实现](strict_usps_retest_20261222/)

随后metadata H 1a2a74e3869-d253-1a366 实际退出1：固定Torch路径缺少libc10.so。首错发生在模型导入前，没有生成新runtime extra/source freeze，没有执行USPS模型。

缺失文件现已实际恢复。原wheel保留前缀中的完整成员经两遍前缀SHA及有界解压核得1553824 B，SHA与原RUNTIME相同。恢复H 1a2a7617779-d253-1a617 退出0，三终态及388/0 B双EOF完整，目标全部字节已读回。下载、包安装、新硬链与模型调用均0。[来源、恢复源码和实际结果](runtime_libc10_recovery_20261222/v1/)

恢复文件为明确的新inode/nlink1；旧nlink3是过去观察，原RUNTIME、旧gate、旧47树及原metadata失败保留。后继50文件冻结、正常ref全文/blob核对和实际git ls-remote已闭合。固定请求实际完成6021对、12042端点与7784334144 forward MAC。

### 7.1 固定三候选的 USPS 实际负结果

科学H 1a2a77ca877-d253-1a9cd 实际退出0，三终态与908/0 B双EOF完整。每seed2007行，三个候选均未通过原三门。没有新拟合、reverse或候选重选，所有负输入索引保留。[原科学结果](strict_usps_retest_20261222/science_actual_v1/)

后处理H 1a2a79100f5-d253-1ad38 实际退出0，三终态与742/0 B双EOF完整。它只读保存CE并向外舍入恢复moment enclosure后聚合根目标；没有把条件CE均值代替根CE，也没有宣称重现原逐图直接moment舍入图。

| seed | 根CE增量近似 | quality增量近似 | pixel error增量近似 | 路径MAC增量近似 | 根四门 |
| --- | ---: | ---: | ---: | ---: | --- |
| 7103 | −2.779466179e−10 | −7.182404999e−9 | +5.284818227e−8 | −1.878590670e−6 | 拒绝 |
| 8207 | −3.672242290e−10 | −1.313017508e−8 | +1.190581320e−7 | −9.765692599e−7 | 拒绝 |
| 9301 | −6.159856265e−10 | −2.541918950e−8 | +2.599163046e−7 | −7.167343707e−7 | 拒绝 |

三组根CE区间上端点严格为负；仅平均路径MAC门通过，根CE、quality、pixel三门失败。条件CE确定下降数为1265/1629/1588，各自总数2007；原负索引与精确数完整保留。[根后处理全部10原件](strict_usps_retest_20261222/root_postanalysis_actual_v2/)

科学Dense4624128、q+节点1697922。science在RESULT前wall865.614122263s/CPU860.894925730s；driver最后文件前wall869.401094399s/CPU863.890172162s。collector到完整库存wall933.285048384s/自身CPU62.855165673s，后者不含子进程CPU。后处理另有2650050次原语登记，wall1.861683485s/CPU1.759259472s，完整处理6021行。

原科学输出401件1422244179 B，由实际父过程全量refold并保留在绑定主机；Root已发表9份核心原文本及3个CE原gzip，未声称下载全部1.42GB。后处理10件2037058 B完整原字节已发表，其中3份SUMMARY按相同SHA复用原科学全文读取字节。[科学发表范围](strict_usps_retest_20261222/science_actual_v1/ROOT_REVIEW.json) · [CE原流](strict_usps_retest_20261222/science_actual_v1/CE_STREAMS_ROOT_REVIEW.json)

因此执行缺口已闭合，跨域泛化仍是明确的实证问题。USPS已暴露，作为开发证据保留；E96稀疏诊断仍只使用原训练参考。后继若根据这些外部结果设计方法，需另固定新的未曝光确认数据，不能重称USPS为新holdout。

## 8. 当前剩余出口

| 工作 | 当前完成 | 下一实际出口 |
| --- | --- | --- |
| 条件NDU与政策桥 | 连续条件模型、固定政策16项及共享参数14项 | 真实backend误差与完整训练比较 |
| E96真实参考 | 1536图、4608新reverse、旧64逐行一致，全部27原件发表 | 此阶段已完成 |
| E96扩块收益 | 三个真实rank=3、四稀疏正方向、独立等式检查 | 双参数块F64候选及原五门 |
| 固定三候选USPS | 6021对与根后处理完成，三候选全部拒绝 | 泛化问题的方法修订及新确认 |
| HIA权重事务 | 正常worker、真实模型副本事务及全部436原件 | 双参数角色、F64计算与完整model backend |
| 资源优势 | 分阶段CE真实对照、基线复用条件与修订源码 | 真实缓存对照及总训练费用比较 |
| 完整四模态 | 架构/来源审计、ba1f失败全部原件 | encoder/codec/同步/联合评价及真实GPU |
| 未曝光保留集 | 与已曝光USPS角色分开 | 先固定新数据及规则再执行 |

当前工作顺序是完成双角色候选与实际端点验收，同时闭合基线复用父端并进行同结果对照；然后以真实结果升级控制和泛化方法。HIA原生计算与完整四模态后端继续保持独立的实现出口。总体完成度采用这些具体验收项表达，不用文件数量推算模型完成百分比。

计算资源仍优先考虑 HeptaRuntime 的 Colab/Kaggle；原Colab诊断和Kaggle OAuth未知效果保留原身份，未重放或换key/账号。已绑定ROG上的可执行工作继续推进。新增源码、证明、原始正负结果及费用持续推送研究分支，实际Git变更行数逐提交核对，正常ref全文/blob回读。全部blocker尚未闭合。

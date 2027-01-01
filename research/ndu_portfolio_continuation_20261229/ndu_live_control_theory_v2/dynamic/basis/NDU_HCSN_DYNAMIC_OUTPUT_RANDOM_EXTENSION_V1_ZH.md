# NDU–HCSN 动态输出组合：随机扩展与可执行误差界 V1

本文给出 encoder→forward dynamics→递归效用→动态输出选择的统一接口，并明确当前确定性 H36 实现向随机全模态控制扩展时必须保持的条件。第3–5节是本稿的条件推导；它们不改写既有实验或执行权限。

## 1. 完整状态与控制

以多模态 encoder 建立初值：
\[
z_0=E_\theta(x_{\rm text},x_{\rm audio},x_{\rm image},x_{\rm video},
{\rm masks},{\rm timestamps}).
\]
控制状态还需包括生成器内部记忆、已交付输出、剩余资源、实际时钟和 owner/lease/epoch：
\[
S_t=(z_t,H_t,D_t,B_t,C_t,O_t).
\]
压缩后的初值必须保持决策所需信息；否则保留原输入引用或额外记忆。流式新输入在被观测后更新状态。策略只能使用实际可观测信息；部分观测时可用 belief state。离线 target 可参与训练和验证，部署决策不能读取尚不存在的 ground truth。

动作包含 cell/模态计算分配、参数编辑、reset、继续/停止、候选接纳、输出转换和交付。文字 token、连续图像/语音、视频时序分别保持自己的输出类型。当前图像/语音双候选的 raw 凸混合只是一个具体的交付子问题。

一个待识别的联合动力学生成元可写成
\[
\mathcal L^a_\theta v=b_\theta(s,a)\cdot\nabla v+
\tfrac12{\rm tr}(\sigma_\theta\sigma_\theta^\top D^2v)
+\sum_j\nu_{\theta,j}(s,a)\{v(R_{\theta,j}(s,a))-v(s)\}.
\]
首次穿越边界还需明确 reset/边界条件。确定性 cell 推进不自动提供随机转移律。Merton 提供连续时间控制问题的组织方式；递归效用有 Duffie–Epstein 的基础。[1,2] He–Xiong 研究的是展期损失与内生违约边界，将它映射到 HCSN 是本项目的建模选择。[3]

资源状态必须包括 encoder、模型加载、forward、编辑、搜索、reset、渲染和交付。Work 声明单位、实测 CPU/GPU 时间、内存与货币费用分别记录，不能把未知费用填零。

## 2. 与已有逆算子一致的 NDU

固定偏好与评价尺度，考虑
\[
Y_t^\pi=\mathbb E_t[\Phi(S_T^\pi)+
\int_t^T\{r(S_s^\pi,a_s)-\rho Y_s^\pi-\lambda\log\cosh(Y_s^\pi)\}\,ds],
\quad \rho>\lambda\ge0.
\]
状态过程存在、平方可积终值及可积阶段项是条件。driver 对效用变量全局 Lipschitz。若光滑性和动态规划成立，候选方程为
\[
\partial_tV+\sup_a\{\mathcal L^a_\theta V+r(s,a)-\rho V-\lambda\log\cosh V\}=0,
\quad V(T,s)=\Phi(s).
\]
边界、状态约束和策略取得仍需分别证明。写出 HJB/BSDE 不意味着一般全模态求解已完成。

步长 \(\Delta>0\) 的隐式递归对应
\[
h_\Delta(y)=(1+\rho\Delta)y+\lambda\Delta\log\cosh y,\qquad
Y_n=h_\Delta^{-1}(\mathbb E_nY_{n+1}+\Delta r_n).
\]
因为 \(h_\Delta'(y)\ge1+(\rho-\lambda)\Delta>1\)，它严格递增且满射；逆映射 Lipschitz 常数为至多
\[
C_\Delta=\{1+(\rho-\lambda)\Delta\}^{-1}<1.
\]
改变物理步长要同时转换参数、费用和边界。一次模型比较内偏好版本必须固定，否则所谓 NDU 改进可能只是改了评分规则。

## 3. 有限递归的统一扰动界

设一步条件算子 \(\mathcal R_{n,s,a}\) 单调且对 sup norm 为1-Lipschitz，\(h_{n,s,a}^{-1}\) 单调且 Lipschitz 常数至多 \(C_n\)。动作集合有限非空，所有值留在共同有界域。定义
\[
(\mathcal T_n v)(s)=\max_{a\in\mathcal A_n(s)}
h_{n,s,a}^{-1}(\mathcal R_{n,s,a}(v)-c_n(s,a)).
\]
则 \(\|\mathcal T_n v-\mathcal T_n w\|_\infty\le C_n\|v-w\|_\infty\)。
证明：固定动作先应用 \(\mathcal R\) 的界，再应用 \(h^{-1}\) 的界；有限最大值的差不超过逐项最大差。单调性同样保留。

若在共同域上
\[
\sup_v\|\widetilde{\mathcal T}_n v-\mathcal T_n v\|_\infty\le d_n,
\qquad \|\widetilde\Phi-\Phi\|_\infty\le d_T,
\]
向后归纳得到
\[
\|\widetilde V_0-V_0\|_\infty\le
\left(\prod_{j=0}^{T-1}C_j\right)d_T+
\sum_{n=0}^{T-1}\left(\prod_{j=0}^{n-1}C_j\right)d_n.
\]
空乘积为1。常数情形为 \(C^T d_T+d(1-C^T)/(1-C)\)，其中 \(C<1\)。
这里 \(T\) 为有限递归的步数；第2节连续时间终点离散后另行对应到该步数。

必须对整段共同域建立一步误差和域不变性。条件律、质量 critic、数值离散与舍入分别贡献到 \(d_n,d_T\)；若近似改变可执行动作集合，上述前提不自动成立。几个样本的平均误差不能替代统一误差。

再假定共同策略类中每个策略满足 \(|\widetilde J(\pi)-J(\pi)|\le E\)，返回策略满足
\(\widetilde J(\widehat\pi)\ge\sup_\pi\widetilde J(\pi)-\varepsilon\)。则
\[
\sup_\pi J(\pi)-J(\widehat\pi)\le2E+\varepsilon.
\]
证明是在最优值和返回策略之间各插入一次近似效用并应用统一误差。未测出的 \(E\) 不能设零。递归 NDU 也不一般等于每条轨迹标量收益的简单均值，不能忽略条件递归而套用均值置信区间。

## 4. 固定权重与动态终端权重的差别

三类策略不同：生成前固定 \(w\)；终端观测后选 \(w(S_T)\) 且此前转移律不受它影响；整个过程中动态调整分配并影响未来生成/预算。当前 exact K2 Gram 求解可作为部件，不自动等于第三类控制。

### 4.1 一个严格的随机反例

两个终端状态以相等概率出现，当前未知；效用为
\[
g_0(w)=-w^2,\quad g_1(w)=-(1-w)^2,\quad 0\le w\le1.
\]
固定权重的最优平均效用为 \(-1/4\)，在 \(w=1/2\) 取得。逐状态各自最大化得零。在终端状态可观测、选择可行且无额外未计费用时，\(w(0)=0,w(1)=1\) 的动态方案取得零。

若权重须提前固定，单个样本终端上的零效用不是整体可取得下界：据状态0选出的 \(w=0\) 在完整分布上的平均效用为 \(-1/2\)。一步 NDU 把这三个值送入同一严格递增的 \(h^{-1}\) 后，排序和差距依然存在。

所以，确定性 complete-path lower 的论证不能改成“抽一条随机路径”直接使用。另一方面，当 terminal allocation 本来就是允许动作，terminal envelope 可对应可执行策略，而不仅是固定权重问题的乐观上界。

### 4.2 有限动态终端选择的取得

假设终端状态有限，每个状态的 dyadic 权重集合 \(W(s)\) 有限非空，状态在选权重时可观测，此前转移律不依赖尚未选择的权重，选择/渲染/交付费用已放入共同模型。设
\[
G(s)=\max_{w\in W(s)}g(s,w),\qquad
w^*(s)=\text{固定 tie rule 下的一个 maximizer}.
\]
以 \(G\) 为终端值作完整 Bellman 递归，逐节点选择 maximizer，终端使用 \(w^*(S_T)\)，就取得该有限动态问题最优值。

证明：有限集合保证 maximizer 与可测选取存在。任意终端选择逐状态不超过 \(G\)，单调递归给出上界。所选终端函数逐状态等于 \(G\)，此前逐节点的最优动作使向后归纳的每一步等号成立。

若费用依赖权重，需同时优化该费用；若权重影响此前转移，则纳入全过程状态/动作；若只能观察粗状态，则不能选择依赖隐藏细节的权重。这里没有移除这些条件。

### 4.3 实现结果类型

随机扩展应分别保存固定权重策略与终端可观测权重策略。后者需要完整 state/mask→weight 映射、非终端动作、条件核、观察时刻和执行费用。现有 Selection 保存四个 mask 的选择，但确定性 numeric.sweep 尚未实现一般随机核。

当前 attained-path 新源保留首遍完整2478节点、7844 service actions、2415 TAIL actions，在确定性成功律中跟随实际取得的完整路径，用同一终端 mask 的权重形成可取得下界，省去第二遍 fixed-weight 图。已有独立推导为 fcfbb16b62a77406e8f34af3cac246a76e207a45；ROOT 接受为3934d211e1865e8e274b0e39445f69702cdb530d。本节说明随机扩展的精确分界，不改变该已接受结论。

## 5. 训练、推理与参数编辑

训练可分为三种目标：建立 encoder/cell/decoder 的预测或生成能力；识别条件转移和校准质量模型；在冻结偏好及预算下优化 controller。联合训练也须保留外部评价规则与未参与选择的评估集。Neural ODE 与 score-based SDE 给出可学习连续动力学的已有路线；它们的存在不证明任意 HCSN 组合已具有生成能力。[4,5] 高维 BSDE 神经数值方法也有已发表实例。[6]

NDU 给完整轨迹和交付组合评分，参数更新仍需实际算法。梯度、局部读出求解、有限权重编辑是不同方法。对权重编辑可使用保守接受规则：在共同输入、偏好、策略类和费用规则下，新方案效用下界超过旧方案上界加尚未计入的编辑/验证成本，才据此接受净改进。有效性依赖区间和成本的完备性；NDU 的名称本身不提供参数唯一逆解。

推理从 encoder 与真实 owner 状态进入；每次实际 cell/模型操作后更新预算与观察，再决定继续、reset、分配或停止。最终输出要核对身份、期限、返回状态和完整字节。离线 bank 的 exact Gram 可作为算术基准和训练参考；线上需使用部署可获得的任务判据或已校准 critic，其误差进入第3节。

Natural46 当前结果来自固定历史 HCSN 32×2 特征和两个 residual readout，128次接受更新不等于完整 foundation 的无梯度训练。相同23638测试字节上，baseline test NLL=2.3773329657239484；validation选中的30301为2.371121061505453；30302为2.3719261231720257。validation ECE 则由0.022282307713583117变为0.027594532866079127和0.02291284935164546。改善与退步同时保留。

两次优化均停于 iteration budget；严格最优性 gap 与真实 NDU 净优势尚未建立。历史 holdout 已重复使用，按探索性解释。public35原件映射为7041a1abba1eeb14d507e1746a105457be069ab5；summary为49673e761d17852caf76e355e964e5a627ee8f95；预先冻结的selection为e8508475318a5552c775d2b6123431e98873571d。

## 6. HIA 的作用与当前实际推进

HIA 可实现固定整数算子、cell 状态推进、调度核、参数编辑/回退和缓冲 ABI。当前双候选精确 renderer 使用 \(Q=2^{127}\)、每候选四个32×24位乘积、ten-limb完整幅值、ties-to-even一次舍入和完整最大误差。它保持所声明的输出算术；不会替代数据、模型能力或条件律校准。

V2源码13b1c85d7c5228e0a43a3e429e19c73aa51ef4bc为45024字节。合同2fb658cad9fa74d419a73181dffd81acef7f0ddd修正了中断语义：成功需要本次正常返回、ABI/Core双层状态、完整缓冲、count/commit、输入和源码身份及期限同时成立。commit位单独不足。

独立peer e5f9394fd188a7653b38cefcb91ad421a7cde5c9给出正常单调用参考VM上界 \(171+2180n\)：image为1,709,291，speech为8,929,451；两次总和不能合称一个10M预算。这是源级上界，不是实测速度。普通 direct buffer 有限验证与严格 checked-release、独立buffer机器精化分别记录；当前后两项的缺口没有被样本测试替代。

原N32 ordinary8、Terminal ordinary8、Python renderer6三套合计22项已通过且完整保留，ROOT接受114664f65d4215b66309f968550873a759b058f2。N32这套使用N1小图，不能冒充完整N32。另一个Envelope原8实际handoff f108b006bb446bb18789d0640c33811776d0bd84报告完整两图运行通过，仍由ROOT逐项核原件。Bank→单envelope→attained path新源预览703d3e93124b96a1c96e13cae8e45a51b2f39876保持独立BankFamily类型，不伪造旧token，也不恢复已停止owner。

Natural46完整原ZIP在原执行主机封存：38893365字节，SHA256 a5e9db06e72421373e05e2c7902231822a2a8e64b6618ed99186f6739e0f6cde。慢通道只读补收超时，完整ZIP的Library交付仍有缺口。公共原件、科学结果和完整私有归档的状态分别保留。

## 7. 直接实现顺序

1. 以同一Work完成真实bank获取、单envelope、attained path与精确renderer，包含全部读取、编码、owner观察与最后返回成本。旧获取路线仍过高，新优化逐项绑定前提。
2. 新建合法live生命周期：获取前绑定目标，真实保留剩余预算/操作数，计获取前缀时钟/费用，最终渲染和交付检查权限。余额零的TERMINAL旧owner不能由离线算术复活。
3. 加入显式条件转移核，分别实现固定权重与终端动态权重结果；再推进会改变未来forward dynamics的持续分配。
4. 接入最新HCSN Stem和同一自然任务的文字/声音/图片/视频，冻结资源、偏好、指标与新评估数据后验证完整净收益。

以上为原目标的增量数学与接口工作。真正的全模态foundation完成，需要最后一层自然任务和真实闭环证据。

## 参考来源

[1] Merton, R. C. (1969). Lifetime Portfolio Selection under Uncertainty: The Continuous-Time Case. The Review of Economics and Statistics, 51(3),247–257. https://doi.org/10.2307/1926560 。

[2] Duffie, D. and Epstein, L. G. (1992). Stochastic Differential Utility. Econometrica,60(2),353–394. 原发表版本：https://www.kellogg.northwestern.edu/faculty/skiadas/research/Papers/sdu_Econca92.pdf 。第2节是本项目的特定参数化；第3–4节为本文条件推导。

[3] He, Z. and Xiong, W. (2012). Rollover Risk and Credit Risk. The Journal of Finance,67(2),391–430. 作者提供的发表版本：https://zhiguohe.net/wp-content/uploads/2023/12/The-Journal-of-Finance-2012-HE-Rollover-Risk-and-Credit-Risk.pdf 。

[4] Chen, R. T. Q., Rubanova, Y., Bettencourt, J. and Duvenaud, D. K. (2018). Neural Ordinary Differential Equations. NeurIPS 2018. https://proceedings.neurips.cc/paper/2018/hash/69386f6bb1dfed68692a24c8686939b9-Abstract.html 。

[5] Song, Y., Sohl-Dickstein, J., Kingma, D. P., Kumar, A., Ermon, S. and Poole, B. (2021). Score-Based Generative Modeling through Stochastic Differential Equations. ICLR 2021. https://openreview.net/pdf/ef0eadbe07115b0853e964f17aa09d811cd490f1.pdf 。

[6] Han, J., Jentzen, A. and E, W. (2018). Solving high-dimensional partial differential equations using deep learning. PNAS,115(34),8505–8510. https://doi.org/10.1073/pnas.1718942115 。作者机构的发表信息：https://collaborate.princeton.edu/en/publications/solving-high-dimensional-partial-differential-equations-using-dee/ 。

仓库证据按文中immutable Git blob和原source packet定位。本文新增推导不修改既有实验、失败原件、数据划分或执行权限。

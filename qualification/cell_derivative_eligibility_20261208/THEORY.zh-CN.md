# 固定 recurrent operator 的 eligibility 与教学信号

本研究固定 #8202 head `60f4d38498221be8083edd5e7ab19b8c7fcc8de8` 的真实 Model/CfC。源码摘要见 SOURCE_MANIFEST；不重写旧 bd244 研究。目标是判断梯度重构的正确性与局部近似的边界，不做任务收益、最优学习法或 RSI 声明。

## 1. 从生物观察可以提出什么问题

Francioni 等的 Nature 正式论文于 2026-02-25 在线发表。小鼠 BCI 任务中，树突信号随神经元的任务作用而呈不同符号，干扰相关树突活动影响学习；论文仍明确没有辨明这些活动对应的精确突触学习算法。这支持检验神经元特异教学信号，不证明 Hepta 已实现反向传播或获得学习优势。[原文](https://www.nature.com/articles/s41586-026-10190-7)

e-prop 的精确分解与可在线取得的近似教学信号须分开：一般递归网络的理想教学信号含未来影响，在线近似会舍去其中部分。RFLO 也明确区分丢弃非局部项与采用随机反馈这两个近似。本实验只改变前者中的时间传输矩阵，保持真实 terminal 教学向量，避免同时改变多个机制。[e-prop](https://pmc.ncbi.nlm.nih.gov/articles/PMC7367848/)；[RFLO](https://elifesciences.org/articles/43299)

## 2. 精确前向敏感度

令编码器参数为 θ∈R^P，读出参数为 φ，h_t=F_θ(h_{t−1},x_t)，最终损失 L=ℓ(H_φ(h_T,a),y)。输入、action、mask、sample weight 在求导时固定；整个序列使用同一份参数，h_0=0 与 θ 无关，所有实际算子在所考察参数邻域可微。

取列式 Jacobian：J_t[j,i]=∂h_t[j]/∂h_{t−1}[i]，B_t[j,p]=∂F_t[j]/∂θ_p，E_t[j,p]=∂h_t[j]/∂θ_p。

    E_0 = 0
    E_t = J_t E_{t−1} + B_t
    ∇θ L = E_Tᵀ λ_T,  λ_T = ∂L/∂h_T

这是链式法则的精确重排。batch 中逐样本维护 E，再用已含 sample weight 的 λ 求和。φ 不进入 recurrent E；其直接输出损失梯度必须另外计算，并与原 BPTT、有限差分逐参数对齐。若损失在多个时刻出现，推广为 Σ_t E_tᵀ ∂ℓ_t/∂h_t；本轮只实验实际实现的 terminal objective。

若初始 checkpoint state 依赖 θ，必须保留正确 E_0；序列内更新 θ、改变路由、detach/reset 或使用另一参数版本都不受上述固定参数证明覆盖。浮点实验检验有限误差，不证明量化映射处处可微。

此精确源码的 sigmoid 为 exp(−logaddexp(0,−x))，GRU/CfC 门没有 hard clip；clip 只在未调用的 fit_step 中用于梯度范数。所有实际 forward（包括全部有限差分扰动）都记录 sigmoid/tanh preactivation 极值、实际输出饱和计数与 logit span。预登记 |sigmoid preactivation|<20、|tanh preactivation|<8、logit span<20 的诊断包络及余量；这些是避免饱和的保守审计域，不是源码的分段导数阈值。固定 dt=0 也只对参数求导，不对输入时间边界求导。

## 3. 实际 GRU 的行向量约定

源码使用 h @ U。以下 D(v) 为对角矩阵，h,z,r,n 均指当前一步对应向量。

    A_n = D(z(1−n²))
    A_z = D((n−h)z(1−z))
    A_r = A_n U_nᵀ D(h r(1−r))
    J = D(1−z) + A_z U_zᵀ + A_r U_rᵀ + A_n U_nᵀ D(r)

固定先前 h 后，W_g[i,k] 的 B 列为 A_g[:,k] x[i]，U_g[i,k] 为 A_g[:,k] v_g[i]，b_g[k] 为 A_g[:,k]；v_z=v_r=h，v_n=r⊙h。A_r 一般不对角：reset-gate 参数的即时影响也可能到达多个 state 坐标，不能把这些项静默丢掉。

## 4. diag-SSM 与 CfC

diag-SSM：n=tanh(xW_x+b_x)，α=sigmoid(decay)，h'=α⊙h+(1−α)⊙n。

    J = D(α)
    B_Wx[i,j] = e_j (1−α_j)(1−n_j²) x_i
    B_bx[j] = e_j (1−α_j)(1−n_j²)
    B_decay[j] = e_j (h_j−n_j) α_j(1−α_j)

每个编码器参数仅影响所属坐标 owner(p)，因此可精确压缩成一个 eligibility/parameter：e_t[p]=α_owner e_{t−1}[p]+B_t[owner,p]，梯度为 λ_owner e_t[p]。本轮实际实现这一压缩正对照，与 dense E 独立比较。

研究 CfC 使用 u=[x,h]，f1/2=tanh(uW_f1/2+b_f1/2)，g=sigmoid(ta·dt+tb)，h'=(1−g)f1+g f2。dt 是 x 的末列，同样作为普通输入进入 u；对参数求导时 dt 固定且有限非负。

    A_f1 = D((1−g)(1−f1²)); A_f2 = D(g(1−f2²))
    A_ta = D((f2−f1)g(1−g)dt); A_tb = D((f2−f1)g(1−g))
    J = Σ_g A_g W_g[input_dim:,:]ᵀ

B_Wg[i,k]=A_g[:,k]u[i]，B_bg[k]=A_g[:,k]。这检验仓库研究 CfC 的导数，不认证其与官方 ncps runtime 完全同构，也不把 CfC 加入当前 CellSpec kernel registry。

## 5. 单一差异的局部近似

保持实际前向轨迹、完整即时 B_t、真实读出 φ 和 terminal λ_T，仅将 J_t 换成 D(diag J_t)：

    Ẽ_t = D(diag J_t) Ẽ_{t−1} + B_t.

这叫 diagonal temporal transport approximation；一般 GRU/CfC 中仍保存 H×P，因此不冒充一个已实现的低成本、完全突触局部 e-prop。它只隔离跨神经元的时间 credit。diag-SSM 的 J 本来对角；全对角 recurrent GRU 是另一正对照。T=1、E_0=0 时，无论 J 是否耦合，该近似亦与精确结果相同。

## 6. 两步 GRU 的解析负例

H=2，input_dim=action_dim=1，output_dim=3，T=2。所有 x、action、初始 h、bias 为 0；所有编码器矩阵为 0，唯一例外 U_n[0,1]=2。于是 z=r=(1/2,1/2)，实际 h_1=h_2=0。

读出固定：W_h=[[1,0],[0,1],[0,0]]，W_y=[[1,0,−1],[0,1,−1]]；读出 bias 全 0。head hidden=0，三类 logit=(0,0,0)。标签 class 1 时 logit gradient=(1/3,−2/3,1/3)，因此 λ_T=(0,−1)，这里没有缺失的 1/2 因子。

在 h=0：J=[[1/2,0],[1/2,1/2]]。对 bn[0]：

    E_1[:,bn0] = (1/2,0)
    E_2[:,bn0] = J(1/2,0) + (1/2,0) = (3/4,1/4)
    Ẽ_2[:,bn0] = (3/4,0)
    ∂L/∂bn0 = −1/4，而局部近似给 0。

对 bn[1] 两者均给 ∂L/∂bn1=−3/4。此例必须按冻结配置保留；若程序不能复现，先判实现/验证有误，不更改参数寻找更漂亮的负例。

## 7. 最强固定方向 scalar 对照

同一两步 diag-SSM，H=2、input/action=1、classes=3，全部编码器参数为 0，所以 α=(1/2,1/2)，h=0。读出与上一节相同。只改变标签 class 0 / class 1，所有 label-independent eligibility 和参数保持相同。

两目标的 λ 分别为 (−1,0)、(0,−1)，编码器梯度仅 bx 两坐标非零，分别 (−3/4,0)、(0,−3/4)。令 G=[g_0,g_1]：GᵀG=(9/16)I，两个奇异值均为 3/4，rank=2。

即使允许事后选择任意最佳固定方向 v，并允许每目标任意正负标量 c_i，最优 rank-1 误差仍为 ||G−vcᵀ||_F≥3/4，相对误差≥1/√2。该 oracle 比指定一个弱广播方向更强。

限制仅针对同一固定 profile、label-independent eligibility、固定参数学习率/映射、未激活 clamp 的确定性单方向更新。量化、clamp 或不同轨迹/eligibility 会改变此几何关系；多个扰动加标量奖励的期望梯度、REINFORCE、适应后的映射、事后将梯度编码进 eligibility 都不由这个下界否定。

## 8. 复杂度、现契约及下一模块

一般 dense RTRL 每样本保存 H×P，朴素时间 O(T H²P)、状态 O(HP)；dense GRU P=O(H²) 时分别 O(TH⁴)、O(H³)。BPTT 在这里约 O(TP) 算术和 O(TH) 轨迹缓存。diag-SSM 的精确压缩 eligibility 为 O(TP) 时间、O(P) 状态。报告逻辑数组字节与实际进程 RSS，验证日志另计；小尺寸 wall time不作规模性能结论。

PlasticityV3 的 `ParameterGeneratorProfileV3.signals` 是逐 parameter_id 的记录向量，每条 eligibility/modulator/learning_rate 虽为标量，整体已可表达坐标特异更新；common update_scale 只遍历同一冻结 profile 的缩放，不能据字段类型把整个协议说成一个全局 scalar。Q32 乘法、clamp、信任域、证据和 mutation allowlist 仍是独立限制。该 generator 本身不计算这些信号的正确性。

另一路 `hepta-neuron::accumulate_plasticity` 接收低维 modulator 向量及显式 group projections；sparse checkpoint 的 e_t=decay·e_{t−1}+drive·activation 是活动痕迹，并有 L1 投影。它不是上述 GRU/SSM 的参数 Jacobian。

最小下一实现是固定 encoder checkpoint/version 的 diag-SSM derivative-eligibility adapter：明示参数 layout/owner、初始 E、观测顺序、缺失标签、教学头与 action/目标来源，再输出可审计的逐参数梯度与 Q32 量化误差。遇参数版本变化必须拒绝或显式重放/截断；不能悄悄继续旧 trace。先接通训练提案证据，不把训练分数送作独立 EVAL，也不自行授权 adoption。GRU/CfC 的稠密或近似 credit 应是另一个明示研究模式。

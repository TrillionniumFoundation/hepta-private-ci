# 从固定 Cell 权重到可观测特征与新 Cell：可实现性准则

## 1. 结论与源码边界

新增特征真正扩大可实现集合，需要在旧设计的正交补中产生与旧残差相关的分量；“新增参数后 ridge 目标更小”单独不足以证明容量扩大。本文给出投影恒等式、固定原始 anchor 的 Schur complement 解、有限旧任务保护代价，以及特征可部署性和授权条件。这是标准线性代数在 Hepta 合同下的推导，不是新原创定理，也不声称新 Cell 已实施。

原 round 0 的实际八列为
$$
x=(1,s_{\rm self},s_0,s_1,s_2,s_3,-{\rm Call},{\rm Risk}),
\qquad s_j=2(b_j-{\rm LOW})/{\rm SPAN}-1.
$$
每个 upper Cell 4–7 各有 2,560 行，四个设计分别处理。第九列是目标 drive。原程序先生成可达目标，再从 forced 旧状态构建设计；实际自由前向控制器也读取同一步的旧状态。未来 desired boundary、目标 drive 和标签不属于建议新增的输入。[direct.rs](inputs/exact-collocation/inputs/direct.rs)、[network.rs](inputs/research/network.rs)。

四个 Cell 的精确有理数审计各有非零左零空间见证，证明固定八维无约束空间也不能零残差实现该目标。MSE 下界近似显示为：

| Cell | 精确 MSE 下界的 binary64 显示 |
|---|---:|
| 4 | 0.007233337651504147 |
| 5 | 0.08684384709272960 |
| 6 | 0.037977660317402004 |
| 7 | 0.030267727753547732 |

结论依据是[原精确分数](inputs/exact-collocation/execution-v1/CELL_RESULTS.json)，显示值不是证明本身。原无约束拟合每个 Cell 都有一个负 gain，所以 U 不是受限原 Cell 的可行上界；正下界 L 仍适用于该子集。L/U 显示为 1 不代表精确相等。本文没有重算该审计，也不把固定设计的结论扩展到其他目标或参数改变后的自由轨迹。

两种现有目标必须分开：

- 研究 direct_solver::fit_cell 使用 MSE、当前参数 anchor、本轮列尺度，在归一化系数上加正则；下一轮重新计算这些量。[direct_solver.rs](inputs/research/direct_solver.rs)。
- 生产 fit_cell_head_ridge_v1 使用 sum-squared loss，对所绑定 prior 加一次正则，包含 bias；校验 objective/prior contract，先合并数据矩再加 prior。数值结果不授予发布、选择或采用权限。[head_ridge.rs](inputs/production/head_ridge.rs)。

下文固定 g1 是明确的新目标条件。不能把历史 current-anchor 研究重新命名为 fixed-anchor，也不能在 sum 与 mean 间切换而保持 λ、声称目标未变。

## 2. 可部署特征先于拟合

令 \(\mathcal F_t\) 为当前时刻已获授权的外部输入、旧状态、过去输出，以及固定 DAG 顺序中已经完成的 Cell 输出。新增特征应为
$$
z_t=h_\eta(\mathcal F_t),
$$
其中算法、版本/参数、归一化、clipping、数值格式、时序与最大资源需求均固定。y 只进入训练损失；不得输入 h、按 forced 行号查目标，或藏进新增 Cell 的输出表。

相同函数在 forced 与自由状态上可计算，不代表 \(z_t^*=h_\eta(\mathcal F_t^*)\) 与 \(z_t=h_\eta(\mathcal F_t)\) 相等。依赖另一 Cell 时，要固定其真实模型、schema、来源、输入快照和先后顺序，不能借尚未执行的同一步输出形成未声明的环。旧开发样本即使只用于协变量变换，也不会变成独立验证集。

## 3. 新增 Z 的精确投影恒等式

设 \(X\in\mathbb R^{n\times p},Z\in\mathbb R^{n\times q},Y\in\mathbb R^{n\times a}\)，固定非负对角 W，令
$$
A=W^{1/2}X,\ B=W^{1/2}Z,\ C=W^{1/2}Y,\quad
R=(I-P_A)C,\ B_\perp=(I-P_A)B,
$$
其中 \(P_A=AA^\dagger\)。零权重行不参与该目标。每列 B 分解为 \(P_AB+B_\perp\)，且后者与 col(A) 正交，故
$$
{\rm col}[A,B]={\rm col}(A)\mathbin{\oplus}{\rm col}(B_\perp),
\qquad P_{[A,B]}=P_A+P_{B_\perp}.
$$
由正交分解得到
$$
\boxed{\min_\Theta\|W^{1/2}(Y-X\Theta)\|_F^2
-\min_{\Theta,\Gamma}\|W^{1/2}(Y-X\Theta-Z\Gamma)\|_F^2
=\|P_{B_\perp}R\|_F^2.}
$$
不要求满列秩；严格改善当且仅当 \(B_\perp^TR\ne0\)。若 \(B_\perp=0\)，没有扩大该设计上的函数空间。浮点秩阈值不能单独证明严格正改善。

原见证也可复用：若 \(X^Tu=0,u^TZ=0\)，则
$$
u^T(y-X\theta-Z\gamma)=u^Ty
$$
保持原下界。\(u^TZ\ne0\) 仅说明该见证不再直接给出同一下界，不证明所有残差消失。

更直接的充分比较：在相同设计、同一损失尺度上，给出新增空间的具体系数，并精确计算其残差上界 \(U_{\rm new}\)。若 \(U_{\rm new}<L_{\rm old}\)，便严格胜过所有旧八维权重。若新系数也满足实际约束，该受限线性模型得到同一结论；仍不证明自由前向/CE 改善。

完全相同的输入也可能对应冲突目标，此时任何仅依赖这些观察的确定性非线性基都不能消除组内误差。严格分组、完整证明和状态信息边界见 [可观测混叠补充](OBSERVABLE_ALIASING_ADDENDUM_20261221_ZH.md)；配套协议将其作为新增特征之前的固定检查。

## 4. 原始 anchor 固定、正则只加一次的 Schur 解

固定原始 \(\Theta_0\)，新增坐标 anchor 为零；W、尺度和正则矩阵不随部署代数改变。考虑
$$
J(\Theta,\Gamma)=\|W^{1/2}(Y-X\Theta-Z\Gamma)\|_F^2
+\operatorname{tr}[(\Theta-\Theta_0)^T\Lambda_x(\Theta-\Theta_0)]
+\operatorname{tr}(\Gamma^T\Lambda_z\Gamma),
$$
其中 \(\Lambda_x,\Lambda_z\succ0\)。标量 λ 是新合同明确规定后的特例，不能自行给旧合同增加另一个 λ。

记
$$
H=X^TWX+\Lambda_x,\ K=X^TWZ,\ D=Z^TWZ+\Lambda_z,\quad
b=X^TWY+\Lambda_x\Theta_0,\ d=Z^TWY.
$$
旧解 \(\Theta_b=H^{-1}b\)。联合正则矩阵正定，因为对非零 \((v,w)\)，
$$
\|W^{1/2}(Xv+Zw)\|_2^2+v^T\Lambda_xv+w^T\Lambda_zw>0.
$$
因此 \(S=D-K^TH^{-1}K\succ0\)。第一块法方程给出
\(\Theta=\Theta_b-H^{-1}K\Gamma\)。代入第二块，令 \(r=d-K^T\Theta_b\)，有
$$
\boxed{\Gamma_*=S^{-1}r,\qquad \Theta_*=\Theta_b-H^{-1}K\Gamma_*.}
$$
实现应以 Cholesky/三角求解替代显式求逆。固定 \(\Gamma\) 消去 \(\Theta\) 后，
$$
J(\Theta_b-H^{-1}K\Gamma,\Gamma)
=J(\Theta_b,0)-2\operatorname{tr}(\Gamma^Tr)
+\operatorname{tr}(\Gamma^TS\Gamma).
$$
配方给出
$$
\boxed{J(\Theta_b,0)-J(\Theta_*,\Gamma_*)
=\operatorname{tr}(r^TS^{-1}r)\ge0.}
$$
这比较声明的正则目标，不是未正则残差或当前实际部署模型的任务收益。部署模型可能不是该数据集合上的 \(\Theta_b\)，其身份和损失须另存。

### 重复特征造成的假容量改善

手算例：X=[1]、y=1、anchor=0、两正则系数为 1，新增 Z=X。旧解 1/2、目标 1/2；新两个系数各 1/3、目标 1/3。函数空间未变，只是重复坐标分担了惩罚。因此应同时报告投影创新、未正则残差和正则目标，不把后者单独称为容量收益。

若从训练协变量学习残差化矩阵，应把它计为预处理产物并固定到 feature profile，不能称免费无参数变换。候选协议使用事前固定的原生状态二次项。

### 数据合并与单次正则

去重合法成员集合 \(\mathcal I=\cup_b\mathcal I_b\) 只合并纯数据统计：
$$
G_{xx}=\sum_{\mathcal I}w_ix_ix_i^T,\quad
G_{xz}=\sum_{\mathcal I}w_ix_iz_i^T,\quad
G_{zz}=\sum_{\mathcal I}w_iz_iz_i^T,
$$
以及 RHS；之后才加一次 \(\Lambda_x,\Lambda_z,\Lambda_x\Theta_0\)。每批加 prior 再合并会重复正则；把当前 g3/g4 权重替换 g1 则改变目标。bias 按合同只加一次。研究 X 常数列在首位，现有 head fitter 的 bias 列在末位，不能混称相同 wire schema。

## 5. 旧统计不能补造新交叉矩

仅有旧 \(X^TWX,X^TWY\) 或旧参数，不能一般恢复 \(X^TWZ,Z^TWZ,Z^TWY\)。P15 需要三阶/四阶、与 Call/Risk/目标的交叉量，或真实授权行重编译。

手算例：旧列 (1,x)、y=0，四个 x 分别为
$$
(-1/2,1/2,0,0)\quad\text{或}\quad(-3/10,3/10,-2/5,2/5).
$$
两组 n、\(\sum x\)、\(\sum x^2\)、旧 RHS 相同；新增 \(z=x^2\) 的 \(\sum z^2\) 却分别为 \(1/8\)、\(337/5000\)。旧矩无法决定新 Gram。

生产需按原 Decision/member 身份重新取得仍合法的行或足够的已授权高阶统计，保留闭包、去重、冲突和撤回。若新特征依赖未保存上下文或另一 Cell 输出，应明确缺失，不能用 y、参数 hash、同 sample_count 或 manifest 声明代替。

## 6. 保护旧任务的可行性与代价

有限保护集可要求
$$
E\eta=F,\qquad \eta=\begin{bmatrix}\Theta\\\Gamma\end{bmatrix},
$$
例如 \(E=[X_{\rm old},Z_{\rm old}]\)，F 来自绑定到真实旧模型/快照的输出。零新增系数嵌入必须实际保持旧计算、尺度、状态顺序与约束，才使旧模型成为可行点。

暂不含不等式，令完整正则法方程矩阵为 Q（即 J 的二次项矩阵；实际 Hessian 为 2Q）、无约束解 \(\eta_*\)、\(R=F-E\eta_*\)。等式可行时，
$$
\eta_c=\eta_*+Q^{-1}E^T(EQ^{-1}E^T)^\dagger R,
$$
$$
J(\eta_c)-J(\eta_*)=
\operatorname{tr}[R^T(EQ^{-1}E^T)^\dagger R].
$$
证明：设修正 h，需最小化 \(\operatorname{tr}(h^TQh)\) 且 Eh=R；以 \(v=Q^{1/2}h\) 转为最小范数线性约束问题，即得投影解。伪逆允许冗余约束，不允许不相容的 F。

若旧空间最优点也满足保护约束，新增自由收益减去保护代价，才是保护后收益。若 F 来自另一个真实部署点，则直接与该点完整目标比较。gain floor、参数范围或灵敏度上限等不等式需要显式 QP/active-set；不能截断无约束结果后沿用闭式最优值。

有限集输出相等不代表全部旧任务。实际部署还需预定独立旧任务退化预算、新任务收益、来源撤回及失败关闭。阈值、置信水平、候选数与停止规则不能事后选择；原开发 32 例不能兼作独立确认集。

## 7. 首个候选：P15 边界二次项

从当前旧状态可读取的五个 normalized boundary 取
$$
s=(s_{\rm self},s_0,s_1,s_2,s_3),\quad
\bar s_i=\min(1,\max(-1,s_i)),\quad
z_{ij}=\bar s_i\bar s_j,\ 1\le i\le j\le5.
$$
按字典序固定 15 项。clipping 只定义新增特征，不修改旧 X，必须记录次数；不假定 native 浮点归一化严格落在实数区间。构造不读取 drive、标签、未来边界、样本编号或拟合残差。排除常数乘旧列的确定重复，也不在首个协议加入 Call/Risk 的额外非线性变换。

实数下 \(|z_{ij}|\le1\)，且
$$
\|z(s)-z(s')\|_\infty\le2\|s-s'\|_\infty,
$$
因为 clipping 为 1-Lipschitz，\(|ab-a'b'|\le|a-a'||b|+|a'||b-b'|\)。新增 drive 的灵敏度可达 \(2\|\gamma\|_1\) 倍 normalized-state 误差；换成 boundary 坐标再乘 \(2/{\rm SPAN}\)。有界特征并不保证闭环收缩，浮点乘加还需独立误差分析。

每个 upper Cell 将有 23 个有效系数，合计 92；比旧布局多 60 个参数，产生 226 参数的新研究 profile。现有 Network 固定 166 个数，coordinates::install 只编辑旧 32 个位置，不能装入这些新参数。未来 BP 比较必须共享新模型、可训练域和总预算；旧 upper32 BP 与新 92 参数方法的差异不能归因于训练算法。

已有 Cell 输出也可作 Z，但需真实输出接口、模型 pin、时刻对齐、来源与成本。如果输出只是旧 X 的线性组合，没有新增容量；如果额外调用 Cell，其 compute/Memory/网络/排队成本不能记为零。P15 直接依赖已保存的可观测状态，适合首个有界诊断；现阶段没有假造另一 Cell 输出作部署证据。

## 8. 同 schema g4 与新授权域

真实 g4 工厂从 RegisteredRidgeReadoutOwnerV1 持有的已采用 g3 出发，检查版本、native scope、no pending、实际模型和同 Memory 组合，并前后复验来源。FixedAnchorRidgeTargetV3 固定 successor=4，但不签发新 grant；继承 original parent binding 中的 g1 objective、λ、有序 schema/action mask、真实 g3 与成员域。[g4 target](inputs/production/shared_ridge_readout_g4_target_v3.rs)、[parent binding](inputs/production/shared_ridge_descendant_target_v2.rs)。

同 schema 下更新 g4 系数与新增 P15/另一 Cell 输出是不同操作。新增结构至少需要：

1. 新 Cell/模型 profile、有序 feature schema、encoder、归一化、数值格式、可训练 mask 与真实运行定义。
2. 对此目标/用途真实签发的授权与原始关系复验。旧 R4/g4 scope 不能靠换字符串、增长维度或复制 manifest 延伸。
3. 旧新来源完整闭包、每个成员一次贡献、真实旧行重编译与撤回；依赖另一 Cell 时还需其真实模型来源。
4. 新 native owner/slot 注册、资源和采用规则。数值 candidate、artifact publication、冷读或目标描述均不等于采用。

本轮读取的源码没有能把 P15 新研究模型装进现有同 schema readout 的生产 adapter。本稿不放宽 guard，不生成 grant，不修改 R4 来源，也不声称新 Cell 已采用。HIA 可以表达 feature/消息合同和资源声明，不能自动证明语义授权、全域可实现性或收益。

## 9. 决策条件与当前状态

新 Cell 的决定应分别满足可计算 Z、固定设计容量改善、旧任务保护、实际资源预算、独立自由前向/任务收益和生产采用条件。可按预先定价计算
\(C=c_t\Delta t+c_m\Delta{\rm bytes}+c_n\Delta{\rm network}\)，收益下置信界须超过成本与预定裕量；单位与阈值不能事后挑选。

配套协议只提出 P15 保存设计诊断，尚未形成执行脚本，也未运行特征构造、回归、native 模型或新验证。它保留四个 Cell 的全部解和失败，把独立 runtime/旧任务验证列为未闭合项，不把保存设计改善说成自由前向、CE 或 foundation model 成功。

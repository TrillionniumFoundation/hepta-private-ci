# 完整根层风险梯度与共享 64 维图像偏置方向

SOURCE ONLY；未导入模型、读取 NPZ 数组、拟合、forward、backward 或执行新数值资格。
固定原模型 model.py 为 a03e34fd752d09268cf530a80f60b82b0b8708f0c124023fa389468254cd8891。
原 bias 实验、全部拒绝结果与其平均条件 CE 合同保持原样；本稿明确区分根层联合 CE。

## G1. 两种风险汇总及完整导数

公开输入 i 的固定权重 w_i≥0、Σw_i=1；h 是完整离散历史，合法菜单和支持在所讨论邻域固定。
P_i(h;b)>0 是连续实数参考中的完整物理概率，R_i(h;b)=G_i(h;b)−κ C_h。
b∈R^64 是唯一可更新参数；η>0、κ、输入权重、目标和每条历史费用 C_h 均固定。
先假定 P、R 二次连续可微；有限历史数使求和与微分可交换。固定零概率非法历史从支持中删除。
M_i=Σ_h P_i(h;b) exp(−ηR_i(h;b))，C_i=−log M_i/η，Q_i(h)=P_i(h)e^{−ηR_i(h)}/M_i。
令 S_i(h)=∇_b log P_i(h)，a_i(h)=∇_b R_i(h)−S_i(h)/η。
直接微分 M_i 得 ∇C_i=E_{Q_i} a_i。
平均条件目标 Cbar=Σ_i w_i C_i 的梯度为 Σ_i w_i E_{Q_i}a_i。
联合输入/路径根层目标 J=−log(Σ_i w_i M_i)/η 的梯度为 E_Q a，
其中 Q(i,h)=w_i P_i(h)e^{−ηR_i(h)}/Σ_j w_j M_j。
等价输入权重为 wtilde_i=w_i M_i/Σ_j w_j M_j；一般不能以 w_i 代替 wtilde_i。
输入分布若也依赖 b，联合 score 还须加入 ∇log w_i；本子问题明确冻结 w。

固定均匀 n 输入时，可逐输入计算 m_i=M_i、dm_i、q_i=ΣP_iG_i、dq_i、e_i=ΣP_iE_i、de_i，
随后 g_J=−Σ_i dm_i/(ηΣ_i m_i)，g_Q=Σ_i dq_i/n，g_D=−Σ_i de_i/n（D=−平均像素误差）。
这三个梯度可从每个输入的一次完整前向图取得，分别作三个 VJP；无需为重新加权再运行一次 forward。
把返回 F64 字值转 Fraction 后重加，仅使这些已返回数的后处理精确，不证明它们等于精确实数导数。

## G2. 固定模型的真实依赖链

目标参数严格为 theta.image_refiner__2__bias；其他 generator、encoder、actor alpha/beta、mean/scale 均冻结。
原模块是 Linear(90,32)→tanh→Linear(32,64)，其输出加初始 image logits 后用 sigmoid。
因此每个固定上下文的图像是 y_j(b)=sigmoid(k_j+b_j)，不是把 bias 直接当线性像素位移。
根 h、text0/image0、初始 p0、T 文本 pt、根 actor 和 post-T actor 均与 b 无关。
I/TI 每条历史至多调用一次 image_refiner；I 的 y 进入 post-I actor 特征，也进入 IT text_refiner 的 context。
TI 的 y 进入终端图像；对应 T 后 actor 在 image refinement 之前决定，其概率与 b 无关。
在完整 320 历史的标签下：
- STOP/T：P 和终端 G 均与 b 无关。
- TI：P 与 b 无关，图像及相应 G 随 b 改变。
- I：后续 STOP 的 actor 概率与终端图像均随 b 改变。
- IT：post-I 的 T 概率、最终文本 pit 以及终端图像均随 b 改变。
固定标签只在终端 G/E 中使用，不能进入 live actor、context、合法菜单或转移核。

model.features 的 top/gap 使用给定 probabilities；根/post-I 是冻结 p0，post-T 是冻结 pt。
故在本 64bias 子族，这些 sort/max 的输入不依赖 b，不产生需要穿越的切换面。
这里使用 stochastic softmax、固定合法零槽，禁止 greedy argmax；所有连续参考的有效 softmax 权重严格正。
所以这个特定子族具有全域光滑实数扩展。若改 encoder、text/actor 参数或启用 greedy，此论证失效，须重新处理分段面。
一般全模型导数还包含 encoder→h、p0、pt、各 actor、所有上下文及形成/driver 参数链，本稿没有省略它们后冒称已闭合。

## G3. 源码对应的 score 与质量梯度

post-I 合法动作只有 S/T。令 r=sigmoid(ℓ)，ℓ=logit_T−logit_S。
其 score 为 (1_{a=T}−r)∇ℓ；IT 文本 score 为 ∇z_j−Σ_k pit_k∇z_k。
完整历史 S 是所经过节点的 score 之和；I 只有第一项，IT 两项均有，TI/STOP/T 为零。
actor 系数冻结不代表 actor 概率冻结；detach image_i、post-I feature 或 pit 都会丢失真实项。
每条历史费用固定只给 ∂R=∂G，并不使费用对期望/CE 的导数消失；费用仍通过倾斜权重和 S 影响导数。
反例：两叶 R=(0,−1)，坏叶概率 sigmoid(b)，η=1，b=0。
真导数为 −(e−1)/(2(1+e))<0，而只取 pathwise ∂R 得 0；纯费用差即可触发此漏项。
平均质量 Qbar=Σw_i E_{P_i}G_i 的梯度为 Σw_i E_{P_i}[∇G_i+G_i S_i]。
像素误差同理；将其下降写成 D=−Ebar，不得漏掉路由导致的图像使用频率变化。
目标错误 token 的 ∂G 可为 0，但并非整条历史的风险/费用 score 贡献为 0。

## G4. Hessian 恒等式与可检验充分条件

对联合 Q，有 ∂log Q=−η(a−E_Qa)，故
H_J=E_Q[H_R−H_logP/η]−η Cov_Q(a)。
若整段统一满足 ||∇R||≤B_R、||H_R||≤L_R、||S||≤B_S、||H_logP||≤L_S，
则 H_J≽−L_J I，其中 L_J=L_R+L_S/η+η(B_R+B_S/η)^2。
固定输入均值 Cbar 也可对每个 C_i 求同类界再加权；不是从不同目标的 Hessian 偷换。
若保存 ghat 的逐坐标确定误差 ≤epsilon_j，实际储存位移 s 的连续参考增益下界为
ghat·s−Σ_j epsilon_j|s_j|−L_J||s||²/2。
任何 epsilon 未证明就必须为 null，不可用有限差分接近或 Float backward 直接填 0。
实际 F64/P*/q+ 端点若不是该连续参考，还须另扣两端目标误差；新原型采用直接端点评价，不继承旧 scalar-c 下界。

## G5. 此 64bias 子族的显式宽曲率界

以下全为冻结系数的实数公式，不是已执行的数值界；||·|| 为欧氏向量/算子范数。
sigmoid'≤1/4，|sigmoid''|≤1/10；|tanh'|≤1，|tanh''|≤4/5。
给定目标 t_j∈[0,1]，a_j=(1+3t_j)/Σ_k(1+3t_k)，像素误差 E=Σ_j a_j(y_j−t_j)^2。
有 ||∇E||≤1/2、||H_E||≤13/40；G=正确 token 指示量×(1−E) 与 R 的导数满足同界。
证明：梯度第 j 项为 2a_j(y_j−t_j)y'_j；Hessian 对角项为 2a_j[(y'_j)^2+(y_j−t_j)y''_j]。
用 Σa_j=1、a_j≤1、|y−t|≤1 即得上述有理宽界。

图像在 context 的列为 26..89（零基）；actor 同一特征列。
令 v_j=(alpha[26+j,T]−alpha[26+j,S])/scale[26+j]，
B_a=||v||_1/4，H_a=||v||_infinity/10；则 post-I log-probability 的一/二阶界为 B_a、H_a+B_a²/4。
令 A=text_refiner.0.weight[:,26:90]，W=text_refiner.2.weight，a_r=||A_r||_1。
IT 每个文本 logit 的导数界可取
B_z=max_k Σ_r |W_kr|a_r/4，
L_z=max_k Σ_r |W_kr|[(4/5)(a_r/4)^2+||A_r||_infinity/10]。
证明来自 tanh(Ay+const) 的完整二阶链式法则；不能删掉 sigmoid 的二阶项。
log-softmax 的梯度界为 2B_z，Hessian 界为 2L_z+B_z²（协方差算子≤B_z²I）。
因此全历史可取 B_S=B_a+2B_z，L_S=H_a+B_a²/4+2L_z+B_z²。
代入 G4 得 L_J=13/40+L_S/η+η(1/2+B_S/η)^2，所有系数可由固定二进制权重转 Fraction 计算，无外部 solver。

对期望 G 或 E，利用 ΣP=1，H=E_P[H_f+S∇f^T+∇f S^T+(f−1/2)(H_logP+SS^T)]。
于是 ||H||≤L_f+2B_SB_f+(L_S+B_S²)/2，可统一取 L_Q=L_D=13/40+B_S+(L_S+B_S²)/2。
这只是连续参考的可用全域界，不解决实际梯度数值误差，也不保证某一次固定步通过硬端点门。

## G6. 三目标共同方向的有限几何

令三个精确计算向量为 g1=gJ、g2=gQ、g3=gD。固定所有单位，不按结果重新归一化。
取 h 为 conv{g1,g2,g3} 中欧氏范数最小的点。
投影最优性给 (gi−h)·h≥0，故每个 gi·h≥||h||²。
h≠0 时，它是三个计算目标的一阶共同上升方向；h=0 时不存在使三个 gi·d 都严格正的方向。
后一个结论：若 h=0，取表示 0 的凸组合即可反证；若 h≠0，上式已给共同方向。
计算只需三个顶点、三条闭边和一个三角内部候选；内点解 2×2 Gram，重心坐标均≥0且和≤1。
Gram 奇异的重复/共线情形由边与顶点覆盖，不可用任意小 ridge 修改几何问题。
多个表示可能相同，但最小范数向量唯一；候选数值相等时按预定字典序保存见证。
若真梯度就是 gi，且整段有共同曲率界 L=max(L_J,L_Q,L_D)，任意 0<t<2/L 给三目标真增益≥(t−Lt²/2)||h||²。
L=0 时任意可行 t>0 有线性下界；上式仍要求同一合法段及真梯度。
实际实现的 gi 来自 F64 backward，几何仅对这些返回字值精确；未证明误差不能据此断言真三目标改善。

## G7. 单候选与拒绝边界

薄原型使用固定 s_target=min(1,(1/16)/||h||_infinity)h（h=0 返回 NULL），每 seed 仅一个共享候选。
该尺度没有消费 G5 的 L，故不是上述充分改进定理的自动实例；其正确性由真实端点验收承担。
实际 F64 b_new−b_old 必须重新读取，验证每坐标≤1/16并保存；必要时只按冻结舍入规则朝旧值一步 nextafter。
重新保存每个 gi·s；不能把理想 t h 的几何等式当作实际储存位移的逐位事实。
不进行 line search、重抽 seed、放宽阈值或用较好目标替代失败主门。
例如 gJ=1、gQ=−1 时，任何非零方向都不能同时严格改善；拒绝/NULL 是完整合法结果。
旧三次替代拟合的全部负 CE/质量/像素结果仍独立保留，不因新 root 指标或新方向重新标注成功。

## G8. 连续参考、P* 与 q+ 的边界

连续参考用精确实数运算解释固定权重的 softmax/sigmoid/tanh；所求导数属于这个函数。
P* 是实际程序返回二进制概率字值再精确归一化的有限核；q+ 是正支持整数格点规则。
q+ counts 对参数一般分段跳变，不存在这里假设的普通全域导数；P* 的机器舍入也不能忽略。
实际端点可完整枚举 320 个历史，以整数/Q^4 验证总质量并用固定 160-bit 区间求 CE。
硬门是联合根层 CE 增益下端>0、平均质量差≥0、平均像素误差差≤0，以及来源/完成/预算/恢复门。
该新 root 目标与旧平均条件 CE 不同；两者都必须报告，不能把仅 root 改善称作旧目标改善。
若要证明原平均条件目标也改善，必须另证或另加其门；不能只依赖三向量几何。
本稿不声称全模型、一般 NDU、未曝光测试域或四模态的改善/收敛。

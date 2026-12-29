# 固定生成输出的激活集合与 NDU 组合：全局选择门及成本前沿

状态：SOURCE_ONLY 数学与实施设计。没有新增模型、数据归约、优化、NDU 求根或 H；已完成视频 28-forward 菜单、训练 γ 和负验证结果保持。

## 1. 决策对象与输出几何

同一输出坐标上的固定生成器，可以联合选择完整激活集合与输出组合。本稿适用于同一视频任务上的 COPY/HCSN/MLP 候选。文本 token、波形和图像像素没有这样的共同可加坐标；跨模态控制仍需各自任务质量、共享预算与完整联合 law。

对预先指定的训练 capture e，固定目标 \(t_e\)、COPY \(a_e\)、完整 rollout \(b_{e,i}\)，所有坐标在 \([0,1]\)。固定原归一化像素/窗口权重，定义
\[
d_{e,i}=b_{e,i}-a_e,\quad
B_{e,i}=\langle a_e-t_e,d_{e,i}\rangle,\quad
(G_e)_{ij}=\langle d_{e,i},d_{e,j}\rangle .
\tag{1}
\]
完整 Gram 矩阵 \(G_e\succeq0\) 保留候选交叉项。取
\[
Q=\{w\ge0:\mathbf1^\top w\le1\},\qquad
p_e(w)=a_e+\sum_iw_i d_{e,i}.
\tag{2}
\]
COPY 的权重为 \(1-\mathbf1^\top w\)。凸组合仍在像素域内，无需新增 clamp，并有
\[
L_e(w)=L_{0,e}+2B_e^\top w+w^\top G_e w,\qquad
Y_e(w)=-L_e(w)\in[-1,0].
\tag{3}
\]
候选必须在混合前完整固定。若 w 改变 feedback、采样、rollout 长度或 decoder 内部状态，b 本身依赖 w，式 (3) 不再是该新模型的精确目标。

原重叠窗口权重保持，窗口不视为独立样本。capture 平均后施加非线性风险，与逐窗口风险是两个目标；下文只讨论明确声明的 capture-level law。

## 2. 风险合成及独立曲率下界

固定 \(p_e>0,\sum_ep_e=1,h>0,0\le\beta<1\)，定义
\[
P=\operatorname{diag}(p)-pp^\top,\quad
m=p^\top Y,\quad v=Y^\top PY,\quad s=\sqrt{1+v/h},
\quad F_h(Y)=m-h\beta(s-1).
\tag{4}
\]
直接求导：
\[
a_e(Y)=\partial_{Y_e}F_h
=p_e[1-\beta(Y_e-m)/s]\ge(1-\beta)p_e>0,
\tag{5}
\]
\[
D^2_YF_h=-\beta P/s+\beta(PY)(PY)^\top/(h s^3)\preceq0.
\tag{6}
\]
式 (5) 用 \(Y_e-m\le1,s\ge1\)。由
\((q^\top PY)^2\le(q^\top Pq)(Y^\top PY)\)，式 (6) 的二次型不大于
\(-\beta q^\top Pq/s^3\)。

令 \(\Phi(w)=F_h(Y(w))\)，\(J_Y\) 为 atom 对 w 的 Jacobian。于是
\[
\nabla\Phi=-2\sum_ea_e(B_e+G_ew),
\tag{7}
\]
\[
D^2\Phi=-2\sum_ea_eG_e+J_Y^\top D^2_YF_hJ_Y
\preceq-2(1-\beta)\overline G,\qquad
\overline G=\sum_ep_eG_e.
\tag{8}
\]
所以整个 simplex 上凹。对激活 face S，若有效坐标矩阵
\(\overline G_{SS}\succeq m_{G,S}I\) 且 \(m_{G,S}>0\)，可取
\[
-D^2_{w_S}\Phi\succeq2\mu_SI,\qquad
\mu_S=(1-\beta)m_{G,S}.
\tag{9}
\]
这是新模型的常数，不能借 shared encoder 或 HJB jet 的常数。Gram 奇异仍有凹性和价值 gap，唯一性/距离另证。

正边际须在全域成立。例如等概率双 atom、\(h=1,\beta=3\)，
\(Y_1(w)=-w^2,Y_2(w)=-1\)。在 w=0：
\[
a_1=\tfrac12(1-3/\sqrt5)<0,\qquad \Phi''(0)=-2a_1>0.
\tag{10}
\]
风险映射自身凹，合成却局部凸。因此某个点的正边际不能替代全域条件。

## 3. 完整激活费用与有限枚举

显式选择 \(z\in\{0,1\}^k\)，表示实际激活的模型，定义闭 face
\[
Q_z=\{w\in Q:w_i=0\text{ whenever }z_i=0\}.
\tag{11}
\]
\(c(z)\) 是完整费用，按明确位置包含输入、encoder、controller、生成与输出。若 \(z_i=1,w_i=0\)，已激活模型仍付费；若 \(w_i>0\)，必须 \(z_i=1\)。不能把模型费用乘小的组合权重来声称省算。

固定同一个
\[
H_h(V)=(1+h\rho)V+h\lambda\log\cosh V,\qquad
\rho>\lambda\ge0,\quad H'_h\ge d_H:=1+h(\rho-\lambda)>0.
\tag{12}
\]
因此
\[
\max_{z,w\in Q_z}H_h^{-1}(\Phi(w)-c(z))
=H_h^{-1}\!\left(\max_z(q_z-c(z))\right),\qquad
q_z=\max_{w\in Q_z}\Phi(w).
\tag{13}
\]
每个 face 非空紧且目标连续，内层取到；有限外层也取到。此结论不要求费用随激活集合单调。

只有额外证明移除未使用模型不增加完整费用，才可把最优 z 缩为 w 的正支持。共享 encoder、缓存与并行时延按真实实现计费，不能从数学组合自动扣费。

两个候选只有四个集合：COPY、HCSN、MLP、HCSN+MLP。一般 k 的直接枚举是 \(2^k\)，不适合无条件宣称大候选池高效。

共同 H 使动作排序无需逐动作求 NDU 根；报告完整数值仍需计算或包围其逆。若动作持续时间、driver、law 或费用位置不同，必须分别评价完整 backup，不能用式 (13) 相消。

## 4. 每个 face 的完整支持 gap

对真实可行 \(\widehat w_z\)，取 \(g=\nabla\Phi(\widehat w_z)\)。凹性给
\[
0\le q_z-\Phi(\widehat w_z)\le
\Gamma_z:=\max_{v\in Q_z}g^\top(v-\widehat w_z).
\tag{14}
\]
face 的顶点是 0 及允许的单位向量，故
\[
\Gamma_z=\max(0,\max_{i:z_i=1}g_i)-g^\top\widehat w_z.
\tag{15}
\]
空集合只有 COPY，gap=0。这是完整可行域支持问题，而不是若干搜索方向的最大观察值。

若 \(\|\widehat g-g\|\le e_g\)，可用
\[
\Gamma_z\le
\max_{v\in Q_z}\widehat g^\top(v-\widehat w_z)+D_z e_g,
\qquad D_z\ge\operatorname{diam}Q_z.
\tag{16}
\]
可取 \(D_z\le\sqrt2\)，单坐标 face 可取 1。机器实现须包围最大值、点积与梯度误差，不能拿区间中点冒充真梯度。

在式 (9) 下，强反单调性加最优点的可行一阶条件给
\[
\Gamma_z\ge2\mu_S\|\widehat w_z-w_z^*\|^2.
\tag{17}
\]
无严格正曲率时保留 (14)，不报告此距离或唯一性。

## 5. 全激活菜单的数值接纳门

对每个预声明 face，保存真实可行点以及
\[
L_z\le\Phi(\widehat w_z)\le U_z,\quad
0\le\Gamma_z\le\overline\Gamma_z,\quad
c_z^L\le c(z)\le c_z^U.
\tag{18}
\]
设
\[
B_L=\max_z(L_z-c_z^U),\qquad
B_U=\max_z(U_z+\overline\Gamma_z-c_z^L).
\tag{19}
\]
整个有限菜单的真实最优 RHS \(B^*\) 满足
\[
B_L\le B^*\le B_U.
\tag{20}
\]
逐 face 的可行点给下界，完整支持 gap 给上界，再取有限最大值即得。必须枚举完整声明菜单，不能只求一个候选就声称全局最优。

实际选定已保存点 \((\widehat z,\widehat w)\) 后：
\[
0\le V^*-V(\widehat z,\widehat w)
\le\frac{B_U-(L_{\widehat z}-c_{\widehat z}^U)}{d_H}.
\tag{21}
\]
这是 H 逆的 Lipschitz 界。费用区间须来自同一物理账与单位；未知费用不能填零。

严格优于 COPY 的充分门为
\[
L_{\widehat z}-c_{\widehat z}^U>U_0-c_0^L.
\tag{22}
\]
严格优于其他所有 face 的最优值，可用
\[
L_{\widehat z}-c_{\widehat z}^U>
\max_{z\ne\widehat z}(U_z+\overline\Gamma_z-c_z^L).
\tag{23}
\]
这不将近似点宣称为自身 face 的精确最优；其剩余 gap 仍由 (21) 给出。

## 6. 成本前沿与缺失单位的处理

若已证明完整费用为
\(c(z)=c_{\rm common}+\sum_i\kappa_i z_i,\kappa_i\ge0\)，则比较
\[
q_z-\kappa^\top z\ge q_y-\kappa^\top y
\tag{24}
\]
确定每个 face 的最优费用区域。这是有限半空间与 \(\kappa\ge0\) 的交；双模型最多四个 affine 分支。q 只有区间时分别报告保证区域和未确定区域，不把中线画成精确边界。

这允许先保存固定质量/风险面及完整结构工作，待真实硬件/偏好换算进入再选择。整笔费用不再乘 h；若给的是费率，则先换成 h 倍整笔费用。验证损失不能反向调成本、β 或 h 后仍称训练前冻结策略。

## 7. 训练、推理与信息边界

B、G、L0 使用监督真值，属于离线训练/评价。未知 prompt 的未来真值不能进入线上决策。固定组合应先在训练数据上冻结；自适应组合需要公开历史条件下的预测 law、相应标定及其计算费用。

外层 encoder/generator 更新还需处理候选随参数变化、离散激活切换以及 law/预算/clock 改变的导数。内层凹性不推出神经参数全局凹性。旧 shared-encoder envelope 证明只能用于其相同对象与完整条件。

中间观察触发重新分配时，仍需动态状态、受控条件核、预算演化和 STOP。当前固定单日期经验组合不是动态最优训练方式已经完成的证明。

## 8. 有限后继实施

一个新的双候选入口可以依次：
1. 验证原预测、监督角色、shape、窗口权重与身份，按固定算序构造每 capture 的完整 B/G；
2. 冻结 law、risk/clock、费用接口，求四个 face，保全部可行点与失败；
3. 用独立 outward 评价及闭式支持问题构造 (18)–(23)；
4. 冻结训练选择，再在未参与选择的数据上评价同一策略；线上只用允许的公共输入；
5. 在同一个工作账户内预收费，保原返回和已执行模型成本后发布选择。

同 driver 下可节约不必要的根调用，但 HIA 的既有 scalar leaf 不自动覆盖 Gram 归约、风险包围或四-face 优化。新入口仍须源、数值范围和实际资格。

本稿没有启动上述菜单。视频原训练 γ、28F 账和负验证保持，新 NDU 最优权重与费用前沿均未知。

## 9. 来源与核对

本稿扩展已执行 video_final100_mix_v1 的固定 rollout 二次式，科学源 blob 为 4dd7affedafa71fd7ef8c770123c39abf05d088a。风险定义、同 driver 与费用位置与该目录 THEORY_ZH.md 一致；多方向曲率、激活枚举、全菜单误差门在本文逐步证明。

它与 ndu_hjb_portfolio_control_r345 的连续 Hamiltonian 不同：本稿 Gram 来自固定生成输出，后者矩阵来自物理 drift/diffusion 与价值 jet，常数及实际资格不能替代。

独立窄符号核对确认正边际、2μ 曲率/距离、全菜单区间与共同 H 逆的系数；该核对未执行数据、模型或数值计算，不冒充全文机器资格。

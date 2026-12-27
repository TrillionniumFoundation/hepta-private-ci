# 有理数 margin 损失与 Q24 参数更新

## 动机与固定前件

NDU训练桥已经把同图全局价值差距包围为epsilon_numerical加权动作错误。softplus给出了平滑上界，但实际梯度中的exp/log、累加和写回须另给误差合同。这里给一个可用精确有理算术实现的替代损失。原图、原teacher、lambda、两风险和原selector保持不变；下文是数学与实现合同，尚无新的更新实际。

令theta由四个801维参数块组成，D=3204。原公开phi=(x_L/Q,x_R/Q,c/Q,1)且Q=2^24。温度尺度tau>0、量化裕量delta_s≥0、lambda_s均固定且为有理数。设m_sb=(theta_y−theta_b)·phi_s，定义
\[
h_{sb}(\theta)=\left[\max\{0,1-(m_{sb}-\delta_s)/\tau\}\right]^2.
\]
若实际错误选择蕴含m_sb≤delta_s，则对应h_sb≥1。因此原训练桥可直接改用
\[
J_{\rm sq}=\sum_s\lambda_s\sum_{b\in A_s\setminus\{y_s\}}h_{sb},\quad
V^*_0-V^{\pi_\theta}_0\le\epsilon_{\rm numerical}+J_{\rm sq}.
\]
仍须独立满足原风险约束，不能仅从小loss推出零风险。

## 1. 梯度与光滑性

令v_sb在目标参数块为phi_s、竞争块为−phi_s，其他块为0；r_sb=1−(m_sb−delta_s)/tau。则
\[
\nabla h_{sb}=-\frac{2}{\tau}\max(0,r_{sb})v_{sb}.
\]
平方正部函数在0点一阶可微，梯度连续；其导数Lipschitz常数为2。故
\[
L_{h_{sb}}\le\frac{2\|v_{sb}\|^2}{\tau^2}
=\frac{4\|\phi_s\|^2}{\tau^2},\quad
L_{f_s}\le\frac{4k_s\|\phi_s\|^2}{\tau^2}.
\]
该函数是凸C^1，二阶导在边界不连续不妨碍上述梯度Lipschitz界。固定有理参数、输入与tau时，loss和完整梯度都仅用有理四则运算、比较和max，不需要exp/log或数值微分。

若对每个合法动作维持|z_a|≤1/16−E_s/Q，且delta_s=2E_s/Q，则m_sb≥−1/8+delta_s，故0≤max(0,r_sb)≤1+1/(8tau)。又||phi||²≤801，sqrt(2*801)<41，因此
\[
\|\nabla f_s\|\le
\frac{82k_s}{\tau}\left(1+\frac1{8\tau}\right)
\]
是可用有理数表示的保守支持界；光滑界可取4k_s*801/tau²。更紧界可以使用原逐行特征，但必须覆盖同一允许参数域。

## 2. 参数始终保存在 Q24 网格

让实际theta的全部3204个系数属于(1/Q)Z。原master F64可精确表示这些有限范围的二进制分数，原exporter再量化回Q24不引入系数误差。在原side无截断、control bias留在第三次RNE内部时，只剩三个RNE各半tick，故
\[
|S_a-Qz_a|\le3/2 .
\]
这里S_a是最终正公共比例256·64之前的Q24分数；critic_scores完整返回值还乘该比例。比例不改变选择，但完整返回值不能直接代入上述3/2 tick界。

在该参数网格上，可固定E_s=3/2、delta_s=3/Q；这是有实际结构依据的量化裕量，不是随theta变化的经验残差。要求所有合法动作|Qz_a|≤Q/16−3/2时，仍有错误选择蕴含某合法margin≤3/Q。

该更紧指示上界只对实际Q24网格参数成立。理想未舍入中间参数可能不在网格上；loss作为仿射参数的平滑实函数仍可定义并分析，但不能把中间点本身冒称已经部署的Q24控制器。

## 3. 一次真实舍入更新的下降界

条件于当前theta和独立pilot，固定n、组采样q、组内law及eta，并使用条件独立的新batch。令Ybar是完整whole-theta重要性梯度平均，||Ybar||≤B。理想更新为theta−eta Ybar；真实更新为逐坐标原RNE：
\[
\widehat\theta'=\frac{\mathrm{RNE}(Q(\theta-\eta\overline Y))}{Q}
=\theta-\eta\overline Y+e .
\]
分数和RNE可以全用整数比较实现。因此每坐标|e_j|≤1/(2Q)，
\[
\|e\|\le\frac{\sqrt{3204}}{2Q}<\rho:=\frac{57}{2Q}.
\]
也可从实际e取得更紧有理平方范数上界。eta=0且theta已在网格上时e=0，不能把通用非零rho当成实际扰动。

令F=J_sq/Lambda，Lambda>0，采用已审校准合同中的m_lo、m_hi、A_i与L_F，理想下降下界为
\[
\Delta_{\rm lo}=\eta m_{\rm lo}
-\frac{L_F\eta^2}{2n}\left(\sum_iA_i/q_i+(n-1)m_{\rm hi}\right).
\]
以任一明确的有理R_g≥sqrt(m_hi)替代平方根，可给
\[
\Delta_{\rm grid}=\Delta_{\rm lo}
-(R_g+L_F\eta B)\rho-\frac{L_F\rho^2}{2}
\le E[F(\theta)-F(\widehat\theta')\mid pilot].
\]
证明：先对理想更新用原smoothness二阶矩界，再对误差e使用L_F光滑性，梯度范数不超过R_g+L_F eta B。柯西不等式与||e||≤rho即可，e与batch相关不影响这个一致上界。若eta=0，用实际e=0得到下降下界0。

几何安全距离也须使用eta B+rho。边界处无正安全步长保证；若要加入投影，应使用投影更新的新证明，不能把其差异隐藏在原RNE误差中。

完整成本仍是c_i=bar c_i+k0/n，包含本轮pilot、求解、导出和固定调度上界。只有真实成本>0且Delta_grid≥0时，才可用成本上界分母给每成本下降下界。这里的比值是条件期望下降除以条件期望成本（或其已证明上界）；不是一般的E[随机下降/随机成本]。原profiled求解器优化的是Delta_lo，因此加入网格修正后的最优q/eta未自动由它给出；可以先把其候选在这个更严界下核验，或另推包含eta B项的新优化目标。不能只更换最终报告字段就声称原求解器已经优化Delta_grid。

## 4. 作用与下一实现出口

该损失提供一个可精确核算的NDU相关训练目标，修复softplus实际数值入口所需的exp/log误差环节；全局NDU仍由原递归值和原同策略风险决定，不直接等于这个margin目标。

下一实现应冻结tau、原lambda、至多4组/组内law、更新次数、BigInt位数和运算帽。逐次保留原theta、完整样本/概率、梯度平均、RNE前分数、网格误差、目标前后值和原参数几何。范围大的有理数并不免费；完整成本必须把这些运算与审计工作按同一单位记录。

输出参数仍需原8个Reader、控制算序和selector实际核验。严格匹配原策略表的构造器可以成为初始参数；若它已经达到当前有限图上界，则应转向新输入、新law或任务分布的独立验证，而不是把在同一240行上反复下降loss称为模型通用能力提升。

## 5. 网格误差修正的成本份额后继

可以把上一节的误差项直接纳入成本份额目标，前提是B采用由固定采样下限给出的统一界，不随待选q或eta变化。固定n≥1、各c_i>0、A_i≥0、m_hi≥0、L_F≥0、rho≥0、R_g≥sqrt(m_hi)和有限eta_max≥0；t位于继承原固定采样下限的cost-share多面体，参与分母的t_i>0、H>0。这些系数及统一B在本次(t,z)优化中固定；若另选n，应按各固定n分别建立问题。本段不主张n的连续联合凹性。令
\[
r=m_{\rm lo}-L_F B\rho,\quad C_0=R_g\rho+L_F\rho^2/2 .
\]
若r≤0，则这一保守非零更新界处处≤0，已知保持原参数的0改善下界至少同样好；这不证明真实任务不能学习。

r>0时，沿原成本份额变换
\[
H=\sum_i t_i/c_i,\quad q_i=\frac{t_i}{c_iH},\quad z=\eta H,\quad
F(t)=\sum_i A_ic_i/t_i+(n-1)m_{\rm hi}/H
\]
得到精确恒等式
\[
\frac{\Delta_{\rm grid}}{n\sum_iq_ic_i}
=\Psi(t,z)
=\frac r n z-\frac{L_F}{2n^2}z^2F(t)-\frac{C_0}{n}H .
\]
最后一项关于t是仿射函数。因此在原cost-share可行多面体和0≤z≤eta_max H上，Psi仍为凹函数；原二次透视项证明保持有效。

给定t，若L_F F(t)>0，解析最优
\[
z^*(t)=\min\left(\eta_{\max}H,\frac{rn}{L_F F(t)}\right).
\]
若F=0且L_F≥0，则a=r/n>0，最优为z=eta_max H；若L_F=0也按同一线性情形处理。无需对步长做新网格搜索。

设a=r/n、b=L_F/(2n²)、kappa=C_0/n、d_i=1/c_i、B_i=A_ic_i、D=(n-1)m_hi。固定z的梯度为
\[
g_{t_i}=b z^2(B_i/t_i^2+Dd_i/H^2)-\kappa d_i,\qquad
g_z=a-2bzF .
\]
内点profile梯度为g_t；上cap激活时加eta_max d_i g_z，切换处g_z=0。这保留了前一个profile求解器的解析步长结构，只增添明确的线性成本惩罚和有效r；现有源码尚未实现这些新系数。

令M=max_t Psi(t,z*(t))，把已知不更新选项并入后的最优保证是max(0,M)。若有一个当前值v和其有效凹性切平面全局上界u，则整体下界max(0,v)、上界max(0,u)有效。不能把z=0处通用误差公式的负值当成保持参数的真实收益；后者单独有e=0和改善0。

上述优化的是修正后的保守保证，不是真实NDU本身的全局闭式解。新目标和梯度须经独立源码实现、固定例及原实际训练成本核验后才能把该后继标为已实现。

## 来源

本稿是对247b3b2cad5a172a70a0dc5853f7346b456c0f34中NDU训练桥、原量化实现定理及独立审阅所指出F64误差接点的数学补充。实际参数算序仍以english_pair_math.py、english_pair_fit.py、english384_head_export.py的已接受原字为准。新有理梯度、网格更新和成本后继均尚未执行。

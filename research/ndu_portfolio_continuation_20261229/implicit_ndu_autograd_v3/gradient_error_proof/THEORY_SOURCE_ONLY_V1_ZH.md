# 有限 NDU 计算图的一阶误差界

状态：SOURCE ONLY。本稿给出数学误差传播界，未运行算子、求根、模型或训练。它对应已冻结的一阶隐式算子 implicit_ndu.py（6398 B，SHA256 74919dc251b441193f877a6b427ad8e4fbe705b445126327033c7d9b87f52535），不把浮点残差诊断自动解释成严格误差上界。

## 1. 算子与明确的微分对象

固定有限支持、共同 profile 与一个参数点的邻域：
\[
\Delta>0,\quad \rho>\lambda\ge0,\quad \kappa=\rho-\lambda,\quad
0\le\beta M\le1,\quad y_j\in[-M,0],\quad r\in[-R,0],\quad R\le\kappa M.
\]
令 \(p=\operatorname{softmax}(\ell)\)，
\[
m=\sum_jp_jy_j,\quad z_j=y_j-m,\quad v=\sum_jp_jz_j^2,\quad
s=\sqrt{1+v/\Delta},
\]
\[
H(u)=(1+\Delta\rho)u+\Delta\lambda\log\cosh u,\quad
H(U)=m-\beta\Delta(s-1)+\Delta r.
\]
\(H'\ge d:=1+\Delta\kappa>1\)，故逆函数唯一；记 \(C=d^{-1}<1\)。盒不变性和逐坐标单调性由本节条件成立。所有 profile 参数固定，不在本稿中求导。

研究的目标是此精确隐式方程定义的函数及其有限复合图。数值前向可返回近似根 \(\widehat U\)，自定义反向在其上计算隐式导数。此反向不等于对有限次二分的比较分支逐条自动求导；本稿比较的是近似隐式梯度与精确方程梯度。

每个节点的 \(\ell_i(\theta),r_i(\theta)\) 和直接叶值均为可微函数。在本稿的计算图中，它们可以共享同一个参数 \(\theta\)，但不额外依赖尚未列为输入的其他 NDU 节点输出。图的所有 NDU 依赖必须明确列为 continuation 边。比较两张图时，这些直接函数及其 Jacobian 相同；额外的网络前向/反向浮点误差必须另加误差项。固定支持和动作分支，不跨越域拒绝或 hard argmax 切换点。

## 2. 精确局部导数及与支持大小无关的范数

记 \(D=1+\Delta\rho+\Delta\lambda\tanh U\)。直接微分得
\[
 A_j:=\partial_{y_j}U=\frac{p_j(1-\beta z_j/s)}D,\qquad
 L_j:=\partial_{\ell_j}U=\frac{p_j[z_j-\beta(z_j^2-v)/(2s)]}D,\qquad
 T:=\partial_rU=\frac{\Delta}D.
\]
其中 softmax 方向的导数包含概率依赖，\(\sum_jL_j=0\)；它不能在共享参数训练时省去。由 \(|z_j|\le M\)、\(s\ge1\) 和 \(\beta M\le1\)，
\[
 A_j\ge0,\quad \sum_jA_j=D^{-1}\le C,\quad |T|\le C\Delta.
\]

给出一个直接的方差界证明。因为 \(y_j(y_j+M)\le0\)，
\[
v=E(y^2)-m^2\le -Mm-m^2\le M^2/4.
\]
因此 \(E|z|\le M/2\)，且 \(E|z^2-v|\le 2v\le M^2/2\)。定义
\[
L_0=M/2+\beta M^2/4.
\]
则
\[
 \|L\|_1\le C L_0.
\]
这些界不随支持原子数增加。它们不控制产生 logits 或叶值的神经网络 Jacobian；该量在后文作为明确输入界。

## 3. 单节点：残差怎样进入梯度误差

先固定相同的 \(y,p,r\)，只近似根。若 \(\widehat U\in[-M,0]\) 且真实实数残差满足
\[
|H(\widehat U)-[m-\beta\Delta(s-1)+\Delta r]|\le\tau,
\]
由均值定理，
\[
 |\widehat U-U|\le C\tau.
\]
这里的“真实实数残差上界”需要独立可靠的界；计算机返回的一个 float 残差本身不是这种证明。

把 \(D\) 换成 \(\widehat D=H'(\widehat U)\) 得近似隐式导数。由于 \(\tanh\) 是 1-Lipschitz，
\[
|D-\widehat D|\le\Delta\lambda|\widehat U-U|,\qquad
|D^{-1}-\widehat D^{-1}|\le \Delta\lambda C^3\tau.
\]
分子保持完全相同，而 \(A\) 的分子非负且和为1，所以
\[
\|\widehat A-A\|_1\le\Delta\lambda C^3\tau,\quad
\|\widehat L-L\|_1\le L_0\Delta\lambda C^3\tau,\quad
|\widehat T-T|\le\Delta^2\lambda C^3\tau. \tag{1}
\]
当 \(\lambda=0\) 时，此种仅由根近似引入的局部偏导误差为0；这不表示后继值误差、矩计算误差或整个图的梯度误差为0。

## 4. 后继误差进入局部偏导

现在允许 \(\widehat y,y\in[-M,0]^n\)，但同一参数点的 \(p,r\) 仍相同。设
\[
e=\|\widehat y-y\|_\infty,\qquad e_{\rm out}=|\widehat U-U|.
\]
直线段始终留在盒中，且
\[
\|\nabla_y v\|_1=2E|y-m|\le M.
\]
沿线段积分得
\[
|\widehat m-m|\le e,\quad
\|\widehat z-z\|_\infty\le2e,\quad
|\widehat v-v|\le Me,\quad
|\widehat s^{-1}-s^{-1}|\le \frac{Me}{2\Delta}. \tag{2}
\]
最后一项用 \(v\mapsto(1+v/\Delta)^{-1/2}\) 在 \(v\ge0\) 上的导数绝对值不超过 \(1/(2\Delta)\)。

定义两个显式常数
\[
 K_A=\beta\left(2+\frac{M^2}{2\Delta}\right),\qquad
 K_L=2+\frac{\beta}{2}\left(5M+\frac{M^3}{2\Delta}\right).
\]
对 \(A\) 分子的变化，(2) 和 \(|z|\le M\) 给
\[
 \sum_jp_j\beta|\widehat z_j/\widehat s-z_j/s|\le K_A e.
\]
对 \(L\) 分子的变化，先用
\[
 |(\widehat z_j^2-\widehat v)-(z_j^2-v)|\le5Me,\qquad
 |z_j^2-v|\le M^2,
\]
再用(2)，得到其 \(\ell^1\) 差不超过 \(K_L e\)。因此
\[
\|\widehat A-A\|_1\le CK_Ae+\Delta\lambda C^2e_{\rm out},
\]
\[
\|\widehat L-L\|_1\le CK_Le+L_0\Delta\lambda C^2e_{\rm out},
\qquad
|\widehat T-T|\le\Delta^2\lambda C^2e_{\rm out}. \tag{3}
\]
这是一个保守但显式的界；没有把小步长下的 \(1/\Delta\) 项藏进常数。若 \(\widehat U\) 是用 \(\widehat y\) 构造的隐式方程的 \(\tau\)-残差近似根，由单调性与 \(\sum A_j\le C\)，
\[
e_{\rm out}\le C(e+\tau). \tag{4}
\]

## 5. 有限有向无环图的参数梯度界

按照拓扑顺序编号节点。对输入 \(j\) 的精确值梯度记 \(g_j=\nabla_\theta y_j\)，其近似反向结果为 \(\widehat g_j\)。对直接叶值，两者相同；对 NDU 父节点，使用已得到的界。任选一个参数向量范数，并设
\[
e_i^{\rm in}=\max_j e_j,\quad
G_i^{\rm in}=\max_j\|g_j\|,\quad
q_i^{\rm in}=\max_j\|\widehat g_j-g_j\|,
\]
\[
\max_j\|\nabla_\theta\ell_{ij}\|\le B_{\ell,i},\qquad
\|\nabla_\theta r_i\|\le B_{r,i}.
\]
这些 Jacobian 界必须来自所用直接模型，不由 NDU 的盒界推断。

精确链式法则为
\[
g_i=\sum_jA_{ij}g_j+
       \sum_jL_{ij}\nabla_\theta\ell_{ij}
       +T_i\nabla_\theta r_i.
\]
因此
\[
G_i:=\|g_i\|\le CG_i^{\rm in}+CL_0B_{\ell,i}+C\Delta B_{r,i}. \tag{5}
\]
设近似反向采用前述近似隐式局部导数，并且本节点梯度组装的额外误差范数至多 \(\eta_i\)。它可以代表另外已经给界的算术误差；没有实证或界时，不能擅自设为0后声称覆盖真实浮点计算。数学精确运算的近似根模型中可取 \(\eta_i=0\)。

将 \(\widehat g_i-g_i\) 写成
\[
\sum_j\widehat A_{ij}(\widehat g_j-g_j)
+\sum_j(\widehat A_{ij}-A_{ij})g_j
+\sum_j(\widehat L_{ij}-L_{ij})\nabla_\theta\ell_{ij}
+(\widehat T_i-T_i)\nabla_\theta r_i
+\text{组装误差}.
\]
近似 continuation 仍在盒内，故 \(\widehat A_{ij}\ge0\) 且和至多 \(C\)。用(3)便得完整节点递推
\[
q_i\le Cq_i^{\rm in}
 +(CK_Ae_i^{\rm in}+\Delta\lambda C^2e_i)G_i^{\rm in}
 +(CK_Le_i^{\rm in}+L_0\Delta\lambda C^2e_i)B_{\ell,i}
 +\Delta^2\lambda C^2e_iB_{r,i}+\eta_i,\tag{6}
\]
同时 \(e_i\le C(e_i^{\rm in}+\tau_i)\)。从精确叶值的 \(e=q=0\) 开始，有限拓扑归纳给出所有节点的值和梯度界。共享参数、重复使用父节点和多条汇入边均由完整链式法则覆盖；无需把共享参数复制为相互独立的参数。

该证明的关键是 continuation 偏导非负且总质量收缩。它控制一阶误差在本有限 NDU 图中的传播，不能替代对 HCSN 内部状态、encoder Jacobian 或外部 decoder 动力学的界。

## 6. 一个统一但保守的深度界

若所有节点满足同一 profile、\(\tau_i\le\tau\)、\(\eta_i\le\eta\)、\(B_{\ell,i}\le B_\ell\)、\(B_{r,i}\le B_r\)，叶梯度范数至多 \(G_{\rm leaf}\)，最大 NDU 深度为 \(h\)，则可取
\[
E_h=\frac{\tau(1-C^h)}{\Delta\kappa},\qquad
E_\infty=\frac{\tau}{\Delta\kappa},
\]
\[
\overline G=\max\left\{G_{\rm leaf},
 \frac{L_0B_\ell+\Delta B_r}{\Delta\kappa}\right\}.
\]
(5)直接验证 \(\overline G\) 是所有节点梯度范数的上界。定义
\[
B=C(K_A\overline G+K_LB_\ell)
+\Delta\lambda C^2(\overline G+L_0B_\ell+\Delta B_r).
\]
用(6)和 \(e_i^{\rm in},e_i\le E_\infty\)，得
\[
q_i\le (BE_\infty+\eta)\frac{1-C^h}{1-C}. \tag{7}
\]
对于同一深度上缺少部分祖先的 DAG，使用最大深度上界仍成立，因为 \(E_h\) 与几何和均随 \(h\) 单调。这里没有通过增加虚构的 NDU 时点来补齐图。

当固定 profile、有限深度和直接 Jacobian 界固定时，\(\tau,\eta\to0\) 蕴含值和梯度误差趋0。若同时令 \(\Delta\to0\)，\(K_A,K_L,E_\infty,\overline G\) 可能增长，必须从这些显式项重新确定精度缩放；(7)不自动提供连续时间梯度收敛。

## 7. 与当前资格及后续训练的对接

七单步和三步共享参数资格检查了真实自定义反向、独立完整目标差分和概率依赖路径。它们的残差/差分阈值是数值诊断，尚未提供本稿所需的全部真实残差上界、矩运算误差、直接 Jacobian 界或局部算术 \(\eta_i\)。因此不能把“资格通过”直接填进(7)并宣称整个 HCSN 训练有严格误差保证。

一个可核实现应按节点报告：profile 与支持身份、真实使用的 \(p,y,r\)、根精度信息、父节点关系、直接 logits/rate/叶值的参数路径，以及求值和反向的全部工作成本。若仅使用不可微的完成数量或与参数无关的终端效用，图可能没有到内容参数的路径；正确处理是明确该断连并增加可识别的内容效用，而不是把零/None 梯度称为成功内容学习。

本稿固定离散动作分支。若优化值是若干动作价值的 max，仅在一个严格正动作间隔保持局部同一最优分支时，普通局部梯度可直接沿该分支使用。并列最优、支持变化、reset/first-passage 边界及策略抽样需要各自的微分理论，不由此稿替代。优化神经参数仍可非凸；一阶数值资格、误差传播界、局部上升和全局训练最优性是不同命题。

本稿没有修改任何已冻结资格样例、容差、计数或原始负结果；没有引入新的求解、运行或训练。下一步是独立审阅(1)—(7)及其有限图假设，再与真实内容模型的明确参数路径对接。

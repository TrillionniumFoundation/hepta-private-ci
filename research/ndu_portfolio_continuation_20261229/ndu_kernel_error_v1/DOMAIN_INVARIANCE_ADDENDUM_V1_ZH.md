# 成本型 NDU 的联合分布不变域：补充命题

本补充保留四件SOURCE_CANDIDATE_V1原字节。它给出主文“值域不变”假设的一个可直接核验的充分条件，适用于成本rate非正的同一有限递推。

**命题。** 设主文参数条件成立，终端值在 \([-M,0]\)，每个真实与拟合动作的rate满足 \(-R\le r\le0\)。若
\[
R\le \rho M-\lambda\log\cosh M,
\]
则每次真实或拟合的任意联合分布backup、任意合法固定策略backup以及最优backup都保持 \([-M,0]\)。更便于整数/有理数核验的充分条件为
\[
R\le(\rho-\lambda)M.
\]

**证明。** 命题1给出 \(\Phi_p\) 的单调性。常向量无方差，因此
\[
-M=\Phi_p(-M\mathbf1)\le\Phi_p(y)\le\Phi_p(0\mathbf1)=0.
\]
所以 \(-M-\Delta R\le\Phi_p(y)+\Delta r\le0=H(0)\)。
而
\[
H(-M)=-M-\Delta(\rho M-\lambda\log\cosh M)\le-M-\Delta R.
\]
\(g\) 严格递增，故backup在所需区间。最大化一组域内backup仍在此区间。
从终端后向归纳，所有真实/拟合固定策略和最优值均保持该域。
最后，\(\cosh M=(e^M+e^{-M})/2\le e^M\) 给出 \(\log\cosh M\le M\)，即得较简单充分条件。证毕。

该条件对全部联合概率向量成立，包括真实支持中未观测到的低概率事件；不需要从样本估计一个方差上界来保证这个特定不变域。
主文概率误差界仍需完整支持与合法动作一致性。
若加入正rate、改变效用坐标、模型层级或decoder依赖关系，应重新核相应的边界，不能直接挪用此成本域。

当前声明profile使用M=4、rho与R均为binary64(0.02)、lambda=binary64(0.005)。
二进制缩放使rho=4lambda严格成立，所以
\[
(\rho-\lambda)M-R=2\rho>0.
\]
这里是对已有参数字的精确代数判断，无新增根求解、native、模型或采样。
它只核这个递推的值域；真实质量偏好和分布识别仍须独立证据。

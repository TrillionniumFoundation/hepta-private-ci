# HIA Gaussian CDF 与导数：有界数值原语

本模块将 HCSN 金融核需要的 Gaussian CDF 和导数写为 HIA 标量程序。
合法输入是有限实 binary64，|x|≤8。范围检查、区间选择、多项式求值和对称映射均由 HIA 完成；宿主负责离线常数、编译链接、数组迭代与位运输，无宿主 CDF 后备。

初始源码提交已完成区间构造与宿主数值检查；实际原生资格另行发布。整个金融核、网络和后端精化仍有独立完成条件。

## 1. 解析多项式

记 Q(u)=Phi(-u)、phi(u)=exp(-u²/2)/sqrt(2pi)。将 [0,8] 分成八段，中心 c=j+1/2，t=u-c，|t|≤h=1/2。指数展开满足

    exp(-c*t-t²/2) = sum(q_n*t^n)
    q_0=1, q_-1=0, (n+1)*q_(n+1)=-c*q_n-q_(n-1).

使用32次多项式

    P_c(t)=Q(c)-phi(c)*sum(n=0..31, q_n*t^(n+1)/(n+1)).

负 x 返回 P_c(|x|-c)，非负 x 返回 1-P_c(|x|-c)；导数原语近似 -P'_c(|x|-c)。

在复圆 |z|=R=2 上，指数模长至多 M=exp(cR+R²/2)。
由 Cauchy 系数界 |q_n|≤M/R^n，rho=h/R=1/4，得到

    epsilon_Q ≤ phi(c)*M*h*rho^32 / (33*(1-rho)),
    epsilon_phi ≤ phi(c)*M*rho^32 / (1-rho).

这是解析截断界，不依赖采样网格。

## 2. 常数与舍入界

coefficients.py 使用100位十进制精度的 mpmath 区间运算。
中心密度用区间 exp、pi、sqrt 计算；Q(c) 用 exp(-v²/2) 从0到c的幂级数积分。
保留 k=0,...,255；自 k=256 起模长递减，余项在0与第一个遗漏正项之间。

系数的外向区间上下端点必须舍入到同一个 binary64，才冻结为十六进制常数。
导数常数由存储 CDF 系数乘整数产生，乘法舍入另计，不将其当作精确实数乘积。

Horner 计算每次乘、加均使用冻结 HIA software-binary64 的 nearest ties-to-even 语义，
禁止 FMA 或重结合。误差使用 gamma_64*sum(|a_k|h^k)，另加系数误差、
次正规下溢项、坐标相减误差和正侧最后减法舍入。
|fl(u-c)-(u-c)|≤2^-54；CDF Lipschitz 常数≤1/sqrt(2pi)，密度 Lipschitz 常数保守取1。
构造给出统一绝对误差上界：

- CDF：3.801835167920514e-15。
- 导数：3.5162909199008363e-15。

这些界以区间原语外向舍入和每个 HIA add/mul 符合声明的 binary64 语义为前提，
不是任意机器码的全输入精化证明。
导数是光滑 Gaussian 目标的受控近似；分段存储多项式可能存在微小接缝，
本模块不声称该多项式族严格全域 C1。

## 3. 原生 ABI 与来源

入口 gaussian_cdf64、gaussian_cdf_derivative64 均以 u64 传递 binary64 位模式。
原生入口拒绝 NaN、Infinity 和 |x|>8；宿主在调用前给出 ValueError。
更远尾参数不静默截断，也不回退宿主 CDF。

冻结算术来源：

- Hepta commit：809f3523b585a33f2229db941de052cce9b35be8。
- reference SHA256：84d11836231c5d07eed4fb1ccd029e48d4c9b8d7981f9503511b8b7626b637ae。
- 本地固定 compiler implementation：9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991。

native.py 可用该固定编译器产生新 shared ELF，绑定实际源、常数、编译器和二进制。
HIA MCP 使用另一组服务编译器身份；其执行须绑定独立 build/verification/evaluation 回执，
不能复用固定本地编译器的身份或资格。

## 4. 复现与范围

从仓库根目录，提供真实固定 Hepta 源目录和新构建目录：

    python3 -c "from tools.hcsn.hia_gaussian_20261230_r2.native import compile_kernel; compile_kernel('/absolute/Hepta', '/absolute/new-build')"

此路径不自动替换生产算子。金融核中的 exp、log、sqrt、自由边界组合及全部 Jacobian
仍需分别原生化并验证。每次新执行须保留实际身份；构建成功不代表执行已完成。

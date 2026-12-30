# 可去奇点的归一化边界响应

## 1. 定义、有效域和对象

令 \(\beta(\ell)\) 是选择的标量边界函数，\(\ell_0\) 为固定参考点，\(r=\tanh z\)。它可以是真实模型的 \(\log(B/B_{\rm ref})\)，也可以是冻结 Chebyshev 表定义的近似函数。下面的代数适用于二者；本文件的数值区间证书**只针对后者**。

幅度 \(e\) 在一条轨迹内是固定参数。要求整个线段 \(\ell_0+s e r\;(0\le s\le1)\) 留在合法流动性区间。定义
\[
M(e,z)=\frac{\beta(\ell_0+e\tanh z)-\beta(\ell_0)}{e},\qquad e\ne0.
\]
这是归一化的边界响应；它不是物理边界 \(B\) 本身，也不是一个新增的金融定价解。

## 2. 可去延拓和真实导数

由微积分基本定理，
\[
M(e,z)=r\int_0^1\beta'(\ell_0+s e r)\,ds.
\]
因此连续延拓为 \(M(0,z)=\beta'(\ell_0)\tanh z\)。在 \(\beta\in C^2\) 的合法邻域中，可以直接对积分求导：
\[
M_z=\beta'(\ell_0+e r)\operatorname{sech}^2z,
\qquad
M_e=r^2\int_0^1s\beta''(\ell_0+s e r)\,ds.
\]
两式都在 \(e=0\) 成立，特别是
\[
M_z(0,z)=\beta'(\ell_0)\operatorname{sech}^2z,
\qquad M_e(0,z)=\tfrac12\beta''(\ell_0)\tanh^2z.
\]
所以“零幅度处值等于缩放 tanh”不意味着对幅度的梯度为零。若计算观测恢复，还可用
\[
M_{zz}=e\beta''(\ell_0+e r)\operatorname{sech}^4z
-2r\beta'(\ell_0+e r)\operatorname{sech}^2z.
\]
归一化去除了 \(M_z\) 中的幅度因子，但不能消除 tanh 饱和时的 \(\operatorname{sech}^2z\) 衰减。

## 3. 冻结多项式的稳定求值形式

表的规范化坐标是 \(t=(\ell-\mu)/H\)，令 \(t_0=(\ell_0-\mu)/H\)、\(v=e r/H\)。将精确的表多项式平移并转为幂基：
\[
\beta(t_0+v)=d_0+d_1v+\cdots+d_6v^6.
\]
则
\[
M(e,z)=\frac rH\{d_1+d_2v+\cdots+d_6v^5\}.
\]
这个表达式没有除以 \(e\)，也不需要从两个接近的边界值中作减法。当前冻结表的 \(\ell_0=\mu\)，故 \(t_0=0\)；一般实现不能擅自假定参考点都等于中点。

数学恒等式对应精确系数转换。实际将转换后的系数再舍入为 binary64，以及对多项式的浮点执行，是额外误差来源，需要独立验收；不能仅凭去掉除法就宣称浮点执行精确。

## 4. 物理边界、坐标链和输出恢复

物理对数边界是
\[
b_{\rm phys}(e,z)=\beta_0+eM(e,z),\qquad\beta_0=\beta(\ell_0).
\]
因此在固定 \(z\) 时，\(\partial_e b_{\rm phys}=M+eM_e=r\beta'(\ell_0+er)\)，而 \(\partial_z b_{\rm phys}=eM_z\)。固定绝对资源 \(a\) 并令 \(x=a-b_{\rm phys}\)，有 \(x_e|_{a,z}=-(M+eM_e)\)；固定 \(x\) 再编码 \(a\) 时是相反的初值链。两种政策不能混用。

考虑此前的三状态模型 \(\dot a=F_0(x,\ell)+h+u\)、\(\dot z=\eta(2x-z)\)，现在发送 \(y=M(e,z)\)。若 \(M_z\ne0\)，输入 \(u\) 已知且连续，\(M\) 关于 \(z\) 至少 C3，\(F_0\) 联合 C1，则
\[
\dot z=\dot y/M_z,\qquad x=\tfrac12(z+\dot z/\eta),
\]
\[
\ddot z=(\ddot y-M_{zz}\dot z^2)/M_z,\qquad
\dot x=\tfrac12(\dot z+\ddot z/\eta),
\]
\[
\boxed{h=\dot x+e\dot y-F_0-u},\qquad
\boxed{a=x+\beta_0+e y}.
\]
这里先由局部逆 \(z=M(e,\cdot)^{-1}(y)\) 得到 \(z\)。必须使用 \(e\dot y\)，不能照搬发送物理对数边界时的 \(+\dot y\)。同一稀疏 Jacobian 推导仍给出
\[
\det D_{(a,h,z)}(y,\dot y,\ddot y)=4\eta^2(M_z)^3.
\]
如果让 \(e=e(t)\) 随时间变化，则还出现 \(\dot e\,M\) 和 \(M_e\dot e\) 等项，本节固定幅度的恢复式不能直接套用。

在 \(e=0\) 时，物理边界恒为 \(\beta_0\)，物理 \(B\) 消息不再携带状态信息；但新的输出仍是 \(\beta'(\ell_0)\tanh z\)。这是显式选择发送内部态的归一化编码，不能将其描述为“零幅度时物理自由边界仍然传递信息”。

## 5. 耦合权重和噪声必须按新协议解释

若旧耦合为 \(u=w_b b_{\rm phys}/s_{\rm ref}\)，则精确等价的归一化表达是
\[
u=\frac{w_b\beta_0}{s_{\rm ref}}+w_M M,
\qquad w_M=\frac{w_b e}{s_{\rm ref}}.
\]
保留等价性需要保留这个偏置和权重关系，包括训练时对 \(e\) 的链式导数。将 \(w_M\) 与 \(e\) 作为独立参数，尤其在 \(e=0\) 仍保持非零 \(w_M\)，是改变了输入耦合。若试图用旧模型维持非零 \(w_M\) 而令 \(e\to0\)，旧权重 \(w_b\) 会按 \(1/e\) 发散，不能再称为有界旧参数的连续极限。

若只拿到已经含误差的物理消息 \(\widetilde b=b_{\rm phys}+n\)，再除以 \(e\) 会产生 \(n/e\)；归一化不会恢复编码前已丢失的信息。发送端从内部 \(z\) 直接计算稳定多项式，可以避免这一特定的相减/除法途径，但相应的输出、量化和噪声模型已经改变，仍需独立测试。

## 6. 冻结表的二阶导数和 tanh 对照界

对冻结表 \(\widehat\beta(\ell)=\sum_{j=0}^6c_jT_j((\ell-\mu)/H)\)，实际规范化域包含于 \([-1,1]\)。Chebyshev 多项式满足
\[
\sup_{|t|\le1}|T_j''(t)|=T_j''(1)=\frac{j^2(j^2-1)}3.
\]
由 \(T_j'=jU_{j-1}\) 的非负 Chebyshev 展开，再求一次导数，仍得到非负 Chebyshev 系数，所以二阶导数绝对值在端点达到上界；对 Chebyshev 微分方程在 1 处求导，再用 \(T_j'(1)=j^2\)，即得右端常数。因此
\[
K_2:=\frac1{H^2}\sum_{j=2}^6|c_j|\frac{j^2(j^2-1)}3
\quad\Longrightarrow\quad \sup|\widehat\beta''|\le K_2.
\]
此式只涉及保存系数的精确有理运算。对表 SHA `917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8`，证书给出
\[
K_2<83.635,\qquad
8.6117495006<\widehat\beta'(\ell_0)<8.6117495008.
\]
由积分式和均值不等式，在任意合法幅度与有限 \(z\) 上有
\[
\boxed{|M(e,z)-\widehat\beta'(\ell_0)\tanh z|
\le\frac{|e|K_2}{2}\tanh^2z}.
\]
具体取保存的 binary64 幅度 \(e=.0004\)，它严格小于两侧参数余量，故对所有实数 \(z\) 都保持该流动性合同。使用回执的精确 \(K_2\) 而不是上面放宽显示值，可得
\[
|M-M_0|<0.016727,\qquad
\frac{|M-M_0|}{|M_0|}<0.001943\quad(z\ne0),
\qquad M_0=\widehat\beta'(\ell_0)\tanh z.
\]
在 \(z=0\)，双方恰好为 0，误差比例可以连续延拓为 0。这是小于 \(0.1943\%\) 的统一相对值界，覆盖整条实数 \(z\) 轴；它不依赖状态采样。

对状态导数另有 \(|M_z-M_{0,z}|\le |e|K_2|\tanh z|\operatorname{sech}^2z\)。但 \(M_e(0,z)=\widehat\beta''(\ell_0)\tanh^2z/2\) 通常非零，而 \(M_0\) 对幅度没有导数，所以值接近不能推出优化过程相同。此界也不涉及内部 \(A,R\) 通道；它没有证明整个神经元等价于 tanh 网络。

合理的受控消融是只把通信函数 \(M\) 换成上述 \(M_0\)，保持内部动力学、尺度、参数预算和初值政策明确一致，再报告任务结果。由于通信函数本身已如此接近一个普通平滑激活，任何“金融边界编码独有优势”都需要该类对照支持；本证书没有提供这样的优势结论。

## 7. 可复核工件与范围

运行命令为：

```bash
python3 research/hcsn_free_boundary_20261214/normalized_boundary_bounds.py --output /tmp/normalized_boundary_bounds_recheck.json
```

证明程序 SHA 为 `9854b9215207c9437878e5fc4c80cc6ca130fb10dd658362be553c8d6afe4eb1`；结果 `normalized_boundary_bounds_v1.json` 的 SHA 为 `4f0e26e0c00d50bfafd84106c7899cd695fff643ccd6ca66df8dba56ec73cd45`。回执保存每个界的精确分子/分母；显示小数不作为证明端点。五项系数/参数检查全部通过，来源没有被修改。

本文的区间证明与响应运行时、自动微分或云实验分别记录，不以点测回执替代系数证明。真实金融函数的统一逼近误差、系数转换舍入、输入噪声、轨迹误差以及任务表现各有独立证据要求；本次系数证明不替代这些要求。

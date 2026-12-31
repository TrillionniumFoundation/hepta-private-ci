# 固定上层上下文下，仅编辑重置距离 / 不应期不能命中原计数目标

## 命题及其准确范围

本证明读取归档提交 `5373573ab37386da3967b650334ffb94bc0515f1` 的 [RESULTS.json](RESULTS.json)，只使用原 baseline 的上层已计算金融上下文：

\[
x_0=0.5152590334076919,\quad
\mu=0.11258376958335506,\quad
\sigma=0.8,\quad T=1.2.
\]

以上文字是 binary64 的往返十进制显示；实际核验将每个已保存 binary64 转成精确 Fraction，不把显示十进制当作不同的精确实数。完整 float.hex、IEEE754 位型和有理数身份写入 FIRST_EVENT_BOUND.json。

初始神经元处于 active 状态，距离吸收阈值为固定 \(x_0>0\)，没有初始不应期等待。之后每次首达才重置到 \(a>0\)，并冻结固定 \(h>0\)。固定 \(\mu,\sigma,T\)，令 \(M(a,h)\) 为时长 T 内的期望事件计数。则对任意正 a,h：

\[
M(a,h)>\frac{1351}{3000}> \operatorname{float64}(.43).
\]

因此只编辑上层 a、h，无论单独还是联合编辑，都不能精确命中原 POINT_TARGET 的计数分量 .43。这里没有修改实现的参数盒；数学下界覆盖所有正 a,h，故也覆盖实现盒及原 [.12,.28] 编辑区间。

本结论不排除修改 \(\sigma,\mu,x_0\)、上游金融 / 层间映射、初始 active/refractory 状态，或改变读出映射。修改读出不必改变物理首事件概率，但会改变受本下界约束的裸计数任务定义。

## 1. 首事件给出与 a、h 无关的下界

对固定 Brownian 对数距离

\[
X_t=x_0+\mu t+\sigma W_t
\]

及阈值 0，记首达时间为 \(\tau\)。因为 a、h 仅在第一次命中之后生效，

\[
N_T\ge {\bf1}_{\{\tau\le T\}},\qquad
M(a,h)\ge F(x_0,T).
\]

这个下界不要求计算完整 renewal 和式，也不受后续 reset 选择影响。等价地，已证明的有限不应期和式中 k=0 项就是 F，其余项非负。若在数学上允许 h≥T，则 T 内最多只有首事件，M=F；这不意味着当前代码盒支持这样的 h。

采用已冻结首达算子的相同漂移和符号约定，

\[
F(x_0,T)=\Phi(-z_+)+e^{-y}\Phi(-z_-),
\quad
z_\pm=\frac{x_0\pm\mu T}{\sigma\sqrt T},
\quad
y=\frac{2\mu x_0}{\sigma^2}.
\]

## 2. 精确 F64 输入的三个有理数检查

[check_first_event_bound.py](check_first_event_bound.py) 钉住原 RESULTS 的 SHA256：

`32b171dc58d02588fa23ed5744d255e89e81572b074f21b2f2b6352a37f746f5`。

检查器核对四个固定参数的正性，并证明：

\[
0<z_+<\frac34,\qquad
0<z_-<\frac{11}{25},\qquad
0<y<\frac{91}{500}.
\]

前两项不调用浮点 sqrt：在证明各分子为正、\(\sigma^2T>0\) 后，分别比较

\[
(x_0+\mu T)^2<\frac9{16}\sigma^2T,\qquad
(x_0-\mu T)^2<\frac{121}{625}\sigma^2T.
\]

所有量都是源 binary64 的精确有理数。第三项也直接作 Fraction 比较，没有指数、CDF、模型或 oracle 求值。

## 3. 两个 Gaussian 尾的显式初等下界

圆周大于内接正六边形周长给出 \(\pi>3\)，而

\[
\frac16<\left(\frac5{12}\right)^2.
\]

故对所有实数 u，

\[
\phi(u)\le\phi(0)=\frac1{\sqrt{2\pi}}<\frac5{12}.
\]

由对称性和积分表达式，对 z>0 有

\[
\Phi(-z)=\frac12-\int_0^z\phi(u)\,du
>\frac12-\frac5{12}z.
\]

应用上一节的严格参数不等式：

\[
\Phi(-z_+)>\frac12-\frac5{12}\frac34=\frac3{16},
\qquad
\Phi(-z_-)>\frac12-\frac5{12}\frac{11}{25}=\frac{19}{60}.
\]

## 4. 指数因子的下界

令 \(t=91/500\)。由于 \(0<y<t\)，指数单调性及三阶 Taylor 公式给出

\[
e^{-y}>e^{-t}>
1-t+\frac{t^2}{2}-\frac{t^3}{6}>\frac{83}{100}.
\]

中间的严格不等式来自正的积分余项
\(\frac16\int_0^t e^{-s}(t-s)^3ds>0\)，不是忽略截断误差。最后一个纯有理数不等式由检查器精确核验。

因此

\[
F(x_0,T)>
\frac3{16}+\frac{83}{100}\frac{19}{60}
=\frac{1351}{3000}
=0.450333\ldots .
\]

计数目标必须使用原始 binary64 .43 的精确 Fraction；检查器直接确认它严格小于这个界。

## 5. 原二通道点损失的严格下界

原点损失为

\[
L=\frac12\left[(M-t_M)^2+(J-t_J)^2\right],
\qquad
t_M=\operatorname{float64}(.43).
\]

因为 \(M>1351/3000>t_M\)，且另一个平方项非负，

\[
L>\frac12\left(\frac{1351}{3000}
-\operatorname{float64}(.43)\right)^2>0.
\]

检查器保存这个精确有理数及以整数除法生成的 30 位小数外包。这里不使用打印到有限位的小数近似代替严格界。

## 6. 对已有编辑结果的解释与复现

原 +.002 候选命中了数值目标，但损害四个已见控制；任务守卫据此拒绝。新 -.002 候选同时通过数值门与四控制门，是已见面板的局部改进。两次局部目标都不等于原 .43；本证明进一步说明，固定本上层金融上下文和神经扩散时，只改 a、h 不可能把这个原任务做到零损失。

结论条件于保存的已计算金融上下文，未替 R11 金融计算建立新的统一误差界，也不声称全部参数编辑不可达。若未来修改了影响首事件的变量，应重新分析新的下界。

复核只需 Python 标准库：

```bash
python3 -B tools/hcsn/window_task_edit_20261230_r3/check_first_event_bound.py \
  --output /tmp/FIRST_EVENT_BOUND_recheck.json \
  --execution-id fresh-arithmetic-review
```

输入 RESULTS 的一个字节变化都会被拒绝。输出文件已存在时拒绝覆盖；再次复核是新的纯算术身份，不是新的科学面板。此次记录中金融、model、oracle、优化和采样调用数均为 0。

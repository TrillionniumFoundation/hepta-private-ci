# Feature Gauge 独立审阅

## 结论及固定源

第二个有限票息变换在已准入的 He–Xiong 继续区解析分支上确实构成一维观察等价，不是仅从小奇异值猜出的关系。当前七坐标接口正确组合时间规范与固定票息截面，保留规范化映射中的内生边界导数。未发现阻止当前限定接口合入的错误。

本审阅冻结作者提交 `95d0b96aa01d78d0d142867d5c96055a515f913b` 的实现与 README 身份，不声称审阅了其后的文档版本。没有修改作者四个文件；仅新增 `independent_review.py`、`INDEPENDENT_REVIEW.json`、`INDEPENDENT_REVIEW_ZH.md`。执行前后六个源文件 SHA256 一致。gauge.py 为 d17a6e4ae20c6322c7ca06a5df54145074c0aeb6ee1ed9368cfded6002463e8d；verify.py 为 f17ee0adc35372079ab8fa333794370bd2fad749453bb8e35630d356492684e7；README_ZH.md 为 c9f26d14ccad16a466de42d5d09846a7255240f1529ab6b9919b7903cd63a595。完整依赖指纹见 INDEPENDENT_REVIEW.json。

## 1. 边界与有限等价的独立证明

固定 r、delta、sigma、ell、m，R=r+ell>0，原准入边界 b>0。定义 T=(1-tax)C、K=P-C/R、S=alpha*b-C/R。变换为 C'=C+t、P'=P+t/R、alpha'=alpha+t/(Rb)、tax'=1-T/(C+t)。

先将 b 作为待验证的原边界，则 T、K、S 代数不变。令 d=exp(-Rm)、B_a=B(-a)+B(a)、B_s=B(-zt)+B(zt)、kappa=sigma^2(gamma+1)/2。原边界的分子与分母是

\[
N=\frac{T+(1-d)K/m}{\eta}+\frac{dK}{m}B_a+\frac{C}{mR}B_s,\qquad
D=\kappa+\frac{\alpha}{m}B_s,\qquad N=bD.
\]

变换后 N'=N+t*B_s/(mR)、D'=D+t*B_s/(mRb)，故 N'=bD'。只要 D' 非零，新的解析边界就是原 b。这一步没有预先假设 b'=b。

当前 alpha'≥0 域内分母严格正。kappa>0；B(y)>0 可由 H(y)=exp(y^2*s^2/2)*Phi(ys) 严格递增证明：

\[
H'(y)=s e^{y^2s^2/2}[\phi(ys)+ys\Phi(ys)]>0,
\]

其中 phi(u)+u*Phi(u)=integral_{-infinity}^u (u-v)phi(v)dv>0。B(y) 为 H(y)-H(-z) 的正指数倍除以 y+z，可去点连续极限也为正。因此不会由这次平移产生新的分母零点或另一 Eq12 根。该结论保持旧核已准入分支，不额外宣称比原模型更强的全局最优停止定理。

消去 C 还得到直接表达：

\[
b=\frac{[T+(1-d)K/m]/\eta+(dK/m)B_a-(S/m)B_s}{\kappa}.
\]

同动力学参数与同 T、K、S 确定同一 b；两组这样的参数只要票息相差 t，便恰好由上述变换联系。可行区间内 S_u composed S_t=S_(u+t)，逆为 S_(-t)，故是完整的一维纤维。

## 2. Equity、Taylor、停止域和债价

raw_equity 的变量只包含共同扩散/贴现参数、b、cost=T+(1-d)K/m、q=K/m、recovery=S/m 和固定实际资产 V，因此全部表达保持。taylor_equity 中的 F/G 各阶导数相同，flow0=delta*b-T+(S-K)/m 相同，e_0=e_1=0 后的每项递推相同；全部十阶系数保持。C2 blend 的 limit 只依赖 a、zt、sigma*sqrt(m)，故分支与混合权重也保持。不是只在边界两项条件上相等。

E、b 相同且 E+b>0 时 Call=E/(E+b) 相同；F/G 直接保持。任意剩余债龄的单位债价增加 k=t/(mR)：新增票息是 R*k，终值与边界回收均增加 k，常数价格项满足债券方程。p 也增加 k，所以净再融资现金流不变；总债务增加 t/R。这只是当前神经特征的观察等价，不是全部资产负债表或合同标签的等价。

债价结论针对继续区与违约边界。R11 的 V≤b 扩展使用 alpha*b/m，也保持该常数平移；如果另设 V<b 时按 alpha*V 即时清算，那个额外扩展不能直接沿用债价常数差结论。

严格实数停止余量 P-alpha*b=K-S、C-R*alpha*b=-R*S 以及 flow0 全部保持。F64 准入却使用 eps*max(1,abs(P),abs(alpha*b)) 等表示相关尺度，FullHX 还用绝对项之和估计 roundoff。这些尺度可随 t 改变。因此边缘上的数值接受/拒绝不必严格不变，仍需分别检查全部端点。当前实现正是这样做的；正文可补充这一说明，已有“其他准入规则”限定没有造成代码错误。

当前盒且 T>0、tax_max<1 时，允许 t 的区间为以下四个区间之交，并另过实际数值准入：

\[
[C_{\min}-C,C_{\max}-C]\cap
[R(P_{\min}-P),R(P_{\max}-P)]
\]

\[
{}\cap[Rb(\alpha_{\min}-\alpha),Rb(\alpha_{\max}-\alpha)]
\cap[T/(1-\tau_{\min})-C,T/(1-\tau_{\max})-C].
\]

盒边界可能不允许双向移动。固定 m_ref、coupon_ref 的规范截面只覆盖能通过原端、中间时间端及最终端的子域。适配器拒绝不覆盖点而不裁剪，正确。

## 3. 接口与 Jacobian

第二切向为 v_C=(0,0,0,1/(Rb),(1-tax)/C,0,0,1,1/R)。时间方向的 maturity 分量为 -m，而第二方向为 0，故独立；整个观察 Jacobian 湮灭二者。有限面板数值秩七仍不是全域识别定理。独立不变量表示 (rm,delta*m,sigma*sqrt(m),ell*m,T*m,K,S) 只是验证商结构，不要求替换当前截面实现。

from_theta 顺序正确：先检验 raw 与 time-canonical，再用完整 Dual 边界作票息变换，最后验证 feature-canonical。alpha 规范化使用变换前自洽边界，并保留其全部导数。to_theta 在固定 m_ref、coupon_ref 时为常量线性嵌入；pullback 选择与尺度正确。完整 7×9 规范化 Jacobian 的转置可以重构原九参数梯度；原 coupon/maturity 导数不能直接置零。

verify.py 两组谱使用默认 m_ref=1、coupon_ref=BASE coupon 与明确尺度，当前数据解释正确。field_spectra 的 chart 参数未使用；若将来用它报告非默认规范的坐标条件数，需要同时处理实际规范坐标和尺度。该细节不影响当前默认谱及接口结果。

## 4. 非默认参考值、不同任务的独立实验

改变了 raw 参数、六步输入、三通道目标、dt=.17 及初态。没有调用作者 verify.qualify，也没有重跑旧无关测试。全部 14 个缩放完整损失梯度使用两档独立中央差分，同时验证规范化 Jacobian、原九梯度重构、两条零方向、预测/状态保持和固定参考资产。

| 指标 | m_ref=.85, coupon_ref=6.90 | m_ref=1.15, coupon_ref=5.80 |
|---|---:|---:|
| 预测最大差 | 1.6653e-16 | 2.5258e-15 |
| loss FD 相对差，step=1e-4 | 1.9170e-9 | 9.3127e-10 |
| loss FD 相对差，step=2.5e-5 | 8.8147e-9 | 7.9836e-9 |
| 规范化 Jacobian FD 最大绝对差 | 2.5560e-10 | 2.5560e-10 |
| 原九梯度重构最大差 | 5.5511e-16 | 2.8144e-14 |
| 故意冻结边界导数后的缩放原梯度差 | 6.9076e-4 | 2.9734e-4 |

最后一行保持 forward 与规范化数值不变，只移除 alpha 规范化中的 b 导数项，确认实验可以检测这一链式项遗漏。

两组各 10 项通过，另外两个域拒绝通过：原端正常、最终票息端越域；原端正常、中间时间端越域。本次仓库内重新执行约 7.92 秒，六份源 SHA256 前后未变。没有训练速度或泛化声明。

~~~sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B tools/hcsn/feature_gauge_20261230/independent_review.py
~~~

结果写入本目录 INDEPENDENT_REVIEW.json。已核对 [He–Xiong 作者正式版](https://www.princeton.edu/~wxiong/papers/rollover.pdf) 的债券方程、equity 方程、Eq12 与 A7；这里的变换和纤维证明是独立代数推导，不声称金融论文原文已提出这个神经参数规范。



### 重新执行身份

本次执行仅调整脚本的位置、仓库根目录查找方式、输出名与来源记录，数值实验没有改变。脚本从 `__file__` 定位仓库，可从其他工作目录调用；它先核对冻结的六份源指纹，源不一致时拒绝把新的运行归属于本审阅。若需在后续源码上复核，应创建新的审阅身份。

- 执行 ID：`8d2a3f05-7596-4dc0-a126-71ff72dbbf7a`。
- 开始时间（UTC）：`2026-12-31T02:04:25.646913+00:00`。
- 脚本 SHA256：`f9eddb7dc7f59b39581277b820b6ac862191118ac758cf2e5fbfc18286b6336d`。
- 环境：Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0。

两组完整数值记录与两项拒绝信息均与原独立实验相同；执行 ID、时间、耗时和脚本身份来自这次真实重跑。没有覆盖作者的 `results.json`。本报告的 F64 尺度准入说明是独立审阅补充，不表示冻结 README 本身已经含有该说明。

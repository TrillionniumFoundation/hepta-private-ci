# 有独立初始 gap、reset gap 与不应期的真实首达算子

**已完成一次有界 Colab CPU 验证：13/13，通过完整六参数导数、cutoff 界面、不同距离卷积和三个负对照。**
科学程序耗时12.914454秒，子进程13.518364秒；这不含资源分配/回收开销，也不是性能基准。
HeptaRuntime 已 collect 并确认 runtime/kernel 释放。

本单位解决一个具体接线问题：初始安全裕量 x0 不再被错误地绑定到固定 reset 距离 a。
h 是每次 spike 后的固定物理不应期；初始时刻 active，不等待 h。
个体轨道真实命中阈值、记录离散 spike、reset 并等待；连续的 m,j 是其期望计数和期望电流。
完整证明在 THEOREM_ZH.md，事前样本/预算在 PROTOCOL_ZH.md，原始结果在 RESULTS.json。

## 固定来源和原有结果

模型/定理/协议先冻结于
[61786e899bf00019d7a68613cb446299f3e896cc](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/61786e899bf00019d7a68613cb446299f3e896cc)，
完整执行源固定为
[262c60a466afea693a9f62fbd78ac3e319be8752](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/262c60a466afea693a9f62fbd78ac3e319be8752)。
新 model.py SHA256 为 5a7d3854c794e1d3b4ddfd019d57afd00213c09e14475ece782276a49bd904b8，
qualify.py 为 bbb230923ac8a1f80c4eeb446747af15ecba831e4ad4ca9b2ce9400921aad678。

只复用旧 b634da 的单次首达 primitive，import 前核对 SHA256 1790ab7b763d6b97ac48148719cec9d4676778426faf08633a7da7a736f93715。
旧模块的无穷尾界、旧参数盒、原13点面板均没有重跑或挪用。
其原始54.760945秒、10/10结果完整保留在
[63013c416ce53a464de2d071e6891b1d03b87e1d](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/63013c416ce53a464de2d071e6891b1d03b87e1d/tools/hcsn/first_passage_reset_20261230_r2)；
旧 RESULTS SHA256 为 229e4c43891745f1d73676d151d57aa273318d4141efd322d370cd870c8277a1。

## 数学接口

常系数 active 运动为 dX=mu dt+sigma dW，x0,a,sigma,h>0。
每次 hit 后在 reset 距离 a 冻结运动 h，再恢复相同系数。第 n 次事件满足
\[
 S_n\overset d=(n-1)h+\tau_{x0+(n-1)a}.
\]
写 d_k=x0+k a、u_k=T-k h，则
\[
 m(T)=\sum_{u_k>0}F(d_k,u_k),\qquad
 j(T)=\sum_{u_k>0}f(d_k,u_k).
\]
F/f 是普通 Brownian 单次首达 CDF/density。有限 T、正 h 给有限项数。
每个新项在 u_k=0 处因正 gap 而平坦；因此 m,j 及全部一阶导数跨 T=k h 连续。

| 参数 | 对 m 的单项贡献 | 对 j 的单项贡献 |
|---|---:|---:|
| x0 | F_d | f_d |
| a | k F_d | k f_d |
| mu | F_mu | f_mu |
| sigma | F_sigma | f_sigma |
| h | -k f | -k f_t |
| T | f | f_t |

输入顺序固定为 (x0,a,mu,sigma,h,T)，输出标签为
m,j,m_x0,m_a,m_mu,m_sigma,m_h,m_T,j_x0,j_a,j_mu,j_sigma,j_h,j_T。

初始 x0=log(V/b(theta)) 且固定物理 V 时，须传入 Dx0=−Db/b；
a 与 h 的参数切线独立处理。此链式只允许在整个观察窗口中冻结上下文和系数。
将瞬时层反馈任意代入 mu(t)、b(t) 不保留上述闭式。

## API 与精度状态

~~~python
from model import RefractoryOperator

operator = RefractoryOperator()
out = operator.evaluate((".4", ".8", "-.4", ".8", ".2", "1.7"),
                        tolerance="1e-12")
if out["status"] != "accepted":
    raise ArithmeticError("Requested numerical precision was not established")
mean_count = out["outputs"]["m"]
expected_current = out["outputs"]["j"]
initial_gap_tangent = out["outputs"]["m_x0"]
~~~

模块返回全部14个标量、每项外向区间、返回 binary64 的误差上界、
active_terms、new_interval_terms 和真实计算耗时。
默认 Budget 限制的是这个 operator 共享累计的600项/120秒，不是每次调用重新隐藏成本。
调用方若有自己的组合预算，可传入兼容的 budget 并累计每次消耗。

实现接纳 x0∈[.25,1.25]、a∈[.5,1.25]、|mu|<=.6、sigma∈[.6,1]、
h∈[.1,.5]、T∈[0,3]。数学正域更大不表示实现已接纳更大域。
T=0 的全部输出和导数精确为0；0<T<h 时 a/h 的四个导数精确为0。
str/Decimal 精确，其他 Real 按其转换后的 binary64 精确值解释。
活动项用精确 Fraction 比较 T-kh，避免浮点 floor 在切换面误判。
最多检查31个 k，最多30个正时间有效项，没有截断尾项。

区间包含性依赖 mpmath.iv 的记录版本和外向算术语义。
precision_not_met 的近似值不可当作通过的输出；有限样本比较不替代数学证明。

## 实际数值结果

下表全部使用事前冻结参数，含三个漂移符号及盒边界。

| x0 | a | mu | sigma | h | T | m | j | 活动项 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| .4 | .8 | -.4 | .8 | .2 | 1.7 | 1.36359322578919 | .560662248577234 | 9 |
| 1.1 | .6 | 0 | .9 | .15 | 2.2 | .677878667875855 | .319979091433636 | 15 |
| .6 | 1.1 | .4 | .7 | .3 | 2.6 | .339360433608704 | .0423602337270802 | 9 |
| .25 | .5 | -.6 | 1 | .1 | 3 | 4.39453878599121 | 1.14934912568730 | 30 |
| 1.25 | 1.25 | .6 | .6 | .5 | .2 | 3.61655279588e-7 | 2.03010029395e-5 | 1 |
| .7 | .9 | -.2 | .8 | .4 | .2 | .0624335183228647 | .711858902981630 | 1 |

六点与一个 cutoff 中心，共98个值/导数分量均通过独立100位 erfc 和 mp.diff 对照。
所有本轮 accepted 输出中的最大已报告误差上界为2.714349405433059e-16；
这是这个有限面板的最大值，不是全参数盒的统一浮点误差界。

在 T=4h=1，全部14输出对1e-4偏移的最大差为9.12675057e-5，
对1e-8偏移的最大差为9.12661879e-9。
精确十进制 T=1−1e-30 与 T=1+1e-30 分别激活4、5项；
这两个输入转为 binary64 都会失去区别，接口仍正确区分。
不同 x0/a 的两等待卷积在40/60位计算均与 F/f(x0+a,T-h)相符；
公式差最大5.74e-42，精度改变最大1.49e-41，均为有限数值对照。

三个故意错误均被识别并保留原结果：

- 将 x0 与 a 错误绑定，m 的初始 gap 导数偏差 .919516791890171。
- 将 h=.2 错改为 .4，期望计数偏差 .122347435409612。
- 只用一层 Mills 连分数，误差上界约6.44498e-7，返回 precision_not_met。

29个输入拒绝检查全部稳定 ValueError 且不消耗 interval_terms。
实际累计134个区间项、1729个参考项、8496个积分节点；
536个 CDF endpoint、40640个 Taylor项、31278个连分数层。
环境为 Python3.13.18、NumPy2.4.6、mpmath1.3.0，BLAS/OMP线程1。
没有运行旧 Volterra 网格、训练、GPU基准或重复计时。

## 保留的限制与下一层状态

空间共同尺度 (x0,a,mu,sigma)→c(x0,a,mu,sigma) 是精确零方向。
数值 Euler 区间含0；两个尺度点的 m/j 返回值相同。
固定 a_ref 可使用 (x0/a,mu/a,sigma/a,h) 与定理中的 pullback，
但这里没有证明剩余四坐标全可辨识。

初始群体的 age/位置和剩余不应期是实际必要的状态。
冻结反例中，已 active .7 且尚未 hit 的未来 .3 首达概率约 .198928692，
错误的新鲜 F(a,.3) 为 .108953399，差 .0899752933。
本接口从确定新鲜初始 gap 出发；它没有表示任意混合 age 分布。

x0跨0有瞬时事件原子，h=0回到无限级数；都不能由本接口宣称全域 smooth。
固定物理 h 也不能任意套全局操作时钟 T→A(T)。
对 j_phys=A_t j(A) 求参数导数必须另有 A_t 对参数 C1；
A 单独联合 C1 不够。上述界不覆盖随机/状态依赖时钟或时变耦合系数。

## 复现与归档

RESULTS.json 为原始 Colab 输出，SHA256：
9c5058bb6661587c8db24341777985db5914dd22e65552c07bf277e40fa12002。
完整收集 bundle 为134831字节，SHA256：
19c1ecb75dc08f4e2489abfacc80667ffc8b25998d9742d6ccb637f844f9eb79。

SOURCE_MANIFEST.json 绑定5个执行依赖。build_payload.py 在本仓库相应文件不变时
重建同一49894字节单文件源，SHA256：
bfa0477e432f53ac2dd42bb2423d5c1d67e2f59549463eaf349f771d96f1df30。
PAYLOAD_REBUILD.json 记录仅重建、不重复科学执行的逐字节一致检查。

~~~bash
python3 tools/hcsn/first_passage_refractory_20261230_r2/build_payload.py \
  --output /tmp/refractory_payload.py
~~~

真正复现时，在新的空工作目录执行生成文件，并设置新的 HCSN_EXECUTION_ID
和真实 HCSN_EXECUTION_PROVIDER；不要复用既有 RESULTS 目录。
入口固定科学预算120秒、子进程监督180秒。
QUALIFICATION_STDOUT.txt、TRANSPORT_STDOUT.txt 保留完整标准输出；
EXECUTION_RECEIPT.json 记录 Colab、原始源、校验、环境与已释放状态，
不公开账号、会话端点或凭据。

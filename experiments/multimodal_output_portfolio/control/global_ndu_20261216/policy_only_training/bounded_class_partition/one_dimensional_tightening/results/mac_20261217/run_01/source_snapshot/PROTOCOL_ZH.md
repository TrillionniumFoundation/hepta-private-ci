# 一维重复访问项：不等系数下的共同末计数质量

## 1. 只收紧同一个已冻结候选

本页是下一次离线界收紧的数学与输入合同，尚无新 AST/import、LP、CDF、积分、actor、RNG 或训练执行。
目标仍为固定 16 个 heldout prompt、原理想实数参数、原整数构造的 lambda=500 候选。
先包住同一 pi_infinity 的截域 partition，再沿用原 alpha 和一次全局尾项转回有限 lambda。
这不是首轮 SGD 参数的替换，也不是 shared85 全类 Bellman oracle。

依据实际已读源码：

- positive factor plan：97cc35cb31aebf7f5c068f4cbd712c2a7218cd9d。
- frozen rows / LP：c3e5c74bf0b0dd675aad08f984d28cd745a5e6c8。
- original evaluator：6d45baf28faa556c60bdc0cc00a6ddf8f29735ad。
- original result：593ab9a193a92cf5ab392d3dba66e5f9f3592d18。
- 已实际完成的 TTT 收紧：core 778abd4867393c4bffbf3934952fd71d4acfe523，
  result 79e7f4755ecbb1fc96ffa4206f35ffd9dacf3b50；该计算不在本页重做。

原 1D 项把同一末计数 law 的 zero/positive 分支分别包络、积分和求和。
即使两分支的后续 policy 系数不同，仍可先作为不同计数的权重合并；不必要求系数相等。

## 2. 有界正算子的精确等式

固定一个 prompt。所有符号均指原截域、原 pi_infinity 的精确实数对象。
令 p_n(g) 为输入 gap g 时一次 reset 的无条件 count=n 概率，n=0,...,7；
其和 m(g)=1-F_7(g)，F_7 是原 count>=8 的尾概率。
令 w_t(n)、w_w(n)>0 为原 terminal 的 target/wrong 指数质量比，且 w(0)=1。
于是原三个末计数边际为
\[
M_0=p_0,\qquad M_t=\sum_{n=1}^7p_nw_t(n),\qquad
M_w=\sum_{n=1}^7p_nw_w(n).                              \tag{1}
\]
M_t、M_w 是加权值，不能作为概率重新归一化。

K_rho^G 是首次访问的同一未加权正算子：
\[
K_\rho^G f=\int_{\epsilon}^{G} k_\rho(g_0,u)f(u)\,du,
\quad \rho\in\{0,+\},\quad G\in\{15,29\}.               \tag{2}
\]
k_0 为 count0 的 joint count-gap density，k_+ 为 count1..7 之和。
早期 count 随重访被覆盖，不在这里重复支付 terminal quality。

对任何与 u 无关的非负系数 c_0,c_+，线性性严格给
\[
c_0K_\rho^GM_0+c_+K_\rho^GM_r
 =K_\rho^G\left[p_0c_0+\sum_{n=1}^7p_nc_+w_r(n)\right]. \tag{3}
\]
这些系数可以包含不同的后续 policy 因子、共同费用指数、
以及另一个从未访问通道的 initial-gap 边际。无需 c_0=c_+，也无需除以任何系数。
条件是这些额外量在原 factor graph 中确与保留的 u 无关；一般 coupled dynamics 不自动满足。

最小解析例：p_0,p_1 各自仅知 [0,1]，同时 p_0+p_1=1。
2p_0+3p_1 的逐项和外包为 [0,5]，共同质量约束给 [2,3]。
这是恒等式/约束例，不是新数值 cohort。

## 3. 哪些源码性质使合并合法

冻结 teacher 的四通道具有同一初始 gap、barrier 及物理偏置。
物理参数只依该通道当前 gap 和同一 prompt 的 encoded 值；未选通道不演化。
因此同一个 prompt、同一个输入 gap 的 physical count-gap law 对四个通道相同。
通道名称只通过成本、mask、target/wrong terminal 权重和 policy 因子进入本页系数。
本结论不把不同 prompt 的 law 当作相同，也不假设一般147参数都具有此对称性。

pi_infinity 的 policy_factor 只依 fixed legal mask、target 与 latest-count 的零/正标记。
后续概率在给定这些标记后不再依 u，所以 (3) 的系数可移出 K。
有限 lambda 的原 policy 仍可能依精确 count；本页先处理 pi_infinity，不能直接把 (3) 当有限 lambda 的新精确分解。
原 alpha 转移保持不变。

所有控制路径与费用均来自原 28 骨架。
每条实际 policy 调用包括显式 STOP 都付费；forced terminal 不补一个虚构 STOP 因子。
last_count 是覆盖值，不是“曾经命中”的吸收标记。

## 4. 十个一维骨架及不等系数的位置

T/A/I/V 仍为原 TEXT/AUDIO/IMAGE/VIDEO。extra fee 是相对 static STOP 的额外效用费用。

| 骨架 | 终止 | 被保留的 gap 来源 | G | extra fee | 末次重复通道标记改变后续系数？ |
|---|---|---|---:|---:|---|
| TT | paid STOP | 第1步 T | 15 | 7/100 | 是，改变 STOP 概率 |
| AA | forced | 第1步 A | 15 | 8/100 | 否 |
| II | forced | 第1步 I | 15 | 8/100 | 否 |
| VV | forced | 第1步 V | 15 | 10/100 | 否 |
| TTA / TTI | forced | 第1步 T | 15 | 10/100 | 是，改变第三步 A/I 概率 |
| TAT / TIT | forced | 第1步 T | 15 | 10/100 | 否，末次 T 后已强制终止 |
| ATT / ITT | forced | 第2步 T | 29 | 10/100 | 否，末次 T 后已强制终止 |

前四个骨架各有 2^2 个 flag atoms，后六个各有 2^3 个，合计64个。
固定其他 flags，翻转唯一 variable weighted_count_marginal 的 zero/positive 标记，得到32对。
原17个零维骨架、TTT八个 atoms 均不在这个配对集合。
ATT/ITT 的初次 T 虽是该通道首次访问，却处在全局第2步，必须保留 G=29。

例如 TT 后合法动作是 T,A,I,STOP。写 E=exp(3)：
若 T 最后 count=0，target 在合法 refinement 内时 p_STOP=1/(E+3)，target=V 时 p_STOP=1/4；
若 T 最后 count>0，p_STOP=E/(E+3)。
这正是不能套用 TTT “两末分支系数必须完全相等”检查的实际情形。

TTA/TTI 的第三步 A/I 概率同理：T 最后为正时为1/(E+3)；
T 最后为零时，所选通道为 target 得 E/(E+3)，其他合法 target 得1/(E+3)，
target=V 已不合法则为1/4。第三步新通道的 count 不影响这个先前动作概率。
它的末质量边际可留在系数中，但不是免费可见的部署状态。

## 5. 将64项压成四个算子，而不是计算32个独立 pair

原 evaluator 的每个一维 atom 都具有
\[
C_j K_{\rho_j}^{G_j}M_{r_j},\quad
r_j\in\{0,t,w\},\quad C_j\ge0.                          \tag{4}
\]
C_j 是费用指数、全部 policy 概率以及其它 initial-gap 加权边际之积。
对每个 (rho,G,r) 把对应 C_j 相加，定义 A_{rho,G,r}。
使用第3节的同 prompt 物理 law，完整一维 component 精确为
\[
C_{\rm 1D}=\sum_{\rho\in\{0,+\},G\in\{15,29\}}
 K_\rho^G\left[p_0A_{\rho,G,0}
 +\sum_{n=1}^7p_n
 (A_{\rho,G,t}w_t(n)+A_{\rho,G,w}w_w(n))\right].          \tag{5}
\]
没有出现的类别令 A=0。并非每个 G 都必须出现 target 和 wrong 两个类别。
这只是在原固定候选64项上交换有限求和与同一积分，不是更换 policy 系数或允许逐状态优化。

此合并同时共享末计数质量和外层 K 的 bin 质量。
在精确 point 权重下，对同一可行概率集合 P，
min_P sum_j f_j >= sum_j min_P f_j，max_P sum_j f_j <= sum_j max_P f_j。
因此把同一个 p 保留到求和之后不会造成独立极值的依赖损失。
有向区间的系数包络、公共 exp 的舍入可能额外放宽；第7节历史交集仍是必须的成功合同。

不需要先求解全状态约束 LP。若直接按32 pair 重复计算，会做不必要的同算子工作。
原9个 input-gap bins 中，G=15 用前8个，G=29 用全部9个。
每个 (rho,G) 在各 bin 做一次8-count LP、再做一次 outer LP：
每 prompt 为 2*8+2*9+4=38 次，16 prompt 为608次。
这是候选实现的静态计数，尚非真实运行结果；不包含任何新的 CDF 或 physical-row 构造。

## 6. 原 row 包络如何直接使用

对每个原 input-gap bin J，原记录给 p_n(g) 的共同盒 [l_n,u_n]，g∈J。
用同一记录的 cached D(-7b) 与 C(7b) 项及 image 指数恢复 count>=8 尾：
\[
F_7(g)=D(-7b)+e^{2m(g)(g+7b)/q(g)}[1-C(7b)].
\]
这里 D 的 offset 为 -7b，C 的 offset 为 +7b；不调用新的 normal CDF。
m(g)、q(g)、g 都用原整个 input bin 的有向区间，不能仅代入两个端点。

把合法外包交入 [0,1] 后，质量集合为
\[
P_J=\{p:l_n\le p_n\le u_n,\quad
       m_J^-\le\sum_{n=0}^7p_n\le m_J^+\}.              \tag{6}
\]
同一个真实 g 的 p 必在此集合中。新权重为
\[
v_0=A_0,\qquad v_n=A_tw_t(n)+A_ww_w(n),\quad1\le n\le7.
\]
分别用权重下端/上端和原 positive_row 的精确有理贪心得 child 的上下界。
空可行质量集合、非正方差或空历史交集一律失败，不归一化补齐，不丢掉某个 prompt。

然后沿原 K_rho^G 的 output-bin 概率盒与 whole retained-group mass 再调用同一 LP。
K 的质量属于 count flag 与 gap 区域的联合事件；不能换成边际 count 质量。
新 A 汇总了多个不同骨架，weighted child 可能超过1；不能套 TTT target-only 的 <=1 断言。
p/m 仍是概率，v/child/component 都是加权量。

## 7. 强制单调而不修改旧原件

每一层只交同一个精确 estimand：

1. child 新 count-LP 与 A_0*M_0+A_t*M_t+A_w*M_w 的原边际外包相交。
2. 每个 (rho,G) 的新 outer-LP 与归属该组的原 atom 值之和相交。
3. 四组之和与原 components_by_dimension["1"] 相交。
4. 原0D + 新1D + 已完成 TTT 的 new_TTT，与原 retained 及 TTT new_retained 相交。
5. 全16 prompt 等权混合，与原和 TTT 的同层 mixture 分别相交。

原 TTT 的464次LP不用重做；只读其固定结果中16个 new_TTT/new_retained 摘要。
新增输入总数为原17 JSON 加该原始 TTT result，精确身份全部固定。
不能用别的候选、不同网格或其它 retained domain 的历史值充当交集。

在全16个 prompt 完整成功后，原全局 tail 仍只加一次，原 alpha 转移仍只应用一次；
最后可与原及 TTT 的 full/finite 同量区间相交。
不同于重复施加有限lambda误差：这里先重建同一 pi_infinity retained量，再作原一次转移。
区间不缩小属于合法完成，必须报告 no_improvement；任何正增益都须来自严格 finite 上端<1。
仍不设 statistical accepted=True，也不声称理想 law 包住实际 F64 sampler 误差。

## 8. 最小可执行接口与后续边界

候选函数接18份不可变原 JSON、受信 source/input 身份、create-only逐prompt回调和局部 deadline；
先验证所有 bytes，再按原16顺序处理，输出全部 coefficient/group/child/历史交集与固定608 LP计数。
以已冻结 primitive 的有向 exp/ln 和 Fraction LP 计算；“0新CDF”不等于“0数值计算”。
禁止构造 KernelRow、调用 actor/sampler/RNG、重新评估候选或细分 mesh。
旧 evaluator 保留作身份来源，不重新执行其12208个CDF。

原1D factorization 的共享系数、不同 input bins 中的同参数依赖仍可能未完全利用。
本方法不保证判号；若仍不定，只能另行固定同一积分的确定性分箱细化及资源合同。
不能把失败/不定 prompt 丢弃、将所有未花预算免费化、或通过新增SGD/种子选择换目标。

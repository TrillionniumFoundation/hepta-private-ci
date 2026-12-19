# 同一固定候选的联合 count–gap 子树收紧

## 1. 实际剩余宽度与本页范围

本页只推导下一次离线包络的候选接口；没有运行 LP、CDF、exp、actor、RNG、训练或新网格。
候选仍是原 lambda=500 的33个非零整数 policy 系数，先包住同一 pi_infinity 再作原一次误差转移。
不把129个候选 factor graphs 改名为 shared85 全类 Bellman oracle。

已读真实结果：

- 原 coarse result：593ab9a193a92cf5ab392d3dba66e5f9f3592d18。
- TTT last-count 收紧：79e7f4755ecbb1fc96ffa4206f35ffd9dacf3b50。
- 1D 共同末计数收紧：c167844c050677db3869d9619444c66ca0f4b477。
- 1D prompt00 原件：f25f6f2ae75e97916785f888a009aa2c1fd0fe26。
- 原 prompt00：07f14fc30af928e2fc0a99a826466007f89e249f。

第三份结果完成16 prompt、608 LP、0新CDF，有限 lambda 比值仍为
[0.9630522141612397040..., 1.0232720077403800325...]，inconclusive、accepted=false。
prompt00 的1D区间为[0.1343628559...,0.2159582529...]，
TTT为[0.1738397461...,0.2923482476...]；两者被分别取极值后相加。
这不证明候选好或坏，只定位当前包络的依赖损失。

原 gap 第一 bin [epsilon,0.4875] 中，prompt00 的 count0 边际外包约为[0,.58354]，
positive retained-group mass约为[.31937,1]。
二者属于同一 row；它们不能同时各自实现互不相容的质量极值。
仅提高 normal CDF 小于约10^-23的数值余项不能消除这种损失。

## 2. 保留的精确源码合同

下文只使用已读冻结源：

| 对象 | Git blob |
|---|---|
| 原129个正 factor graphs | 97cc35cb31aebf7f5c068f4cbd712c2a7218cd9d |
| 原 count-gap row / 有理 LP | c3e5c74bf0b0dd675aad08f984d28cd745a5e6c8 |
| 原 evaluator | 6d45baf28faa556c60bdc0cc00a6ddf8f29735ad |
| 构造与截域证明 | 3736c521fb499dacdf4317bab1a2a0044112aadb |
| TTT 共同末 count 源 | 778abd4867393c4bffbf3934952fd71d4acfe523 |
| 1D 四算子合并源 | bc7f19c30515e258c3d303e44c212796d2f3d3d5 |
| 有向 elementary primitive | 44ce191bc6aa9abd3ad7816218f32cae67a0b1bc |

同一 prompt、冻结62个环境参数、同一输入 gap 的四通道 physical law 相同。
policy 的饱和极限只依合法 mask、target、最近 count 的零/正标记。
最近 count 在重访时覆盖；没有“曾经命中”的吸收状态。
这些性质不推广到不同 prompt、任意147参数或一般 coupled dynamics。

## 3. 把一维项与 TTT 放回同一次转移

固定一个 prompt。所有对象均为理想实数、原截域的精确值。
p_n(g,u) 是 count=n、输出 gap=u 的无条件密度；
P_n(g)=int_0^infinity p_n(g,u)du，n=0,...,7。
rho(n)=0 当 n=0，否则为+。令
\[
K_\rho^G f=\sum_{\rho(n)=\rho}\int_\epsilon^G
                       p_n(g_0,u)f(u)\,du.                 \tag{1}
\]
这里 positive 只包括1..7，未重归一化。

已发布的1D合并严格给
\[
F_1=\sum_{\rho,G\in\{15,29\}}K_\rho^G C_{\rho,G},\qquad
C_{\rho,G}(g)=\sum_{n=0}^7 c_{\rho,G}(n)P_n(g),             \tag{2}
\]
其中 c(0)=A_zero，c(n)=A_target w_target(n)+A_wrong w_wrong(n)，n>0。
A 的来源仍是原64个1D atoms 的费用、policy factors 和其它 initial-gap 边际之和。
不同 skeleton 可以贡献不同系数，未将它们改成同一个控制动作。

令 E=exp(3)，a=exp(63/1000)*p1(T)，b_rho=p2(T|rho)，
d_sigma=p3(T|sigma)。这些只是 TTT 的动作概率：
\[
p_1(T)=\frac{E^{1_{\{target=T\}}}}{E+4},\quad
b_0=\frac{E^{1_{\{target=T\}}}}{E+4},\quad b_+=\frac1{E+4}.
\]
两次 T 后，第三 paid decision 的合法动作是 **T,A,I,STOP**：
\[
d_+=\frac1{E+3},\quad
d_0=\begin{cases}
E/(E+3),&target=T,\\
1/(E+3),&target=A\text{ 或 }I,\\
1/4,&target=V .
\end{cases}                                               \tag{3}
\]
不是仅 T/STOP 两个动作。第三次 T 后预算强制终止，没有额外 STOP 调用。
额外费用为三次 policy 加三次 T，即.09，故指数为.063。

设 M(u)=sum_{n=0}^7 w_role(n)P_n(u)，w_role(0)=1；
role 为 T 对当前 prompt 的 target/wrong 身份。TTT 精确为
\[
F_2=a\sum_\rho b_\rho K_\rho^{15}B,\qquad
B(g)=\sum_{n=0}^7d_{\rho(n)}
           \int_\epsilon^{29}p_n(g,u)M(u)\,du.              \tag{4}
\]
第二次 T 覆盖第一次 count，第三次 T 又覆盖第二次 count，
所以早期两个 count 只影响相应动作概率，不再重复贡献最终质量。

对 g<=15，定义 c_rho(n)=c_{rho,15}(n)+c_{rho,29}(n)，以及
\[
W_\rho(g)=\sum_{n=0}^7\int_0^\infty p_n(g,u)
 \left[c_\rho(n)+a b_\rho d_{\rho(n)}M(u)
                      1_{\{\epsilon\le u\le29\}}\right]du. \tag{5}
\]
对15<g<=29，定义 W_rho(g)=C_{rho,29}(g)。有限求和和正积分交换给
\[
\boxed{F_1+F_2=\sum_\rho K_\rho^{29}W_\rho.}              \tag{6}
\]
这把原1D与TTT的所有贡献保留在同一个真实 row 内，没有变更候选或费用。
target=T 时，c_plus 通常较大而 d_plus 较小；zero 则相反。
把两项各自的最坏值相加会丢掉这种由同一 count 造成的关系。
式(6)是否最终判号仍须一次真正向外计算，本文没有预告正收益。

## 4. 原尾界给的是逐条件约束，不只全局 union bound

沿原3736证明，令 epsilon=10^-6，q>1/3，
|mu|h<.255、sigma*sqrt(h)<.63、b=.975。
在 g=g0<.404、G=15，或0<g<=15、G=29 的对应域内，每段有：
\[
P(N\ge8)<1/(5\,2^{50}),\quad
P(N\le7,U<\epsilon)\le1200\epsilon^2,\quad
P(U>G)<2/(5\,2^{50}).                                  \tag{7}
\]
count 尾阈值超过10，故用2 barPhi(10)；
gap 上尾沿 U<=max(b,g)+.51+1.26 sup|W|，用4 barPhi(10)。
小 gap 沿原 n<=7、d<50 的密度上界。三项在上述输入域上逐条件统一。

因此同一未加权 row 满足
\[
\sum_{n=0}^7P(\epsilon\le U\le G,N=n)
 \ge1-\delta_s,\quad
\delta_s=1200\epsilon^2+3/(5\,2^{50})=\bar\delta_{dom}/3. \tag{8}
\]
这里 \(\bar\delta_{\rm dom}\) 是原计算冻结的有理概率上界
9/2500000000+9/(5*2^50)，并非把真实 Gaussian tail 当作该有理数。
这是所有 count 与 bins 合起来的一次质量约束，不能分别给每个 rho 加该下界。
g 属于(15,29]时，不把 G=29 套入本命题；该层在式(5)中没有后续 TTT 积分。

另记
\[
\delta_g=1200\epsilon^2+2/(5\,2^{50}).
\]
对 g<=15 和每个 n<=7，
O_n(g)=P(N=n,U\notin[\epsilon,29]) 属于[0,delta_g]。
O_n 是式(5)中仍存在的概率，不是把失败或尾部改成 STOP。
原最终 full-partition 的3*bar_delta_dom仍只加一次；这里不再加一份相同全局尾。

## 5. 不新增 CDF 的80个概率格与共同质量树

对原前8个输入 gap bins 中的每一个 J，构造
\[
x_{nj}=P(N=n,U\in I_j),\quad j=1,\ldots,9;\qquad
o_n=P(N=n,U\notin[\epsilon,29]).
\]
各 bin 作概率分割时取左开右闭；连续 gap law 无端点 atom，函数区间仍用闭包。
特别是15归前一 bin，最后一个(15,29]的 child 只使用 C_rho,29。
每个 n 的10个格都属于同一个真实 row，满足
\[
P_n=\sum_jx_{nj}+o_n,\quad
t_n=\sum_jx_{nj},\quad
\sum_{n=1}^7P_n=F_0-F_7,\quad
\sum_{n=0}^7P_n=1-F_7.                                 \tag{9}
\]
P_n 使用原8个 count boxes。
每个 x_nj 和 whole t_n 只用原已缓存的 C/D 值及原 image 指数按 bin_mass 公式重组。
跨 u=b 的 whole t_n 仍分成两段；不把非单调复合式的 g 两端当 whole-bin 范围。
image exp 可有向重算；0新CDF不等于0数值计算。

o_n 的外包取 [0,delta_g] 与 P_n-t_n 的区间相交。
真实每个 count 的 outside 质量都保留，权重是 c_rho(n)；
retained格权重是
\[
c_\rho(n)+a b_\rho d_{\rho(n)}\,M(I_j).                  \tag{10}
\]
所以式(5)直接由80个非负格的线性目标包住，无需人为重归一化或给 outside 另造终端质量。
全 outside 的更强共同约束 sum o_n<=delta_g 如未加入，必须如实说未利用；
单格各有上界只推出8delta_g，不能把两个约束混称等价。

约束树可取：
root总量1-F7；其子为count0与positive总量F0-F7；
positive下分count1..7；每个count下分retained整体t_n与outside；
retained下分9个output bins。全部约束是嵌套或互不相交的集合。
每个真实输入 g∈J 的概率向量均在此树的可行集合内，树解不宣称对应某一个可实现 g。

M 的9个 terminal-row包络仍来自同一8-count law，可同样保留positive-group约束。
target-only的M<=1合法；式(10)及 W 通常不能强制<=1。

## 6. 有限树 LP 的精确贪心与外层合并

给每个节点的子叶总质量一个区间，叶子还有概率盒与固定有理权重。
对固定节点总质量，最小代价函数是分段线性凸函数：
先在每个子树的必要最小质量处付最小代价，再按递增边际权重合并可用质量段；
节点最小质量消耗一个前缀，节点最大质量截掉后缀。
最大代价同理，按递减边际权重处理，得到分段线性凹函数。
对树高归纳即可证明；空节点质量域或剩余质量无法分配必须失败。
原 positive_row 是只有一层子叶的特例。

上下界分别用所有 child/系数的下端和上端求此 Fraction LP，
最后仅做一次有向 Decimal 转换。所有权重非负，所以根最小/最大质量分别用于下/上界。
边际段按原叶序处理相同权重，避免输出依赖不稳定排序。
不能用独立 box 最优值之和冒称此共同约束 LP 的解。

式(6)的外层有18个叶子：(rho,原9个gap bins)。
每个 rho 的前8格还须满足原 G15 whole mass，全部9格满足原 G29 whole mass；
root可加入式(8)的[1-delta_s,1]，再与原count<=7上界相交。
G15约束嵌套在G29之内，故仍是同一类质量树。
两种截域的前8个 bin 字段应逐字相同；若不一致要查源，不凭近似相等混合。

## 7. 同量历史交集和最小执行规模

新的对象是 combined=F1+F2，不能把其区间拿去分别与旧1D或旧TTT单项相交。
可与实际1D结果中的 new_one_dimensional + reused_TTT 相交；
再加原0D，与同prompt原/TTT/1D的retained区间相交。
完整16prompt平均后，再交同层历史mixture，最后只作原一次全局尾和alpha转移。
任何空交集、字段错配或不完整prompt都失败；不丢prompt、不重建旧结果、不换候选。

预先固定的实现规模可为：每prompt9个terminal-count树、
8个输入bin×2个first-rho的80叶树、最末bin的2个纯count树、1个18叶外树，
合计28次上下界树优化接口，即16prompt共448次；一次接口含下/上两次精确优化。
逐count retained cells只有8输入bin×8count×9输出bin，全部原缓存可覆盖。
原9个input bins、16prompt、0..7 count、lambda500、费用和全部旧原件不变。
这不是重跑12208次CDF，也不是运行actor、模拟器或新的政策优化。

建议不可变输入为原17份JSON、原TTT result和原1D result，共19份；
源依赖继续固定 primitive/rows/plan，并给新树算法和重组代码各自精确身份。
输出保留原系数归属、每树全部叶/内部节点的实际上下极值分配及精确目标。
分配恰在节点下/上界时用L/U码，内部值用共享exact有限十进制字典；不用浮点压缩。
原约束、节点顺序和各L/U值由冻结源与原输入确定，可无重新优化地检查全部质量及目标；
另存完整规范化约束/分配SHA与历史交集。每prompt字典32KiB、完整JSON64KiB，
不机械重复数万条原概率字段；超限失败不删审计字段。接受字段仍为false。
先静审完整源/固定资源后才可唯一执行；本文不是该执行授权或已通过回执。

## 8. 尚不能由共同质量消掉的误差

一个宽 input bin 内，概率、下一状态值和物理参数仍是同一 g 的函数。
有限树只保留线性概率恒等式，并不自动保留这些非线性共变关系。
不同 row 的最坏点也可能不能同时实现；因此新界可能仍跨1。
若仍不定，下一步才针对已识别的 bin 贡献设计同一积分的有界细化；
覆盖本身不保证嵌套，须继承旧约束或交同一完整 estimand。
本页没有据16个prompt的当前结果推断全输入收益，更没有把原SGD负于static的结果改写成成功。

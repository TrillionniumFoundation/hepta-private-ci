# 时间尺度 V2 独立全文审阅

对象：4ee867f0bc6d59eaf3628ccbf59ba887da86f5e8，14567 B/215 L。
SHA256 d8ff335d085e1d212866d01f791ef20d62a9d187d693ceb4526dc79d4fa646ef。
结论：PASS_ANALYTIC_SOURCE_WITH_DECLARED_CONDITIONS；V1 的 R1 已由精确 V2 三组差分闭合。
作者为 ROOT；本审阅独立核数学和六个原源接口，未运行任何候选/参考/模型/测试。
先前由本人撰写的 moment 家族材料不在此重新标作独立审阅。

## 1. 结论、原发现和闭合

原 V1 为 a25088ae20c3ccf94296eee13ee3fadc3acfc1ce。
R1 仅涉及 §6 把累计上界的充分条件写成必要条件；原公式不需修改。
完整反例及建议替换保留在5e97cb8b1f128208f4f7bf084d531188cde57117。
恒等递推、终值-1、偶数N和逐步扰动(-1)^k h给每步误差恰h、全网格误差≤h。
因此有额外抵消结构时，eta_h既非o(h)也非O(h²)，方法仍可一阶收敛。
V2 现在准确写成“由此最坏情形累计界统一保证”的充分门，并明确允许抵消。
独立完整差分只包含标题V2、§6该一段、文末版本说明；数学公式和引用源未变。

§2–9 的主公式、常数、符号和源接口没有发现仍需修正项。
这是有域条件的局部一致性与光滑解误差结论，
不是一般HJB/BSDE适定性或HCSN全链实验证明。

## 2. 独立公式核验

1. 无噪声/零费用/λ=0/ρ>0时固定H1细分给g/(1+ρ)^N→0；
   时间族给g/(1+hρ)^(T/h)→exp(-ρT)g。g<0使两个极限明确不同。
   此反例无需模型或数值执行，也不把每次固定启动费改成h倍。
2. H_h'=1+h(ρ+λtanh v)≥1+h(ρ−λ)≥1−Kh；
   K=max(λ−ρ,0)、Kh<1给严格单调和逆的m_h^(-1) Lipschitz界。
   λ非负是这个简单下界的已列条件；本推导不另要求ρ非负。
3. 对I值X，Var方向导数为2E[(X−EX)D]；
   Phi方向导数密度因此恰为1−β(X−EX)/sqrt(1+VarX)。
4. β≥0、βL≤1使密度非负且积分为1。线段始终位于完整I盒，
   顺序单调与一致范数非扩张都成立，不需把X+δ移出盒。
   常数的Phi等于常数，因而Phi本身保持I；扣费后的rhs另须H_h(I)门。
5. 同核/同动作域/共同H_h的两个值函数经sup比较不放大统一误差；
   再接逆得到m_h^(-1)。不能在两次比较间重估两个不同客观核。
6. 对v≥0，令s=sqrt(1+v)，v/2−(s−1)
   =v(s−1)/(2(s+1))=v²/(2(s+1)²)∈[0,v²/8]。
   原稿的余项恒等式和1/8常数正确。
7. 代入mean余项r1、Var=hΓ+r2后，Phi
   =u+h[(∂t+L)u−βΓ/2]+R，且
   |R|≤[C1+βC2/2+βC_Q²/8]h²。
   Var≥0与Var≤C_Qh都须先成立，不能从I有界单独推出后者。
8. uniform-a余项经过sup仍至多C0h²；H_h(u)=u+hf(u)精确，
   候选PDE的号因此为V_t+sup_a{L^aV−c_a−f(V)−βΓ^aV/2}=0。
9. 扩散的Gamma为|sigma^T∇u|²；
   跳跃生成元的线性补偿项在L(u²)−2uLu中消掉，只余跳幅平方积分。
   这不把确定性撞边/reset变成有限强度随机跳跃，也不替代边界条件。
10. 给定同域光滑PDE解，局部逆残差≤C0h²/m_h。
    与非扩张比较合成e_k≤m_h^(-1)e_(k+1)+m_h^(-1)C0h²。
11. 若另加实际输出误差≤eta_h，最直接递推含+eta_h；
    m_h≤1允许保守放大为+m_h^(-1)eta_h，原级数正确且略保守。
12. K=0时sum_(j=1)^N m_h^(-j)=N；
    K>0时该和=(m_h^(-N)−1)/(Kh)，没有漏乘m_h或少一步。
    固定T与h=T/N时m_h^(-N)→exp(KT)，终端误差项按实际范围保留。
13. 固定策略PDE给(∂t+L)V=f(V)+c+βΓ/2。
    Itô的dY漂移因此为正的该式；常用−dY=Fdt−…的F为负的该式。
    compensated jump的二阶可积/Itô域与控制可预测性仍是外部条件。
14. 纯扩散W=exp(−βV)有L^aW=−βW L^aV+β²WΓ^aV/2，
    W_t=−βWV_t。负因子把sup变成inf；
    W_t+inf_a{L^aW+β[c_a+f(−logW/β)]W}=0，符号正确。
15. f=c=0恢复W_t+inf_a L^aW=0。
    有限跳幅时Lexp(−βV)含完整exp(−βΔV)余项，不能以二次项完全抵消。
16. 即时停止障碍max{G−V,V_t+sup continuation}=0的号正确，
    但真实有时长的终止查询须先建转移/费用或半Markov合同。
17. 固定终端mean-variance预承诺与按同一滤过嵌套Phi不同；
    固定报告凸子问题与encoder/model/kernel/decoder同时训练不同。
    稿件保留这些条件边界，没有把节点gap升级为整个政策gap。

## 3. 六个精确源的接口核验

| 原件 | Git blob | 核查位置/结论 |
|---|---|---|
| joint moment consumer | 9c129fb4539b2fa2296596a12266810f8cb750c0 | _moments/_phi_point/enclose；mean−β(sqrt(1+Var)−1)，费用在Phi后进入原inverse |
| Arithmetic | 2c01e690377be3a1c3eb104b18a66fda74d09bd1 | slope=1+rho+lambda*tanh；inverse保留原P256程序，未提供任意h |
| M9 constants | 7d7bf149a0492c24849bdfc3a28a302202d7a437 | DELTA=1、盒[-9,0]；rho/lambda/beta是原binary64词的精确有理数 |
| ClockOrgan | d2abaebc56688a8695b4cabc3d2fe5634fb73208 | observe/terminal_query完成路径都逐fast/slow step(elapsed=1)，query不是纯读 |
| Stem | 8f8a92a1b9516e702660f2f103d491989348666c | 内部dt由preactivation产生；elapsed仅memory/physical_time，cursor仍逐step增1 |
| codec | 5ce8156988b1397700971007abecfa93975f8b19 | restore须forward_calls=2*frontier、两core cursor/time与unit frontier相符 |

Stem的memory drive使用本次更新后的末层boundary前4通道；
elapsed=0也不会跳过输入投影、所有层renewal或readout。
因此把外部elapsed缩小不足以产生整套受控小步生成元。
上述每event两核是完成路径；失败中途不能用完成counter推定无既发调用。

原P256程序冻结了常数和整数运算；数学h族需要新版本、新误差预算与实际验证。
本文没有修改旧DELTA=1、原预算，或把旧普通测试解释为连续极限验证。

## 4. 明确保留的前提与未交付项

- I和H_h(I)的盒门针对精确/近似/比较所有值；不得靠裁剪掩盖不变域缺口。
- h>0、N=T/h为整数；全局界固定有限T、统一C1/C2/C_Q。非零终端误差须另满足所声称阶数。
- 同一完整可观测状态、同一客观核、同一动作族与函数域；反馈适应同一滤过。
- 光滑解存在、比较域、Itô可用性均被假设，没有得到一般退化PDE适定性。
- Var/h重新标度的另一h族可有不同极限；接受的是本稿明确给出的未重标Var/h族。
- 真实自然校准、物理时钟、价格、控制取得、机器向外误差未由本peer新证明。
- 文献[1–3]仅保留原稿的历史背景引用；本次未重新审计外部论文，也不以其替代上述推导。
- 0 AST/import/求根/模型/测试/provider/refs；只做文本、元数据和上述手推。

## 5. 身份与交付

V1、V2、R1、三hunk完整差分、六原源全文均随独审包保留。
正文共17项公式核验和6项源码接口核验；并非执行资格数量。
V2最终接受只限本文声明的条件，不授予机器部署、科学重跑或旧源身份迁移。

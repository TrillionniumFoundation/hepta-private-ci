# Native379 fuel 优化独立源审：整数等价、缓存与步骤界

## 结论与权限

对已固定的优化器、证明和静态形状检查器，本轮未发现数学或内存布局阻断。
这一结论是源级、有前提的：优化器必须以完整已绑定旧Core为输入；生成后必须
逐对象核17个继承函数及新7个函数的实际块/调用/循环限制。新Core尚未由本审读取，
不能把本文当作生成回执、Core verifier通过、SDK资格或真实379候选接受。

本审仅读取Git源与旧Core JSON结构，未调用优化器、作者、检查器、参考或病例，
未执行H、Core parser/verifier/compiler、VM/native、模型或数值目标。

## 1. 本次直接读取的身份

- optimizer：11497e0a3f2925fba360a474879b73147b567132，
  19223B / c1b121bdc074b03185f15119ee0660d898270b068af72c22db950dc9280289c1。
- 作者证明：5609467b1f4fd699f43b6303e7b4bcc065245d54，
  12079B / a17645b3c5789d280d392939a42ed7ca29641b6db19da3e364ca8ee6ae6611f3。
- 静态检查器：d8e5ec2b72ae28820c5c05abba0b559324899b96，
  10318B / c0e220c1f65ef5dade417d15dcf8e00151df87ac13c3875fd2a8e102ca5c8d63。
- 旧Core：f639256ac57c064268362f8798e5070fe464d56a，
  449248B / 671d8b2aa779b0eb3e794e567949a519250e72071a8b6568374c57a5f9bae4c8。
  全文件原字哈希已独立核，不只采用作者报告的摘要。
- 固定329f的hepta/hia_program_runtime.py：
  fc63fc236a4cbf56e4445c6b7e14ffc5e08feae4，
  30899B / db118314608168799a0d2c1210cec04ba38981a329e8da6cf4debcd07b267aa0。

旧Core的field_structure379、protected_row2432、decode32/64、
save_comparison2432及各循环/调用结构已经直接对照。
本审不是未来新Core全部生成对象的独立复核。

## 2. 中心对称合并并没有删除48列或改变绝对包络

旧field_structure379检查candidate/current/parent均有限且两logit行数值中心对称；
两个零符号可不同，但数值必须为0。candidate/current旧48词仍逐bit相同，
parent旧块不被错误要求等于current；parent posterior仍是数值0。

设第二行权重w_j，第一行为-w_j，行方向s=(-1)^sign_bit，K=1223。
原两项s*h_j*w_j和-s*h_j*(-w_j)在精确实数上相同。
把同列合为t_j=2^K*2*s*h_j*w_j，仅消除同值重复乘法。
令P=Σmax(t_j,0)、Q=Σmax(-t_j,0)、M=2^K*mu、D=2^53-99，
旧保存左右整数是
  L=D*P，
  R=D*(Q+M)+99*(P+Q)+196*D*2^149。
新正项向L加D*t、向R加99*t；新负项仅向R加(D+99)|t|=2^53|t|。
margin和完整TINY另加到R。于是每一行L、R完整整数均保持，
不仅最终布尔保持。数学不通过也继续计算其余行，没有删掉负结果。

新main仍先检查原148864B输入和231296B输出、全部header、row ordinal/reserved。
354行、48列、379计账、完整355比较记录和原父预算没有减少。

## 3. 2^32冗余累加的局部证明

取B=2^32。53×24bit乘积中，m=m0+B*m1，m0<B、m1<2^21、n<2^24。
u=m0*n<2^56，v=m1*n+floor(u/B)<2^46；
三个digit u modB、v modB、floor(v/B)给出完整m*n，没有丢高位。

D=(B-99)+B*(2^21-1)。timesD的每步由d<B、0<=carry<D出发：
z=d*(B-99)+(carry modB)<B²，
next=d*(2^21-1)+floor(carry/B)+floor(z/B)
    =floor((d*D+carry)/B)<D。
所以所有checked u64加乘安全，末carry拆成两digit给完整五digit乘积。
times99的carry<99、z<99B，四digit加显式第五零字也正确。
196D<2^61，先用u64形成再移149没有宿主浮点舍入。

add3/add5把shift分为whole和r∈[0,31]。
每个目标digit由低项(d_i<<r) modB与高项d_(i-1)>>(32-r)按位OR；
两者位区间不重叠，OR正是整数加法。r=0时右移32合法，高项为0。
最大有效左移31使中间小于2^63；无需借wrap掩盖这里的溢出。

add3最大shift2299，最大cell索引74；add5最大2194，最大索引73。
每bank有76cell，所以所有完整n+1个移位digit均在bank内。
每cell每次最多加B-1；保护右bank最多50贡献，预算每bank最多96贡献。
故cell<=96(B-1)。归一化carry归纳<=95，
cell+carry<=96B-1，安全小于2^39。38次每次处理两cell，得到完整2432位数；
最后carry必须为0，否则返回3，并不丢弃超宽位以接受。

这里的cell是权重B^i的u64容器，不能把它误读成权重2^(64i)。
归一化后才把两个32-bit digit组合成普通u64 limb。

## 4. 解码、负零及拒绝顺序

固定329f runtime第238–242行明确：int.shl.checked检查的是shift count，
左移结果按目标宽度wrap。因此(u64 raw_h<<1)==0恰好对应+0与-0；
这条零检测可以跳过原decode64的零输出，而不会接受其他raw字。

非零h先验证原range及后24列非负门，再读取缓存权重并决定是否跳过零乘积。
即使w_j为0，非法h/NaN/Inf/超界值/负posterior输入仍被拒绝。
margin继续原decode64(policy1)，RMS继续原decode64(policy2)严格正；
原format状态1且buffer不动，unsupported状态2且全buffer discard。

decode32把两个零符号都归一为sign=0、mantissa=0；这保证预算的符号分拆正确。
unsupported时scratch及当前未完成行的写序可变，不能宣称非零状态整buffer旧新相等。
原成功完整输出相等与同artifact两role的VM/native parity是不同合同。
原计划中的discard病例不能借此跳过正常SDK的prepared expected全观测比较。

## 5. 原parent预算不被重锚

数值中心对称把原两logit成本变成2R_j|w_j-p_j|。
异号时两个绝对值都加正bank；同号时大幅值加正bank、小幅值加负bank。
有限F32绝对raw word序与绝对数值序相同，包括±0都映到0；相等精确相消。
每列正和>=负和，因此总P>=Q，原sub2432不会发生错误借位。

预算仍包括parent old与current old不同的成本，绝不把parent替换为current。
单项格点shift最大2045+253+1=2299。分别对两bank使用
2ΣR_j(|w_j|+|p_j|)上界，得到<2^2383，不用相消后的较小cost来证明中间量。
保护R的margin主导界<2^2302。两者严格小于2^2432。
右预算阈值第19limb置512，是2^(64*19+9)=4*2^1223，原<=语义不变。

## 6. 缓存和完整写集

- 左bank [128,736)，右bank [736,1344)，每次row/budget清零152个u64。
- normalized L [1648,1952)，R [1952,2256)。
- decode临时区3200、3224、3248，分别占24B。
- 48条缓存各16B位于[3328,4096)，最后一条结束于4096。
- 保存记录从4096起，354保护记录加1预算记录，最后结束于231296。

row路径不调用旧宽乘/移位scratch路径，不能以旧unused helper的写集误判新缓存。
normalize、原cmp/sub和save_comparison的业务写集均不覆盖缓存；
save_comparison仍从原L/R寄存器复制完整304B，两份记录值精确保持。
immutable readbuf不被写。正常SDK的输入/输出distinct backing要求仍必须满足。

成功末尾原zero_words([128,4096))清除bins、寄存器、decode临时区和缓存，
并将104置0、completed置1；原header/记录其余字节保持。
故成功输出完整字节等价具有明确的覆盖论证，不只是比较结果等价。

## 7. 独立检查静态步骤预算

329f invoke在调用入口、每个op、每个terminator各tick一次。
源码另有chain destruction逐节点tick，但本call graph无chain构造/销毁opcode，
不能把它计漏到本图，也不声称所有HIA程序都只需这三个计账位置。

旧固定对象可直接按块计算：
zero_words(n)=10n+7；load_word32=16；decode32<=41；decode64<=62；
copy2432=464；sub2432=811；cmp2432<=502；save_comparison2432=952。

为避免只相信作者手算的精确新计数，本审进一步使用checker较宽的每块cap：
add3<=69，add5<=93，normalize<=1245。
把callee上界递归加入每个新块，可得：
- protected_row<=21690，仍小于作者采用的24000；
- parent_budget<=26406，仍小于27000；
- prepare_coefficients<=4523，仍小于4600；
- 原field_structure全分支上界17364，小于18000；
- 主循环每行本地最多56，小于64；
- 完整输出和最终scratch清零合计294094。

例如保护行的保守合成式为
1+1610+257+48*350+4+2502+516=21690。
预算为1+1533+48*430+4+3712+516=26406。
这些是读取源码后按计步规则的解析上界，没有生成或执行新Core。

沿作者更宽的分项门，
354*(24000+64)+355*1000+27000+18000+4600+1000+294094
=9218350<9250000<10000000。
这是条件于生成后block cap/loop/call检查通过的单case fuel界。
不代表21病例或42次VM已经完成，也不提供wall/CPU/编译时间保证。
完整Core实际派生审查仍需验证24函数、17旧对象、5个有界循环、无exports及完整7新函数。
checker自述semantic_review_still_required是正确边界：结构cap本身不是语义证明。

## 8. 后续不能省略的门

本轮未签新generation owner/传输或最终source freeze的执行资格；
作者随后提交这些控制源时应另行绑定。本审三源的结论不覆盖未读版本。

后续正常步骤仍为：固定旧Core原字→一次IR转换→新Core全字读回与derived审查
→fresh metadata→Root唯一准入→原21固定例、2compile/42VM/42native。
原helper溢出oracle和unsupported discard范围不变，不能提高10M fuel或跳过baseline。
原完整VM/native return、prepared投影、独立支持域输出哈希和原stderr/stdout
必须按各自真实可取得的证据保存。hash观察不自动等于raw backing buffer custody。

本次没有真实379数组、模型或候选接受权的新增证明，没有parent/current新绑定，
没有收益、完整NDU或生产安全断言。

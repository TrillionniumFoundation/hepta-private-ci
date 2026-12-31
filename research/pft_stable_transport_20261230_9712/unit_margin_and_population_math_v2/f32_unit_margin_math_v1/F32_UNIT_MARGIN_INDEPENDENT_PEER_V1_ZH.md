# F32 单位 margin 与单调扩展量化：独立数学审阅 V1

## 1. 来源、范围与结论

原稿 `F32_UNIT_MARGIN_BOUNDED_INTEGER_REDUCTION_V1_ZH.md` 已全文读取，4819 B，SHA256 `4c6848af7eed1a2ba8a78c56fc45ead3bc38b3d7e9f9c3d868409d1d1aae2163`。原目录 `/dev/shm/pft971240-f32-unit-margin-theory-v1/`，Library `libfile_fde3_f-7444d63de6908191a004e01d11fab6ae_8da960a3c0b48191a74898256d846263`。单调扩展为主线程随后在任务消息中提出的新 lemma；本peer将其单列证明，不修改原4819 B稿，也不把它冒称已发布原稿的一部分。

**原两个定理、clip后的有限移位构造及新增单调扩展 lemma 均未发现数学错误。** 结论只针对两个保存 finite binary32 精确实数值的 a−b≥1；非有限须独立拒绝。没有运行数值测试、旧数组、模型、Core、HIA或solver，也没有构建新实现。

## 2. 大幅值分支

令 H=2^23，若 max(|a|,|b|)>H，a−b≥1⇒a>b显然。反向若a>b，跨零时差为两幅值之和且大于H。对同号不同值，取较大正幅值m>H，较小幅值至多为m的朝零前驱。在(H,2^24)内部间距1；更高binade内部及首项朝零的边界间距都至少1。因此两数差至少1。

严格大于不可改成≥：a=H、b=H−1/2均为F32而差只有1/2。H的幅值编码是0x4b000000。分支判断可用unsigned magnitude，但其中a>b必须是原有限数值次序，不是原始raw word直接unsigned比较；负数raw次序会相反。两个零和相等大数都不产生误通过。

## 3. 有界分支的充要性

令Q=2^24。floor(Qa)−ceil(Qb)≥Q⇒a−b≥1对任何实数成立。反向使用F32性质：若a−b≥1，则|a|+|b|≥1，至少一端abs≥1/2；该端点必为normal且指数E≥126，所以Qx=σ(2^23+M)2^(E−126)是整数。

若Qa整数，则Qb≤Qa−Q右端为整数，等价于ceil(Qb)≤Qa−Q；若Qb整数，则Qa≥Qb+Q等价于floor(Qa)≥Qb+Q。两端均整数、差恰为1、负数、signed zero均被包括。|a|,|b|≤H主要保证后续位宽，取整等价的关键仍是成功时至少一端在Q网格。

符号方向不可改：η=2^-149时，a=1,b=η得到F=Q、C=1，正确拒绝真实差<1；a=−η,b=−1得到F=−1、C=−Q，也正确拒绝。把微小端点改到另一侧，a=1,b=−η或a=η,b=−1，则对应整数差恰Q，正确接受真实差>1。这些是书面恒等式，非执行结果。

小分支F,C∈[−2^47,2^47]，差闭区间包含正端2^48，不能说严格小于2^48。偏移B0=2^47后A=F+B0、D=C+B0属于[0,2^48]，A≥D+Q与原式等价，D+Q<2^49。正端2^48本身需要49个unsigned位；u64足够，“48位化约”不表示48-bit容器刚好足够。

## 4. clip、subnormal和两支有限移位

量化专用幅值先clip到编码0x4b000000，保留原符号；原finite与large判据仍看未clip编码。解码clip后E≤150，且E=150强制M=0。令e=max(E,1)，T=M（subnormal）或2^23+M（normal），则Q|x_c|=T2^(e−126)。subnormal必须e=1，否则会缩小一半。

e≥126时l=e−126∈[0,24]，L=U=T2^l。若e<150则l≤23、T<2^24，所以结果<2^47；e=150时T=2^23、l=24，恰2^47。该关联不能用彼此独立的最大E/M代替。

e<126时r=126−e∈[1,125]。r≤23按通常商和余数；r≥24时T<2^24意味着floor=0，ceil只看T是否非零。因此r_c=min(r,24)、L=T shr r_c、R=1{T≠L2^r_c}、U=L+R仍给精确floor/ceil。

先形成l=max(e,126)−126和r_c=min(126−min(e,126),24)，再执行两支，可保证减法非负且所有移位在[0,24]。e小则未选左支l=0；e大则未选右支r_c=0，余数指示0。不能先做越界或负移位再靠select丢弃。

负号时floor(−u)=−ceil(u)、ceil(−u)=−floor(u)，所以F=−U,C=−L；非负时F=L,C=U。T=0时两零均F=C=0。所有B0±L/B0±U在[0,2^48]。即使原值是非有限或大幅值，两支同时计算时的clip也使量化中间量有定义，最后非有限拒绝仍优先。

## 5. 新 lemma：无需最终大幅值分支的单调扩展

固定C0=0x4b000000、Q=2^24、H=2^23、B0=QH=2^47。对raw magnitude m，令m_c=min(m,C0)、d=max(m−C0,0)，x_c为保留原符号的clipped值。定义

    F_ext(x)=floor(Qx_c)+σQd，
    C_ext(x)=ceil(Qx_c)+σQd。

d=0时就是原小分支。d>0时x_c=σH，所以两者相等，均为σ(B0+Qd)。等价地，定义实数嵌入Φ(x)：inside为Qx，outside为σ(B0+Qd)；则F_ext=floorΦ、C_ext=ceilΦ。

**Lemma。对全部有限binary32，a−b≥1当且仅当F_ext(a)−C_ext(b)≥Q。**

证明分两部分。两端inside时使用第3节定理。至少一端outside时，第2节已经独立证明原判据等价于a>b；下面证明新整数判据同样等价于严格数值序，不能只用“单调”二字代替单位间距：

- 同号且两端outside时，每增加一个正幅值raw格，嵌入幅值恰增加Q。不同有序值至少跨一格；负号时同时反序，差仍至少Q。
- a为正outside、b为inside时，F_ext(a)≥B0+Q，而C_ext(b)≤B0，差≥Q；a为inside、b为负outside时，F_ext(a)≥−B0、C_ext(b)≤−B0−Q，同样≥Q。该论证包括inside值恰在±H边界。
- 正outside与负outside跨零时，差至少2(B0+Q)>Q。一个outside、另一个inside但异号的情况已经被上一条更强的区间界覆盖。
- 扩展Φ在所有有限数值上保序：inside为Qx，正outside继续递增，负outside继续反序，并跨边界至少Q。因此a≤b时floorΦ(a)−ceilΦ(b)≤0，绝不达到Q；相同数值与两种零也包含在内。

于是所有情况闭合。该证明依赖原大分支的浮点间距事实及inside网格定理，没有用待证整数门循环证明自身。主函数可以用统一的扩展整数比较代替最终原order-key选择，但仍需原始nonfinite拒绝。

## 6. 扩展位宽与单scalar helper条件

对全部raw编码（不仅finite），m≤0x7fffffff，因此d≤0x34ffffff<2^30。有限时上界更小，为0x347fffff。令Lmax=B0+Qd，则

    |F_ext|,|C_ext|≤Lmax<2^47+2^54<2^55。

使用B=2^55偏移，A=F_ext(a)+B、D=C_ext(b)+B均为正且小于2^56。由于d为整数且d≤2^30−1，

    D+Q≤2^55+2^47+Q(d+1)
        ≤2^55+2^47+2^54<2^56。

所以A≥D+Q全程可用u64。d左移24小于2^54，偏移加减在全部raw输入上都不wrap；最终拒绝的NaN/Inf也不会令未选分支先失败。

unsigned实现的d应先做max(m,C0)再减C0，使减法执行前已非负。数学表达max(m−C0,0)不能直接照搬成“unsigned wrap减法后取max”；那会在m<C0时把负差变成很大的正值。

本lemma成立后，可定义一个参数为raw与明确floor/ceil mode、返回单一biased u64的helper，main两次调用分别取a的F_ext、b的C_ext，再加Q比较。mode只用于选择本来已证明正确的floor/ceil；负号时必须交换幅值floor/ceil后恢复符号。此处仅是接口条件，不是已写Core，也不承诺总操作数达标。返回(F,C)两个结果则不符合当前单scalar profile。

## 7. 所需opcode及现有profile的静态边界

本审阅沿已完整读的原v8 opcode目录（SHA1919cdb0d4d55dc392ab3c97baa446260e140eedb1f41988740c068a1de11c81）与scalar-call profile/guide，不做新工具探测。

目录确有int.cast、int.shl.checked、int.shr.checked，profile接u64/bool等unsigned scalar，故没有看到“没有这些opcode”的明显阻断。但有三个必须落到真实源码的条件：

1. checked shift 两操作数须同整数类型，结果保持该类型。T及d必须在可能超u32的左移前已提升到u64，shift量也须匹配；数学上的u64范围不会自动触发IR隐式提升。
2. 两个checked shift在目录中显式具有trap effect；checked cast也按mode要求trap。即使范围证明说明运行时不会触发，函数effects仍须符合静态opcode及callee effect合同，不能直接复制旧比较器effects=[]。
3. 当前scalar-call profile限每函数单scalar结果、2–4个可达直线函数、64源码ops及256展开ops。u64足够不等于实际新程序已经满足这些结构、producer whitelist、机器text/栈/路径或proof预算。须先写并固定新Core再实际计数，不能扩profile来宣称已通过。

此静态检查不确认某具体int.cast mode拼写或已部署backend对全部shift组合的接纳；目录的存在性不能代替真实Core admission、精确ELF refinement及后续实际验收。

## 8. 不可扩张的范围与活动

固定阈值1是必要范围。例如把同一个Q判据改去测试阈值1/2会失败：a=1/2−2^-25（紧邻1/2下方的F32），b=−2^-25，真实差恰1/2，但Qa=2^23−1/2、Qb=−1/2，floor(Qa)−ceil(Qb)=2^23−1<Q/2。这个书面反例不否定单位margin定理，也不要求新增测试。完整KL振幅、平方范数和1/5000保护阈值没有因此被实现。

当前只有原稿与新增lemma的数学peer及现有合同静态核对；新Core生成、测试、模型、旧数组、SMT、编译、HIA、native、Git均0。源码快照、SHA、JSON和Library保存属于实际metadata工作，不宣称0计算；metadata I/O与CPU未单独测量。原4819 B稿保持原字节；扩展来源明确是后续主线程任务消息。

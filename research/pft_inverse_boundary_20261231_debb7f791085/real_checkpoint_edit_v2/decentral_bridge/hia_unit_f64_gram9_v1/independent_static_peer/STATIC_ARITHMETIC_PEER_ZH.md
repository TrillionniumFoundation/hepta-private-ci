# odd53/shift124 unit Gram9：独立静态算术审阅

完整读取 make_f64_unit_gram9.py（19082 B，SHA256 fa404d638d1b8ce8a706c3289e678084fedbc55ed41bbe46151c5d8cc533720a，Git blob 082394a66cc4deae693e1d742f5f197da2f20cee）。未运行生成器、HIA verifier、编译器、native 或 Gram。本文未重新读取被引用的 core_author_reference.py 或 byte ABI，也未逐项审查生成后的 Core。因此以下是给定作者 API 语义成立时的源码算术审查，不是 HIA 准入结果。

## 输入域和乘积

入口先检查 m=1..32、k=1..33、精确输入长度与46656B workspace，然后完整扫描全部 packed words；这期间没有 workspace store。零必须整个 word 为0。非零 odd 取53位且须为奇数，shift为0..123，sign位60，61..63必须0。shift≤71时 odd<2^53 已保证 odd·2^shift<2^124；shift≥72时额外 odd<2^(124−shift) 给同样结论。

两段 mantissa 是31+22位。p00、两个交叉积及carry均在u64范围，四个base2^31 digit表示精确53×53位积；最高digit<2^13正确。耦合输入界进一步给整个移位乘积<2^248。whole=floor((shift1+shift2)/31)≤7，bits为0..30。任何非零scatter只允许落0..7；TERM8应为0，越界非零量被拒绝，没有静默截断。

按digit升序scatter时，前一高段只占当前槽最低bits位，后一低段在这些位上为0，故OR等于加法。高段写入的下一槽尚未被更早项使用。零digit跳过不会抹去前一高段；每次producer先清空TERM9槽。digit<<bits最多61位，所有移位距离在0..31，均未触及u64位宽。

## signed magnitude累加

同号加法每digit至多2·(2^31−1)+1，u64安全，carry仅0/1。异号先自高位确定较大绝对值，然后做逐位借位；中间差在[−2^31,2^31−1]内，i64安全。相等时九个limb和sign同时清零；不等时结果非零，使用较大数的符号。main跳过零乘积，producer成功又保证TERM非零，因此accumulator的省扫描前提在主入口路径成立。

m≤32时各项绝对值和<32·2^248=2^253，故第8 limb（从0编号）<32。9×31位容量足够，这个最高digit门与已声明单位权重域一致。它不扩展成任意权重或任意279位输入的通用接口。

## 布局与限定

canonical区为sign[0,560]和magnitude[561,5609]；MANT[5610,5675]、quotient[5676,5708]、remainder[5709,5741]、sign scratch[5742,5774]、PRODUCT[5775,5778]、TERM[5779,5787]互不相交，最后44个word仅作为已清零余量。每row的上三角t从0开始并核k(k+1)/2，适用于当前k的紧密布局，unused canonical槽保持0。

上述保证依赖两个内部helper只经主入口调用且不另行export。任意sgn/索引/损坏workspace不属于helper独立公开输入域。主入口参数拒绝发生在首写之前；内部乘积/累加错误可能发生在写入之后，不能把“所有非零返回”概括成“不修改workspace”。

未独立确认本轮ABI alias、address-wrap、canary或status高32位映射；需要完整harness按实际冻结byte ABI另核。声明workspace大小不是整个native进程峰值内存，也不是速度证据。当前未发现需修改的算术错误，但没有任何新增实际资格通过数。

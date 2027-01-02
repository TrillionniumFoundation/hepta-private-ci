# 窄域 binary64 保持原语：单字整数 HIA 路线

这是通用数学补数保持原语的窄域实现候选。parent 限制在 [1/128,127/128]，proposal 允许规范正位字 [0,1]；输出仍在该窄域。上层必须绑定两份预测的完整模型、状态、历史、时钟和采用权限。

## 精确缩放与除法恒等式

令 D=2^59。域中正常数的指数 E 属于 [1016,1022]，含隐位尾数 M 属于 [2^52,2^53)。所以 p=P/D，其中 P=M·2^(E−1016) 是小于 D 的整数，移位只为 0..6。只对已检查的 parent 和搜索中点使用此缩放；proposal 可以是 subnormal 或端点，只按有序位字夹取。

允许整数 2≤d≤2^32−1，β=(d−1)/d。设输出 q=Q/D，则
q≥βp 且 1−q≥β(1−p)
等价于
L≤Q≤U，
其中
L=ceil((d−1)P/d)=P−floor(P/d)，
U=floor((D+(d−1)P)/d)=P+floor((D−P)/d)。

实现不形成 dP 或 dD。因 0<P<D，所以 0≤L≤P≤U≤D；所有中间量都能用 u64 表示。没有大整数、69 位乘法或浮点运算。d=1001 对应 β=1000/1001；d=2000 对应 1999/2000。d 是显式政策输入，不能在采用前私自改变容许损失。

## 网格最大性与有界成本

MIN_BITS=0x3f80000000000000，MAX_BITS=0x3fefc00000000000。正 binary64 字与值严格同序。在 [MIN_BITS,parent_bits] 寻首个 numerator≥L 的字；在 [parent_bits,MAX_BITS] 寻末个 numerator≤U 的字。parent 保证两段都有解。

全域元素数小于 2^55，每段二分至多 55 次，总共至多 110 次 numerator 比较。下段中点为 lo+floor((hi−lo)/2)，上段为 lo+floor((hi−lo+1)/2)。实现还检查下段 55、总计 110 的循环界；异常越界在写输出前返回预算错误。mid+1、mid−1 只在 lo<hi 的步骤中求值，因此都在有效域。计算 select 的两个整数分支也不会引起溢出。

将 proposal 按字夹在两个端点之间，得到窄域中离 proposal 最近的可行点，也位于 parent→proposal 线段。可行输入和再次投影都逐位不变。计数是源层比较次数，并非机器指令、时间或收益。

两个 HIA 函数无递归、无自分配、无外部调用；仅用借用缓冲区、整数与布尔值。所有域检查在搜索前，所有 output 写入在最终发布块。ABI alias/extent 检查属于正式 wrapper，需要独立资格。

## 每标签保持及现有评分接口

对每个二值标签 y，额外数学 NLL 至多 −ln β。d=1001 时为 ln(1+1/1000)<0.001；d=2000 时小于 1/1999<0.001。同一合法历史上的点态不等式给出相同的均值、固定子组均值及最坏 k 项平均保持界，双方尾部排序可以不同。共同 clipping 仍保留数学标签概率比率；实际 log/log1p 与归约误差需另计。

主干 safe_binary_blend.py（已读版本 77114143ae1be3422d37c57dd7b079d82ac4e387）检查实际浮点补数 fl(1−p)，固定 1999/2000，再单独处理补数舍入。本原语直接约束数学补数、输入域更窄、d 显式可选，不能声称与原模块逐位相同，也不能转移其 16 对/174 断言的结果或静默替换其生产用途。

多 baseline 的实数交集还要检查有向离散端点非空；当前 parent 非空性证明不能直接推广。跨时刻、跨版本的预算按各次 −ln β 累加，不能无限次重复整个总预算。输出保持不证明新任务正向收益、搜索净收益或权重演化成功。

## 完整字节契约

输入恰 40 字节，共五个 little-endian u64：
0 magic=RETAIN01；8 version=1；16 parent bits；24 proposal bits；32 denominator d。

输出恰 96 字节，共十二个 little-endian u64：
0 magic=RETOUT01；8 version=1；16 parent；24 proposal；32 selected；
40 minimum；48 maximum；56 β numerator=d−1；64 β denominator=d；
72 integer L；80 integer U；88 comparison count。

workspace 恰 0 字节。成功 u32=96；形状、magic/version、概率或政策域错误 0xffffffff；循环预算错误 0xfffffffc。正常拒绝不改 output/workspace，source 始终只读。这里没有 owner epoch、baseline 来源证明或采用令牌。

## 资格分层

builder 仅检查 SSA 局部引用、边参数与终结；它不是官方 HIA verifier。参考执行、官方 assemble/verify、实际机器 ABI、完整状态 owner 绑定分别记录。参考 oracle 应使用原通用整数实现加独立 Fraction 解码，而不是用候选输出制造预期。所有实际次数另列。

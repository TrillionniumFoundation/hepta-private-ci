# grid64 固定整数参考 worker 独立静审

结论：本范围无静态阻断；真实运行和验收仍由 ROOT 决定，未产生通过结果。

## 完整读取与身份

source 8e77dc638c587c9398879c599ec8af1e4d21a80b（330行16989B，SHA256 c16254910ceb0a7d1ed7ae9de7cdca8016343165fe2ea709e5e576e6fbc40256）、合同367ccf95438795e1fd7e1ce080b0e09ffbe90f59（44行）、PROCESS63dbc0106f13d1435f3ba3b6b2315225035d1ea0、CREATE71c36b2632c8bf4d9e31ad56ade3f978c9d1ce81均完整实读。
四件原字长度/SHA/Git独算；CREATE四字段和base64解码与完整source相同；PROCESS路径/末参数SHA一致，create-only保持。核记录87a8c2c7d28e63001dff3e8f965c2e6b2dcb8a51。

## 数学与先后依赖

root24初区间[0,2^28)容纳所有k≤64对应根，区间恰28次折半后宽1；mid²<2^56，后置精确整数不等式和非平方ceil正确。预先算65根，与HIA缓存root0/1后仅刷新赢家的工作量不同，但可实现同一端点值。
solve每步开始总count≤63，roots[k+1]合法；domain先严格排bool/转换。max键(lower,-index)等价最大L、并列最小index；one_gap明确排除winner，累计数学补充中的δ。
候选值分子h*k*2^24+8d*root，分母2^30；p96原F分子h*k*2^96+8d*root，分母64*2^96=2^102，换算2^72正确。候选值区间宽≤8Σd≤2^15。
gap≤2^20且上边界合法；四count各7bit、gap移28，word<2^49。源码另核gap=2^20与解包；不能误写48bit。
reference_roots独立使用math.isqrt(k<<192)，不使用候选二分。p96端点投回p24的floor/ceil检查兼容完全平方和非平方。
oracle三循环列所有a+b+c+d=64的非负解，C(67,3)=47905，16例目标766480。摘要输入counts4byte＋两signed16byte分子，保守分子绝对界<2^115，128bit可容。
候选先put/fsync，再进入原F全枚举，oracle最优值不反馈给选择。maxU−selectedL与真实regret相差至多两端参考误差，所以gap*2^72+16Σd正确；没有把该后验舍入项重复写入候选gap。
前四指定期望与线性/对称凹目标相符。其余8固定seed合64次randrange API调用，明确iid_claim=false；12拒绝精确核DomainError原因。负d例仅独立证6−4√2>0，不送合法solver。
HIA输入压包与非法-1不属本worker契约；未来必须按同16实际数组逐项核counts/gap/packed，而非只比较粗目标界。

## 生命周期与范围

固定Linux/Python3.12；source经O_NOFOLLOW、regular/nlink/≤65536B、fd前后version及SHA准入，不声称长期RO lease。新业务目录create-only。
正常PROCESS60s/256MiB/CPU100/nice5；内部AS256MiB、每文件FSIZE2MiB、CORE0、一允许CPU、nice至少5。45s是协作检查，阻塞IO靠H外层60s，不保证静态工作必能按时完成。
聚合输出2MiB、常规预留128KiB、最多32件/预期21件；已知inode/长度追加，manifest全读SHA/version并排除自身/report。完整网格只保有序摘要，不冒称保存47905行正文。
普通异常保完成candidate/oracle和active前缀；publication异常另保original_error。OS强杀或IO失败可能仅部分JSON/缺report；没有自动重训/补0成本承诺。
cost是末报告前snapshot；H日志、管理回执、flat源另计。完整验收须H终态exit0、原source/manifest/业务原件/report及全部固定工作量同时一致。
本次0AST/import/候选运行/PRNG/H mutation/ref；16成功、12拒绝、766480均是预定检查。固定d≥0网格参考不等于自然目标、一般g或HIA native验收。

# 冻结 finite_binary64 的有限域源证明：依赖与范围

对象固定为 hepta-runtime 4e0225bf4d426743ee800189d326e4d68fed0a59 的 hia/native/finite_binary64.hepta；当前已冻结副本28700 B / SHA256 9c79fd920948720c56b1f4713c17c9eb6a23ab17338ffd6394a3795ef717313b，原字节保持。[S1]
这里只读源码并作代数推导；没有解释/运行候选、生成或执行测试、SMT、Native、模型、H作业、Git或新verifier。Root报告的有限28例实际结果不作为下列全域引理的前提。

## 完整算术调用闭包

| 函数 / 原始头行 | 直接调用 | 在本证明中的合同 |
|---|---|---|
| f8 / 328 | f6、f7 | 两个有限binary64字的RN-even加法 |
| f7 / 249 | f6 | 带三低位的非负整数规格化、舍入、打包 |
| f6 / 220 | 无 | 右移并粘滞，等于精确整数或相邻奇整数 |
| f13 / 597 | f12 | 两个有限binary64字的RN-even乘法 |
| f12 / 515 | f10、f11 | 128位整数乘积及偏置指数的舍入打包 |
| f10 / 401 | 无 | u64的bit length，零返回0 |
| f11 / 417 | 无 | 128位数除以二的幂后RN-even整数的低64位 |

这是f8/f13的完整传递闭包；没有遗漏外部callee，也不包含f14除法、f9减法入口、f0调度及buffer helpers。f4的finite谓词和f1/f3的LE字节合同在先前encoder0条件证明中处理。
每个闭包函数只有scalar参数/返回及整数、位、比较、选择、分支、call，不含buffer/heap/IO opcode；在这些opcode正常语义下不改变调用者buffer。解释器/runner的工作计数、日志及资源消耗不因此归零。

## 固定字语义和剩余编译前提

本文的word语义是u64非负整数模 \(2^{64}\)；unsigned比较；右移为逻辑右移；bit操作按64位；checked shift检查的是计数 \(0\le d<64\)，左移结果仍截取低64位。
这并非由“checked”名称猜测：固定Hepta d3e2c901 的 hia_program_runtime.py::_wrap 取低WIDTHS位；int.shl.checked分支检查shift count后调用_wrap(a<<b)，int.shr.checked返回a>>b。[S2]
对应 hia_program_native.py 同样先检查计数，再发shift和narrow_result。[S3] 这项源码对应不证明实际编译链、ABI、native image保持该语义；它们继续是独立前提。特别是f13的交叉积低字、f11的跨64位取商，确实依赖截断左移，不应换成“数学结果超过u64即trap”的另一语义。
本文“总性”表示此有限word算法在输入域内没有非法shift/算术trap且控制流终止。原VM的fuel、调用深度、时间、内存或外部终止仍可产生单独的budget/异常结果；没有宣称给定墙钟上限内一定完成。

## 数值定义

有限字w的符号位为s，原始指数E∈[0,2046]、fraction为F∈[0,2^52)。令 \(e=\max(E,1)\)，\(m=F+2^{52}\mathbf1_{E>0}\)，则绝对值恰为 \(m2^{e-1075}\)，\(0\le m<2^{53}\)。
非负数的RN-even整数记为 \(\mathcal R(x)\)：q=floor(x)，当余数>1/2，或余数=1/2且q为奇数时加1。
binary64 RN-even按整数精度定义：小于最小normal时舍入到 \(2^{-1074}\) 的整数倍；normal先确定binade，再舍入53位significand；进位到 \(2^{53}\) 时指数增1；超过最大normal指数时按RN overflow规则返回相应无穷。该定义也明确了max-finite上方半ULP的tie向下一binade进位。
有符号零另按IEEE加/乘规则处理；本文逐分支给出。NaN和无穷作为输入不在f8/f13的有限域合同中；encoder0入口在每次调用前检查finite。本证明没有补写其直接非finite输入的传播语义。

## 阅读顺序

MULTIPLY_WORD_PROOF_ZH.md完整处理f10/f11/f12/f13、零乘积、次正规与overflow。
ADD_RNE_PROOF_ZH.md完整处理f6/f7/f8，重点是jam后相减可能丢失信息的边界：只有丢失发生时取消最多左规格化一次，三低位足以保持RN；不把sticky当成精确尾数。
在明确word语义下，两份证明给出有限域源级结论。没有发现该域的源码反例；这不是机械验证完成或机器lowering已证明的声明。

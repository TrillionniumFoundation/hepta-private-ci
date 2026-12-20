# 原生宽整数辨识：独立静态复核

结论：最终源码的算式、边界、全量输入验证后写入、符号累加、负半格舍入和 helper 来源顺序没有发现阻断。此次仅阅读和解析源码；没有生成 HIA、构建、加载库或调用 native，也没有生成学习/确认样本。PASS 是固定源码的静态结论，不能替代后续真实编译和 38 次原生夹具。

## 算术与写入

- f0 先检查 workspace/output 恰长、计数/版本/先验范围，再检查 source 恰长和所有行。状态各坐标先受界，之后才求平方和，避免任意 i32 值直接平方求和的溢出。晚到的非法行仍发生在首次输出写入之前。D=0 通过每行 T 与 Z 的信息标记检测，HOLD 和拒绝没有任何 buffer 写入；成功路径只有 output 被写。
- R、norm、dot/cross 及其取负在已证明 i64 界内。T*dot、T^2*norm 和完整 N 没有先用 i64 求积：helper 流式把 scalar 与小乘数扩为 8 个 u16 limbs。小乘数不超过 2^25，逐位乘加不超过 2^41-1。
- D<=2^81，|N|<=18*2^86<2^91，前缀绝对和也服从该界。2|N|、1537D<2^92，所以 128 位 magnitude 中没有被忽略的高位 carry。内部 helper 是这个闭合入口的组成部分，不是任意 128 位输入的通用算术 API。
- f10/f13 从低位向高位扫描，只在当前位不同时覆盖比较值，最终保留最高不同位的正确大小关系。f11 的 add/sub/反向 sub 分支与 carry/borrow 逻辑一致，所有预先计算的支路中间值也有界。
- f12 同号相加；异号先比较 magnitude 再减小数；相等时 sign 与 magnitude 同时归零。signed-cancellation fixture 对应合法 canonical zero。
- f14 对相同负号反转 magnitude 比较，等号通过；f15 用上偏 midpoint 求满足 2N >= (2k-1)D 的最大 k，以区间下界作默认截断。因此包括负半格在内都向正无穷取最近点。界内比较次数不超过 lambda 9、omega 11。旧固定 emitter 的 int.cast 使用 wrap，负 i16 O 与 i64 sign 的低字节编码匹配 ABI。

## 来源顺序与执行证据

初读发现 build.py/verify_native.py 在外部 capsule 检查前执行 source_capsule.py。最终版本已经修复：stdlib 首先检查 manifest bytes 的外部 SHA256，再从这个已核对象取 helper 条目，核对 helper bytes 的 SHA256 和长度；compile+exec 使用同一 verified helper_bytes。随后完整 11 源 closure 与独立 7 源 reference gate 保留。该项收口已完成。

其余 helpers 从 capsule 已核字节 compile，不读 pyc。构建入口要求固定 clean compiler revision、B3 和 driver 身份，且记录导入来源；依赖 root 外层已发布冻结入口与实际 launcher 的来源记录。进程入口不能凭自身内部检查证明自己在启动前被验证，外层 pin 仍是必要证据。校验失败发生在内部 try 之前的启动阶段，应由外层 LAUNCH/stdout/stderr 保留，不能只依赖 BUILD_RESULT。

native caller 记录前后 source/output/workspace 和完整左右 guard，调用计数在进入 native 前增加；检查返回值、guards、source/workspace 不变，以及 HOLD/reject 全零写。成功还核 canonical header/sign；固定 oracle 逐字节比较完整 80 字节输出。

verifier 先恢复和核定 native/ref/build 来源，然后执行 15 valid+23 invalid frames。每个 native 调用先产生实际结果，之后独立 physical-unit Fraction oracle 才算期望；38 次中应有 12 candidate、3 HOLD、23 reject。参考专用 ratio probes 不被算成 native 覆盖。实际次数、时间、失败、完整转录和 source-after 状态必须以未来真实输出为准。

## 解释边界

成功求得的是特定全状态、已知 drive、共享二维系数的代数残差最优网格候选；它不授权 adoption，也不保证 forward SSE、泛化、隐藏状态辨识、噪声无偏性或 RSI。D>0 时 Gram 条件数为 1，小 D 的风险是绝对信息量与 EIV；不能把算术精确等同于学习质量。

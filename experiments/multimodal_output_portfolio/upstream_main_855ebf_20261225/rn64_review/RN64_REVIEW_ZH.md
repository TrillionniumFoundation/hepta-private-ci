# RN64 原语静态独立审读：main 855ebf31

## 结论与实际范围

审读固定提交 `855ebf3181ba939eaaaecc7ef2339570c647a05d` 下 `research/wsp_continuation_20261225_3b67/rn64_primitives`。已完整阅读根代理指定的五份源码：生成器、实际 688 行 HIA、资格驱动、独立 Fraction 参考与固定案例生成器；另读原算术证明、准备说明、既有静审、README、公开结果和公开协议的执行/资源/身份合同。

在声明的有限 binary64、独立读写 buffer、逐项乘后加并分别 RN-even 的范围内，未发现这五份实现的具体算术或状态码阻断。已有实现值得复用：无需为相同有限加法、乘法、固定长度点积再写另一套软件浮点。但这不是本次重新资格通过，也没有把有限用例变成通用编译器证明。

本审查没有导入任何研究模块，没有运行生成器、Fraction 参考、Core、编译器、SMT、ELF、模型或旧资格。只正常 Git 读取、文本审阅和文件身份哈希。没有修改源、tree、commit、ref、服务或 profile。

## 1. 固定接口

| 已读入口 | 输入与输出 | 成功合同 |
| --- | --- | --- |
| `f64_add_rne` | readbuf 16 B，mutbuf 8 B | 两个有限 binary64 word 相加，最近偶数舍入 |
| `f64_mul_rne` | readbuf 16 B，mutbuf 8 B | 两个有限 binary64 word 相乘，最近偶数舍入 |
| `f64_dot53_rne` | readbuf 848 B，mutbuf 8 B | 前 53 个 x、后 53 个 w；从 +0 开始按 i=0..52 先 RN 乘，再 RN 加 |

所有返回为 u32：0 表示写入有限结果；1 表示当前实际执行的算子遇到非有限输入；2 表示结果 RN 到无穷；3 表示输入或输出长度不符。错误时 output 全部字节保持不变。内部 NaN 空间 word 仅作状态标记，外部同一 word 仍按非有限输入拒绝。

这是受限有限数接口，不包含 NaN payload 传播、无穷算术、IEEE 异常 flag，也不承诺 FMA、BLAS、Torch 或 NumPy 的归约次序。dot 在第一个实际乘/加错误立即返回；它不预扫描后面的非有限输入。因此第 0 项溢出、末项 NaN 时必须返回 2，固定案例专门包含该语义。

## 2. 算术逐式核对

### 2.1 对齐、抵消和舍入

`shr_jam64` 对 d=0、0<d<64、d>=64 分支，避免依赖硬件移位计数取模。非零移走位只进入 sticky bit；jam 不是一次 nearest 舍入。连续 jam 可合并，因此乘法预缩位和渐进下溢之间没有增加一次 RN。

有限编码按去符号的 word 排序与绝对值顺序一致。加法扩展 significand 左移三位后小于 2^56，同号和小于 2^57；大项 h>=对齐后小项 l，因此 SSA select 两侧都先构造 checked 和/差也不触发负减法。

异号深抵消只能来自精确对齐。丢弃位非零时指数差至少 4，真正差最多需要一次左归一；奇数 sticky 代表的开区间不越过对应偶数半点。原证明没有把该论证错误推广为“任意 sticky 都可反复左移”。两个 -0 相加保留 -0，异号精确抵消得到 +0。

packer 的入口范围覆盖实际 add/mul 全部中间量，按三 guard bit 作最近偶数舍入，进位后最多再增一位指数。最小次正规、最小正规交界与最大有限值以上的 RN 溢出中点都与独立格点参考一致。该结论针对 add/mul 建立的不变量，不声称任意可调用内部 packer 三元组都有完整外部浮点语义。

### 2.2 两 limb 乘法

正规化后 2^52<=A,B<2^53，低 limb 小于 2^32，高 limb 小于 2^21。四部分积均适合 u64，cross<2^54，middle<2^33。实际 HIA 保留 middle 的高 carry：

`lo=(p00 & mask32) | ((middle & mask32)<<32)`

`hi=p11+(cross>>32)+(middle>>32)`

因此乘积为 lo+2^64 hi，hi<2^42。hi>=2^41 正好判定乘积第 105 位，移位 50 或 49 得到 53+3 位有效信息，再 OR 低位 sticky。组合字段不重叠，左移结果小于 2^56。送入 packer 的指数范围 [-1125,3070] 落在其 [-1200,3200] 前门内。

### 2.3 字节与错误原子性

实际 HIA 每个公共入口先验两个 buffer extent。所有 output store 都在完整计算之后的 success/done 块，成功索引为 0..7。dot 的输入偏移最大为 847；非有限、溢出和 extent 失败路径没有 store。这个结论依赖 HIA 的已声明 checked 整数及 borrowed-buffer 语义，并限资格使用的独立 readbuf/mutbuf；没有从这段代码推出任意跨 buffer 别名定理。

## 3. 独立参考和固定菜单

参考直接把有限 word 转为精确 Fraction，使用正有限编码格点的单调性二分找相邻值、比较精确距离、按低 bit 偶数择点。它不使用 jam/limb 算法、host float、libm、NumPy 或 HIA 输出构造预期。最大有限值以上的溢出阈值是 max_finite+2^970；到达该中点返回状态 2。dot 参考逐次调用本参考乘/加，并保留每项 trace 和首错顺序。

固定菜单为 add 203、mul 202、dot53 75，总 480。包含 signed zero、渐进下溢、正规交界、偶数 tie、溢出、长度拒绝、后段非有限以及先溢出后 NaN。有限 body 可以溢出，不能将 448 个有限输入 body 描述为 448 个成功写值。LCG 是固定常数展开，未读模型或标签来挑例。有限菜单仍远小于整个 word 输入空间。

## 4. 已保存结果如何解释

本次直接阅读的 `PUBLIC_RESULT.json` 报告：

- 原 job `1a2afd9901b-d253-2ada5` succeeded、exit 0、durable/complete；
- 480 个独立参考调用，add/mul/dot 为 203/202/75；
- 960 个 Core 顶层观察、960 个 native 顶层观察；
- 参考 dot 内部乘法 3608、加法 3600；
- 模型前向、反向、owned slot 均为 0；
- wall 23.372447005007416 s，coordinator CPU 3.870200371 s；
- 95 成员私有原档 1,828,777 B，SHA256 `176d7755d768e690af9f187c0e4d37bcb9bea44d60844579d9899619611472c3`；
- native image 34,712 B，SHA256 `edc63728bf4b11434f3fd8c39a4ae2eca8bd9f81a41685ca1f98907cc54a54fa`。

这些是本轮读到的既有报告内容。没有再次取回私有 ZIP、oracle 原数组、960+960 原测量或原 job 控制面，因此本审查不称“重新逐条读回了全部原始观察”。

公开协议是明确脱敏投影，49,332 B/SHA c96e2336…；执行协议原身份为 49,407 B/SHA d9cc71a4…。两者不同是已声明的投影，不可用公开文件充当执行时原协议。公开结果同样比 README 所列原 RESULT 多了交付/终态信息，不将其哈希混用。

资格驱动以同一个 built artifact 同时作为 baseline 和 candidate 执行，因此双路观察是合同比对，不是两个不同算法间的速度或质量收益。

## 5. 不能替代独立 SafeCore 精化的具体原因

`QUALIFY.py` 在 Core admission 后 emit，并调用 encoding 再推导，再以两份 receipt 执行。源码及公开结果都明确：

`same_implementation_rederivation_is_not_independent_refinement = True`。

未请求独立 supplied-byte SafeCore lowering 的五项 SMT 证明，也没有将所有新指令的机器语义放进那套小核验证。实际 RN64 HIA 有多函数 call、循环、borrowed buffers、动态 u64 SHR/SHL 和大量操作；它不落在当前一般风险门候选的单函数、有限块/操作数、五 scalar ABI、u32 常量 SHR profile 里。

因此已有 RN64 成果不需要重造，但也不能把“direct backend 已执行这些操作”改写为“独立小核已经证明这些操作”。新 general risk gate 的 supplied machine-code/refinement 验证仍需按其独立 source、环境锁和固定计划执行。新 SHR 候选也没有宣称覆盖整个 RN64 程序。

## 6. 已确认的保全范围限制

这不影响已保存成功结果的声明范围，但未来若要承诺每次返回的完整前缀，旧驱动还有窗口：

1. QUALIFY.py 172–195 在内存构建全部 oracle。expected 返回后还要构造 observation、append，再到整个循环末尾写 ORACLE。普通已捕获异常会在 finally 尝试 ORACLE_PREFIX；硬杀、返回后 observation 抛错或存储故障不保证当前返回值已经持久化。
2. 260–268 先等待整个 evaluate 返回，再保存 EVALUATION，并在验证完整状态后读取/保存 MEASUREMENTS。本次外层没有逐次 native 返回保全器；服务内部原件是否逐条持久化不能只从这个驱动推出。
3. finally 中 ORACLE_PREFIX 与最终 RESULT 写入未各自独立 guard；前者写失败可能阻止后续可行的状态写入。成功的 480 菜单不验证所有存储故障分支。

本次仅记录边界，不改旧源码，不补跑案例，不把一般失败保全的缺口描述成原成功数值失效。若以后需要扩大保全承诺，应另起维护源和纯故障夹具，而不是重放旧 480 数值。

## 7. 给后续集成的具体建议

可复用三个有限原语的字节 ABI、独立 Fraction 格点参考、固定算序和首错语义。真正接入 LS159/Head147/full400 前，必须先声明实际模型的乘加次序、所有中间值与溢出策略、buffer 所有权、完整费用及新源身份；不能默认为原 NumPy/BLAS 结果逐 bit 等价。

RN64 尚不包含 exp/log/tanh、Bayes、NDU 隐式备份、完整 HCSN carry 或模型训练，因此它不关闭这些上层问题。现有 evidence 不需要重跑；新增接口若依赖这些原语，另行形成可审、固定的新资格即可。

## 8. 证据覆盖声明

五份指定源码逐字身份均与公开协议的 new_sources 对应；实际 HIA 全 688 行已读。额外证明/说明/结果文件在机器可读收据逐项列出。公开协议审阅限数值合同、菜单/计数、官方执行接线、资源、原始/新源身份边界；没有读取其中引用的全部平台/依赖私有源。此报告不替代主代理对新增 219 路径的整体合并审计。

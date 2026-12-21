# Raw96 R2 保存结果独立核对候选

本目录是事后只读核对源码候选。交付时仅 AST 解析，不 import 或执行三个 Python 源，不重新生成案例，不调用原 oracle、编译器、FFI、模型或评分器。须由 root 完整审阅并明确授权后才执行一次；首次失败保留真实退出、stdout/stderr 与部分 AUDIT，不覆盖或自动重跑。

## 固定对象

- 科学 publication：`569457c6228035d18fb0c4bfd80e0d13538eab03`；不随研究分支后继变化。
- 科学 SOURCE_FREEZE：243,070 B，SHA256 `bdbb9c93e789c5ae5ae465008a1376d464c769b52636553ebedc259be39171cd`，1,303 项。
- ROG 唯一 R2 science job：`1a298d9718c-d253-3c15`；原始 tool 终态、完整 stdout/stderr 原件均在归档中。
- 完整归档：10,634,636 B，SHA256 `f5b39e4988b643937cf2320418c2a565e4c24a7d2ae2674f2bb6137b605f6dd0`。
- DECLARED_MEMBERS：210,390 B，SHA256 `750b3bf5ac695e417edd53afb83897b2983263585a281bd0a028d3fed251706a`；1,138 普通文件、91,149,536 原始字节。

归档应先按这份成员表解包至新的目录；拒绝路径穿越、符号链接、硬链接和额外成员。解包只是字节处理，不执行保存源码。核对输出使用独立新目录。源码与归档全部前后哈希核验；MANIFEST 排除自身，保留失败结果。

## 数学与内存核对

`audit_math.py` 从每条保存的 96 个 u64 位串开始。全字段先检查 exponent=2047；有限值由 Python 标准库 `struct.unpack('<d', ...)` 后 `Fraction.from_float` 得到精确有理数，调用标准库 Fraction 的 `round` 得到有号 nearest-even 定点整数。它不导入原手写 dyadic/floor oracle，也不执行 HIA 位移转换实现。

严格按合同先检查完整 source/output ABI 范围与空指针、重叠，再检查 Core 长度、全96有限性、原连续域/消融零域、used、非 blind onehot、最后 remaining 快域。±0 的输入位保留在 before 缓冲；定点结果均规范为整数0。域外 remaining 返回16，不能把这当全域推理回退已经验证。

对于成功的融合 actor，读取归档内原 prepared profile 的整数 A、c 和范围，独立计算三个整数点积；逐项检查有号乘法范围、每个累加前缀的绝对界，并从全部整数系数重新求和核对 2^62−1 上界。这里不重新选择量化格式，也不解码原 F64 权重资产，不重做旧格式准备资格。

从全2048 B、0xA5 初始化和源数据独立重建七种 owned 布局，检查保存 before 的所有字节。成功只允许对应24/768 B输出窗口改变；所有 ABI/Core 拒绝均要求全部分配对象一字节不变。逐条核对完整 u64 返回、上下32位、输出字节与全部 after 缓冲；相邻和重叠状态不能仅用低32位判断。

24 target 的 gzip 日志全部顺序读取，每个 attempted 必须紧接唯一 returned，序号连续、case id 唯一、group 数量严格匹配。预期32,236次调用、64,472行、8,496成功、23,740拒绝；其中6372次成功 actor ×288=1,835,136 Linear MAC。失败的 actor 入口也计 native call，但不计成功点积MAC。

这里核对的是归档中每个实际输入及其 group/id/数量，不重新生成冻结 fixture 集，不将已保存案例变成新的独立测试样本。原 fixed generator 及其输出的来源由科学 publication、freeze、完整成员哈希绑定；该边界在报告中保留。

## 身份与实际进程收尾

`audit_custody.py` 核对1,138成员的精确集合/大小/哈希、整个 run/collector、driver、48个 owned stage 与48个 child 的闭合 manifest、实际 caller wait、WNOWAIT→Popen.wait、最后 ECHILD、完整 owner 事件次序及原始 HeptaRuntime terminal/read 回包。核对21 published源字节、记录的1,303项前后同一、48份实际包含的源/helper/compiler/profile成员。

归档没有重复全部先前 ABI/scalar/integer 资格原件或完整 compiler checkout；本核对不声称重新读取了那1,303项所有外部原文件。其完整运行时身份记录与本次物化可独立核验的48项分别报告。工具二进制身份沿用本次 ROG C2 的真实记录，不声称继承旧机器码环境；build Core/object/shared 的保存身份和 receipts 逐项相连。

R1 的 failed/1、原实际 waiter、5412个完成调用与0 actor工作另行保留。R2成功不会覆盖或重新解释R1的失败；该候选不重新编译R1或R2。

`audit_saved.py` 汇总每 target/group/full-u64 状态以及保存的 FFI 墙钟加和；墙钟只是保存记录一致性核对，审计自身耗时另计。没有新的推理、质量、整路径效率、softmax动作等同或加速结论；96→整数→点积有限组件资格不替代后继调用方的576预留、6368 admission、动作保持条件或路径级回退测试。

授权后的调用形状：`python -B audit_saved.py --bundle /tmp/NEW_UNPACKED --inventory /tmp/DECLARED_MEMBERS.json --archive /tmp/Hepta_NDU_Raw96_R2_Qualification_20261221.private.tar.xz --output /tmp/NEW_AUDIT_OUTPUT`。实际调用须由外层独立保存真正退出码和原 stdout/stderr，不能只根据 AUDIT.passed 推断工具终态。

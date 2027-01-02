# 固定边界资格规格

状态 SOURCE_ONLY，入口 qualify_integer_fp32_dyadic_mix.qualify(fresh_report)；当前 0 导入、0 调用、0 AST。
完整固定表在源码中。不得看到实际正负或耗时后改表、增加精度重试或重复旧优化。

## 固定调用

26 次像素入口，预定 16 返回、10 精确拒绝、16 次独立整数参考、203 个检查。
203 = 16×11 + 4 个特定边界检查 + 10×2 + 1 个未使用 F 输入检查 + 2 个总检查。
每个调用先挂原始输入类型和值、fresh pixel journal，返回和错误先留存再断言。
正常及预期拒绝分别保留；不是将预期拒绝改写成函数正常返回。

正常表包括：
1. Z_SIGNED：-0/+0 的混合，输出 +0。
2. W_ZERO_K0：权重 0、k=0，输出 0.25。
3. W_ONE_K64：p=2^64、k=64，输出 1，明确 65-bit numerator。
4. SUB_HALF_TO_ZERO：0 与最小 subnormal 的中点，输出 0。
5. SUB_HALF_ODD：subnormal 位型 1/2 中点，输出偶数位型 2。
6. SUB_HALF_EVEN：位型 2/3 中点，输出位型 2。
7. SUB_TO_NORMAL：最大 subnormal 与最小 normal 中点，输出最小 normal。
8. MIN_NORMAL_HALF：最小 normal 与其后一位型中点，输出最小 normal。
9. NORMAL_HALF_EVEN：0x3f000000/0x3f000001 中点，取前者；误差达到 2^-25。
10. NORMAL_HALF_ODD：0x3f000001/0x3f000002 中点，取后者。
11. CARRY_TO_HALF：0x3effffff/0x3f000000 中点，normal carry 到 1/2。
12. CARRY_TO_ONE：0x3f7fffff/1 中点，carry 到 1。
13–14. 相邻 normal 的 1/4、3/4 位置，分别向下/向上舍入。
15. K64_TINY_WEIGHT：0/1、p=1、k=64，精确输出 2^-64（0x1f800000）。
16. K64_NEAR_ONE：p=2^64−1、k=64，输出 1。

拒绝表：word bool、word 超 u32、权重 0 时仍验证并拒绝未使用的 F NaN、负 word、>1 word、p float、k bool、k=65、p<0、p>2^k。
每项错误 type/message 在 REFUSALS 中固定。float 仅作为无效输入被拒绝，没有浮点算术。
UNUSED_F_NAN 还须保 C 已完成 decode、F 当前前缀、未开始 mixture。

## 独立参考方法

参考不调用候选的 _decode 或 _round，只用独立的正向位型整数值公式解码手工预声明期望位型。
计算精确混合 numerator，比较期望位型与其相邻正向位型的整数距离，平局要求期望位型最低 bit 偶数。
正向位型按数值单调排序，所以相邻检查足以确认该固定点最近；不需要遍历全部 FP32 数。
每个参考行在计算前挂载，分项值随计算写入；候选 journal 全部原样保留。
预期 27 个邻居记录（端点缺一个邻居），无 sqrt、优化器、Torch、模型、旧菜单调用。

## 资源与输出

每个合法像素经证明最多 41 个受检高层整数操作、214 位。源码硬门 64 / 224 是独立新合同。
整个固定表受检操作上界 26×64=1664；不能将其称为全部 CPU 操作数。
完整报告保存全部 26 journals，不只保存摘要。plain_evidence 只转换数据，将被拒绝的 float 用 type/repr 保留，不重新执行候选位宽检查。
首错在 refresh 前保存；refresh 自身错误作为次错，不覆盖已经挂接的原错误。
完整常规/预期拒绝报告的紧凑 ASCII JSON 上界见 RESOURCE_CONTRACT；外层未知 OS 错误、源码/输入/Python 前后针脚由独立 owner 负责。

# Q16 固定 64 词独立手算预言

状态：纯数学静态复核；0 Core、VM、native、Python 数值或 H 执行。复核人 /root/runtime_reconcile。

固定每行非负 raw 后紧接其符号位为 1 的 raw；完整字面预言见 LITERAL_ORACLE_BOUNDARY64_V1.json。正常 F32 乘以 65536 的绝对值是 (2^23+f)·2^(E−134)，次正规是 f·2^-133。由精确商余和 half-even，0.5、1.5、2.5、3.5 分别到 0、2、2、4；先取绝对整数再以 u32 模 2^32 加符号。437ffffe、437fffff、43800000 恰好到 2^24−2、2^24−1、2^24；43800001 越过闭域，必须返回 80000000。

64 个词包括 52 合法返回（18 个零、34 个非零）及 12 sentinel（4 个有限越域、2 个 Inf、6 个 NaN）。覆盖 n=25 零舍入、n=24/23/22 half-even、次正规和最小 normal、±0、上边界相邻 word、Inf 及数种 NaN payload。没有遍历全部 exponent、全部 tie 或全部 NaN payload。

手算未发现本表预言错误。合法负输出不与 sentinel 冲突。此预言不证明 checked shift 的机器语义、ABI、trap 或全输入正确性，也不表示 HIA 独立 checker 支持这些 opcode。没有执行任何新控制；仅 JSON/编码/身份元数据的生成和复核不计为数值资格。

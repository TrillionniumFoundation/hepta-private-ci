# 固定 Q16 原始 F32 整数 helper

源码已准备，未执行。F32_Q16_RNE_BITS.core.json 是真实 v8 Core JSON：唯一导出 f32_q16_rne_bits(raw:u32)->u32；S=65536、|z|≤256、最近偶数、非法码0x80000000。全部运算使用u32/bool，无浮点、内存、循环或外部调用。

2函数、2块、42源码ops；当前checker真实展开规则为41个非call ops与1个call另计。达到64/256/4数量预算，但当前固定Hepta unsigned scalar-call白名单缺少checked shift，因此尚未满足完整profile。不能把本包写成已admitted/已编译/已证明native；没有任何H调用或运行。

THEORY_AND_SOURCE_MAPPING_V1_ZH.md 含全32位输入分支、ties-even、非法输入前置净化、所有移位/数值界、±0/次正规/NaN/Inf/域端点、手算例和准确计数。SOURCE_IDENTITIES_V1.json 固定registry、执行语义、profile与两份真实JSON例子的commit/path/blob/完整SHA/阅读范围。原代码和权限配置均未改。

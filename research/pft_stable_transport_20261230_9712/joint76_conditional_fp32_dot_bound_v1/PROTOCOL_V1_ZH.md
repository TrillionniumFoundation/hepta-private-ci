# V1 调用与唯一实例协议（仅准备）

## 1. 新对象与原始输入

joint76_conditional_fp32_bounds.js 仅声明 createJoint76ConditionalFP32BoundsV8()，无顶层调用。factory 返回 {version,limits,check}；check(packet,trace) 是纯BigInt固定实例检查。当前执行0；没有新增qualification suite，不重跑旧残差、RNE、solver、NPZ、checkpoint、模型或UNKNOWN任务。

packet 恰有五个string字段：

| 字段 | 内容 |
|---|---|
| affine_input_json | 原86463B AFFINE_INPUT_V1.json完整UTF8文字 |
| diagnostics_json | 原51695B STORAGE_DIAGNOSTICS.private.json |
| storage_receipt_json | 原4271B STORAGE_RECEIPT.json |
| storage_outer_json | 原3505B OUTER_RECEIPT.json |
| candidate_base64 | 原1536B joint76 candidate规范base64，长度2048 |

四份JSON先完整SHA/bytes核对后parse；candidate解码后核完整SHA。身份全部内嵌源码并记在manifest。五个string字符总量147982，cap150000；不含外层JSON转义transport字节。外部读取及传输另计。

AFFINE_INPUT的42008B capsule只解码一次，核六段layout/dtype/shape/payload和83行SHA。旧Y只hash不数值解码、不当候选。candidate固定3b02be7c…；parent来自original_rows。列顺序 old32[0,32)、teacher12[32,44)、exposed32[44,76)。保护输出3×64，old32后exposed32。原44条role/index/call_id/hiddenSHA与capsule核对；新增32的call_id1..32、开发用途明确。target RHS不新作F64数值转换；沿原见证R单位−298与既有身份，不把一般F64当网格证明。

receipt成功/错误/source前后/输出身份与outer终态/receipt身份联合绑定。原科学成本不搬成本次费用，哈希也不替代重新证明原数学。

## 2. API与语义

trace须为可信同进程空普通object，无并发改写/hostile getters；这不是JavaScript沙箱。返回 {result,trace}，所有大整数为canonical hex/固定字符串，原生JSON可编码。Number只用于有限索引、字节、位解码和计数。

- conditional_sufficient_bounds_established：无原输入非零subnormal、全部456个dot联合防overflow充分门、全部192个保护误差充分门均成立；外部FP32运算合同仍须独立验证。
- not_established：完成但一个或多个充分门失败；给精确界和原因，不证明实际native失败，不改1/5000门。
- InputRejected：身份/版本/形状/非有限/残差格式/输出cap等错误。
- ArithmeticBudgetExceeded：主要算术或整数cap不能满足。

external_contract_verified_here、torch_kernel_qualified、native_protection_verified、body_or_hidden_equality_proven、outside_logits_unchanged_proven、teacher_margin_or_argmax_proven、eos_or_generation_proven始终false。门通过也不改变这些字段。

输出全部228个增量误差分子，共同分母131071·2^298，以及两套绝对乘积和、456个防overflow bool、192个保护bool、两类max分子。teacher36仅报相对原d的增量误差，不迁移完整margin。两个logit按精确存储实数相减；若实际另用FP32 subtraction，另加其误差。

## 3. 有界工作与回执

固定3×76×128，F32字10496、继承R228。完成路径主要算术118757，cap200000；结果整数1024bits、既有R563bits。两准入整数乘法临时最多2048bits；当前公式更紧至594bits。主要账本不含SHA/base64/比较/位提取/符号/字符串/JSON/复制/BigInt内部步骤，不能称全部机器工作。

完成路径SHA95次/逻辑hash字节273494，JSON4次，base64两次/43544decoded bytes，row_ids3，oldY decode0。源内文件读取/NPZ/RNE/solver/model全部0。不能再读旧NPZ/checkpoint补结果。

主要算术各记attempted/admitted/returned/validated；hash/json/base64/F32/继承残差也记相应计数。普通异常在caller-owned trace保留phase/错误及已完成工作后抛出，无retry。进程终止、资源无法写回、恶意外部对象改写不保证完整回执。空trace门前拒绝也不声称已开始新科学工作。

纯V8无OS硬限、wait4或可靠CPU/RSS；CPU/RSS为null。外部可记Date.now观察wall，不可称CPU或完整进程成本。输入准备、source检查、hash、core、JSON和输出工作均须计入实际执行范围；本包不预写时间。

完整 {result,trace} UTF8 cap262144B；返回前序列化核门，外部保存原结果字节+SHA，不仅保存摘要。失败trace也保留；若cap失败，不扩cap或重跑。本固定228分子≤581bits、两套绝对和≤561bits，加bool/metadata有明显小于cap的静态大小。

## 4. 冻结与唯一调用

本稿只研究固定hidden上的head点积误差，没有新forward、候选、求解或统计样本。64保护全为已曝光开发数据。body/hidden一致性、outside、kernel、argmax/EOS仍未由本模块证明。绝不能因条件性界通过而宣称native完成。

Root先核最终源码SHA、独立静态peer与原输入身份，之后才决定一次调用。作者源准备阶段只做文字/字节身份工作，未编译、factory调用、参数解码或数值执行。源函数没有自带schedule、重试或替代旧任务的逻辑。原Python/原存储通过事实不冒充本模块通过。Git交付仅未引用tree，commit/ref由Root处理。

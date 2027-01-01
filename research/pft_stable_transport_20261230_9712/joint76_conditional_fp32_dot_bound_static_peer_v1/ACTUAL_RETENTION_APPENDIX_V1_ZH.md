# Joint76 FP32 条件界：实际留存核对附录 V1

## 1. 实际结论及审阅边界

Root 的唯一实例正常返回，科学状态为 **not_established**。原192个保护充分门全部未通过；456个防 overflow 充分门全部通过；原 parent/candidate/hidden 非零 subnormal 计数为0。唯一失败原因是 PROTECTION_SUFFICIENT_BOUND_EXCEEDS_1_OVER_5000，原阈值仍为1/5000。

这说明已选的任意合法乘积/二叉加和树统一上界不足以证明本批保护门。它既不是一次真实 native 模型失败记录，也不是保护已获证。不得把正常返回、无 overflow 或源码静态通过改写成 native 通过。所有 kernel/body/outside/argmax/EOS 验证字段仍为false。

本附录仅全文读取既有结果与回执，核对元数据、布尔、计数、字符串及字节身份。没有编译或调用生产核，没有重新解析科学整数、求最大值、验证数值不等式、计算绝对点积、RNE、solver、NPZ 或模型。

## 2. 不可变实际原件

repository：TrillionniumFoundation/hepta-private-ci。

actual tree：a60c76cd8ebbacca59e17b62a9c145a6ecb97292，目录 joint76_conditional_fp32_dot_bound_v1/actual_v1/。

| 原件 | Git blob | UTF8 bytes | SHA256 |
|---|---|---:|---|
| RESULTS.private.json | dec1d6432e797782ff1b866e84006fc25a9cb2d4 | 62901 | 0396517802b6366f467c01267745cde6ace7e22a6ad8268b6a3f8011dd9e27ad |
| INVOCATION_RECEIPT.json | bf3f47805e4132471c7d1fdd3e408e55ae202f57 | 1247 | de9c18d6bde4a7e3c21ca0bd6370f350cc861fe522cf377dcf4152d1575b5f51 |

两份完整全文已读取并核SHA。结果是62900B完整compact JSON加一个归档LF；两者均小于262144B。没有只读摘要代替228项原始结果。

回执绑定原 core blob4bef680ca868f69c25fc4fa6ce6838fcee026287、27766B、SHA b00f99e0fc8da4a56aa3d1614153918bebdc377f7ccb964c3d99d08d7b090ae6，以及源码tree e021588464251f709ecc317f355f6e5aac762e8c。compile/factory/core均为1次attempt和1次return；automatic_retry=false。这里引用原回执中的执行事实，本peer没有独立重放工具transport。

## 3. 留存与账本核对

共75项只读记录核对通过。结果保留两套3×76绝对和、3×76增量误差分子、两套3×76防overflow布尔、3×64保护布尔、共同分母、两类最大分子、完整trace与所需外部合同。全部科学整数仍以原canonical hex字符串处理；两个报告最大值只检查为对应矩阵内已保留字符串，没有重新求最大值。

| 已记录工作 | 原始值 |
|---|---:|
| check attempted / returned / validated | 1 / 1 / 1 |
| 主要算术 attempted / admitted / returned / validated | 各118757 |
| absolute_product / absolute_sum | 各58368 |
| overflow_scale / overflow_add | 各456 |
| residual_weight / bound_add | 228 / 684 |
| protection_threshold | 192 |
| constants multiply / shift | 2 / 3 |
| F32 attempted / returned / validated | 各10496 |
| inherited residual attempted / returned / validated | 各228 |
| SHA attempted / returned / validated | 各95 |
| 逻辑 hash bytes attempted / returned | 各273494 |
| JSON attempted / returned / validated | 各4 |
| base64 attempted / returned / validated | 各2 |
| base64返回字节 / row_id整数 | 43544 / 3 |
| overflow / protection / maximum 比较 | 456 / 192 / 228 |

五个F32组为384、384、4096、1536、4096字，各组正零、负零、非零subnormal的原计数均为0。trace未记录error，lineage与capsule metadata标志为true。旧Y数值解码、残差点积重算、RNE、solver、model、NPZ、file_reads均为0。本轮新工作是有条件绝对乘积上界，不是旧有符号残差审计的重跑。

最初一项纯格式检查错误地假定归档没有末尾LF，产生1项不符；检查原字节后按实际单LF归档格式修正。原74项初检记录与该修正均保留在绑定文件。没有因此改动结果、生产源码或执行科学重试。

## 4. 成本与未覆盖部分

回执的Date.now差为352ms；tool报告0.4秒为舍入工具观察。CPU与RSS均null；无wait4、无可声称的OS硬限。它们不是CPU基准或等精度加速证据。

64个保护prefix均已曝光，仍是开发/校准数据。teacher36项只给原固定增量的误差分子；完整原生生成、目标argmax/EOS、相同body/hidden与outside保持没有由本接口证明。

可以另立“指定较小舍入树深度”的新算术合同，复用此原S/R记录进行代数后处理，但不能覆盖本次任意树合同的not_established，不能把新的合同宣称为Torch/HIA实际实现。本附录没有执行此后续计算。

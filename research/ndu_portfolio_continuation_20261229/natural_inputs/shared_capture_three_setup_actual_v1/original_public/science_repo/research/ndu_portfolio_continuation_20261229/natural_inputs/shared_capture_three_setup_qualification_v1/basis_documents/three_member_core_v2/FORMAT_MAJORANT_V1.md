# 三成员格式上界 V1（SOURCE_ONLY）

格式/shape推导，不是把writer上限当成功可行性。以下均为源级整数上界；没有构造或编码候选/Tensor。

## 1. 文本与Fraction

canonical沿原return_contract，无空白、sort_keys、ensure_ascii默认True、禁NaN。真实bank的capture id为[a-z0-9-]{1,64}；即使只用law的64字符约束，最坏JSON转义按每字符6字节计。owner run/batch/operation是ASCII≤96；hash固定64hex，F64 word16hex，native W≤1e7，ledger/frontier整数≤63位，文件device/inode≤64位。

输出Fraction最多1024-bit，正整数≤309十进制位、负分子≤310字符；完整{numerator,denominator}≤656字节。量化终端差的整数分子/分母≤S，其记录≤64字节。固定d/C分母<2^61，最多8次幂，共同分母可取 S D_d^8 D_C^8<2^1010；合法终端/费用使分子落1024-bit门内。读入F64 loss及≤21均值的1075/1080-bit门不会进入输出大分母：先floor到ticks，再取差。

## 2. value_json整体

额度包含key、冒号、逗号、引号和括号，以最大支配图计：

|项|固定结构|上界字节|
|---|---|---:|
|pairwise_bounds|10行；各2个≤64终端Fraction、2个≤656差值Fraction、8个有界费|18000|
|copy_replacements|10行；一个≤656 Fraction及固定短文字/key|10240|
|coverage|15行；≤5节点链、retained及可选copy映射|2400|
|dominance其余|21capture按最坏转义、5key、hash/flags/loop计数|10000|
|law小记录|重复21capture、固定hash/cell/flags|8704|
|query|3整数features、identity、4轴、≤96字符run/id|3072|
|selected_plan|8个固定slot字段和四轴数组|4608|
|native evidence/intervals|≤5对端点、一份双SHA+work、3个界|1536|
|其余metadata|source/route/policy/目标/null/host价与计时|2048|

合计60608<65536。不存在异常全文、raw输出、未来目标、原bank大数组、整个scope或任意自由文本。固定和唯一分析分支更短。read_value检查完整key、source/query/真实catalog/费用/分支/bitwords；超限拒绝。这里证明生产函数输出格式有界，不为调用者任意构造对象作成功保证。

## 3. storage_proof_json

compact保存真实scope的完整3组original+bound Bindings、3前驱frontiers、一张setup票、3snapshot metadata、实际空outbox、owner文件identity、预算、15plan SHA/峰；完整180行以full_table_sha256关联，仍可在同一pending中重算。

上界：顶层固定字段/标点/flags1400；BindingScope3300；frontiers1200；ticket700；snapshots850；owner/run/batch/identity1000；plan_bounds3000；预算计数500。总11950<12288<16384。无past原内容；producer完整观察用SHA关联，但capture_joint必须实查对象和原源码。caller摘要/Boolean不替代真实读回。

## 4. Controller与模型

controller恰17键。除value/proof外为固定schema/profile、6个64hex、policy/phase、slot、声明累计费用、两member SHA及两字符串SHA；其他键和值全部UTF8<8192。总UTF8≤65536+16384+8192=90112<98304。无Tensor、节点<128，但仍用N1024的保守界：B≤16+16×1024+98304=114704。value_state闭合字段；初态value/proof/member均null，额外metadata拒绝。

typed_wire逐节点、逐Tensor/shape/data计量且不保存别名，归纳得实际bytes≤上述界。执行cap只核这项事实，上界依据是固定producer结构。image/video包括history重复Tensor的依据沿Storage V2；新3成员controller/magic/scope并未实际通过，旧210不可代替。

retained只指owner snapshot/outbox序列化bytes，不是SQLite页/WAL、RSS、参数/cache、临时bank/graph、资格文件；后者另受OS/交付门且有host计量。4MiB retained不推出进程≤4MiB。

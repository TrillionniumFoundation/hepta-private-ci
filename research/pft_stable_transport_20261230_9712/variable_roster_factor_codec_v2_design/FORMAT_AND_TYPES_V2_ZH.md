# Cell factor codec V2：可变 roster、R=0 与逐字兼容设计

状态：SOURCE_ONLY 方案；尚无 V2 decoder、Core、资格或实际执行。原 V1 源、payload、输出、活动 generation 和已保存 receipt 均不修改。

## 1. 新版本的目的和不可混淆的边界

本版只扩展两个明确维度：Cell 数由固定12变为1..64；平方半径允许0。维度仍为128，输出仍是三个编辑行[0,2502,4797]，每行128个F32，parent三行仍由共同的1536B原字节提供。

R=0不等于零hidden。每个原型h仍须有限、逐坐标|h|≤256且||h||²>0；δ仍为三个有限F64值。零原型不纳入这次扩展。radius仍是Q16距离的非负平方半径，不是实半径或margin。

旧V1函数要求payload恰为6528B、12条记录、R>0，并有4608-word固定cap。V2必须使用新的schema和入口；不得改旧常量、绕过旧门、拼接伪Cell补足12项或把R0送入旧V1后声称兼容。旧V1仍准确拒绝这些新输入。

拟入口名为 decodeCellFactorContainerV2，输出schema为 pft.cell-factor.decode.v2。这只是明确的类型/算法合同，当前未实现该函数。

## 2. 保持不变的544B记录

每条记录的全部字节布局与V1一致：

| 记录内偏移 | 长度 | 含义 |
|---:|---:|---|
| 0 | 512 B | 128个little-endian原始F32 hidden words |
| 512 | 24 B | 三个little-endian原始F64 δ words，按固定编辑行顺序 |
| 536 | 8 B | little-endian u64平方半径R |
| 合计 | 544 B | 无padding、无尾随扩展 |

V2改变的是R的准入范围为0..2^57，并不是改变R字段的编码。所有F32/F64原字节，包括合法的signed zero，原样保存；不能经显示十进制或浮点重新序列化来冒称逐字兼容。

解码仍采用原精确实数及RNE合同。设h=n·2^-149，δ=d·2^-1074，parent=P=p·2^-149，并在每条记录单独重置

\[
T_i=\sum_{\ell=1}^{128}n_{i\ell}^2>0.
\]

每个绝对权重由同一整数有理式得到：

\[
\frac{p\,T_i\,2^{776}+d\,n}{T_i\,2^{925}}.
\]

不先求F64补丁或把增量先舍入到F32；不需要GCD。R只决定路由支持，不进入这个权重公式。零半径因此不增加任何新的除法退化。旧RNE的精确零输出+0、负的非零下溢可输出-0、overflow阈值和ties-even均须逐项保留；不能因δ=0便未经字节验证声称展开行与parent signed-zero位值完全相同。

## 3. 新的192B容器头

多字节整数均为little-endian无符号整数；SHA字段为32个原始digest字节。容器头后直接跟n_cells条544B记录，禁止尾随字节。

| 偏移 | 字节 | 字段和固定门 |
|---:|---:|---|
| 0 | 8 | magic，ASCII字节 PFTFCV2 后接一个NUL |
| 8 | 2 | version=2，u16 |
| 10 | 2 | header_bytes=192，u16 |
| 12 | 4 | flags=0，未知bit拒绝 |
| 16 | 4 | n_cells，u32，1..64 |
| 20 | 4 | record_bytes=544，u32 |
| 24 | 4 | feature_dim=128，u32 |
| 28 | 4 | edited_rows=3，u32 |
| 32 | 8 | generation，u64 |
| 40 | 12 | 三个u32 row ID：0、2502、4797 |
| 52 | 4 | reserved=0 |
| 56 | 8 | payload_bytes=544*n_cells |
| 64 | 32 | parent_rows_sha256 |
| 96 | 32 | common_context_sha256 |
| 128 | 32 | roster_sha256 |
| 160 | 32 | payload_sha256 |
| 192 | 544*n_cells | 原始记录序列 |

总长为192+544*n_cells，最小736B、最大35008B。N=12时6720B，其中后6528B可逐字等于旧V1完整payload。N=13时7264B；新增记录后，旧12条记录的6528B仍是payload的完整前缀。容器头的count、generation、roster和payload摘要当然会改变，不能声称整个容器不变。

n_cells=0拒绝。parent-only状态由外部owner停用field/选择parent表达，不偷偷给codec引入一个空场版本。

SHA仅用于原件绑定，不是授权或生产验收。调用端必须固定共同context与可信expected identities；一个自行填写的header不能自证checkpoint、patch来源、lease或Outcome。

## 4. 必需的共同context和有序roster

common_context是有界canonical JSON的摘要，绑定至少以下固定对象：

- model/checkpoint与body参数身份、tokenizer和前处理合同；
- 完整parent head及这三条parent行的身份；
- 128维/50304输出/固定三个行号、untied且无bias的编辑接口；
- Q16规则S=65536、合法域|h_j|≤256、ties-even及非法query策略；
- V2精确因子算法/RNE零与overflow语义；
- 被准入的gate ABI、head kernel/backend、software/source版本。

common_context不能含会随本次append改变的roster、Cell数或payload摘要；这些由header及另一个roster摘要绑定。V1→V2改变了正式算法/ABI版本，因此common_context的版本身份可以变化，但其共同父、body和数值语义必须明确对应，不能冒称两个版本的context字节相同。

roster也是必需的有界canonical JSON，包含schema pft.cell-factor.roster.v2、generation、n_cells、common_context_sha256，以及顺序固定的records：

\[
\{index,\ cell\_id,\ record\_sha256\},\qquad index=0,\ldots,n\_cells-1.
\]

cell_id使用1..64个ASCII标识字符且唯一；每个record_sha256绑定对应544B原字节。index与数组位置必须一致，不能排序后悄悄改变索引。canonical JSON采用ASCII、键排序、紧凑分隔及一个尾换行。roster摘要精确定义为SHA256(ASCII字节pft.cell-factor.roster.v2、一个NUL、canonical JSON原字节的拼接)；common_context摘要同样使用pft.cell-factor.common-context.v2加NUL的独立前缀。原始JSON解析拒绝重复键、额外字段、非整数计数及非规范generation。

建议硬上限：common_context≤65536B，roster≤32768B，字符串/容器深度另以正式实现固定；所有u64 JSON字段用规范十进制字符串，不能经过超过2^53的JS Number再写回。

这些是新的研究wire，不是现有Rust CellHead/NDU布局，也不是此前固定12的typed-owner schema自动接受的新格式。

## 5. V2确定性解码算法

以下是待实现的固定算法顺序，不是已执行步骤：

1. 固定并验证完整容器、1536B parent、context和roster的原字节身份。先核总输入上界，再读header。验证所有magic/version/flags/保留位/dim/row IDs/n_cells/总长以及generation一致。
2. 核payload SHA、roster SHA及每条record SHA；验证共同parent/context身份、连续index和唯一cell_id。源与输入在任务终态前后保持完整身份。
3. 一次解码parent的384个有限F32词。在每条Cell内，读取128个合法hidden词、按原ties-even产生Q16中心、单独累计T_i并拒绝T_i=0；读取3个有限F64 δ；读R并检查0≤R≤2^57。
4. 用原整数式独立计算384个绝对F32词。沿用原overflow先拒绝和RNE次序。新候选cap为384*n_cells，不能保留旧4608上限后绕过错误。
5. 输出每个Cell的128维中心、R、384个绝对F32词及身份/工作账本。最终计数必须与n_cells严格相符。所有记录完成后才返回completed；任何中途失败保留partial账本，不能发布部分新generation。
6. 独立gate-body adapter按被准入ABI构造body，并复核中心、半径、索引/patch对应。decoder本身不证明全局分离、目标可达、旧支持保持或native成功。

参数哈希、正R和N=12旧门的兼容性不会代替这些新版本入口门。普通失败与资源中断须分开；没有完整终态的任务保持unknown，不重试构造以掩盖第一次失败。

## 6. 有界规模与整数位宽

N≤64时，主要计数上界是：

| 项目 | 上界 |
|---|---:|
| parent及hidden F32解码 | 384+128N≤8576 |
| δ F64解码 | 3N≤192 |
| payload u64读取（δ和R） | 4N≤256 |
| norm平方/累加 | 各128N≤8192 |
| 权重numerator乘法 | 768N≤49152 |
| 权重numerator加法/固定shift | 各384N≤24576 |
| candidate RNE | 384N≤24576 |
| Q16量化 | 128N≤8192 |
| nearest-even整数除法 | 至多512N≤32768 |
| GCD | 0 |
| 展开权重原始字节 | 1536N≤98304 |

这是算法账本，不是CPU、RSS或速度结果；header/JSON/SHA、字节搬运和机器整数内部成本另计。

每条record的解析位宽与已审V1完全相同：|p|<2^277、|n|≤2^157、T_i≤2^321、|d|<2^2098，因此numerator绝对值<2^2256。分母≤2^1246。overflow门先于后续shift，随后用于RNE的移位结果绝对值小于2^1523，故本算法所有临时整数仍不超过2256 bit。Cell之间不累计这些numerator或norm，所以N增大不放大该位宽上界。正式实现仍可保留8192的显式检查门，但不得把检查点观察最大值冒称全临时最大值。

候选和gate body应作为原始二进制工件保留；如果包装为base64或JSON，须另计运输字节和输出cap。不得把旧12项实际报告大小当成N64产物上界。V2源码/运行/终态协议须在实现后单独冻结。

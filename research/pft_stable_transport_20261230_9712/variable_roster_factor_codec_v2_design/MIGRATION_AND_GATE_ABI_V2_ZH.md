# V2迁移、append和可变N indexed gate：准备合同

状态：SOURCE_ONLY，尚未创建或运行新decoder/Core。本文的“V1”指固定12项factor codec；它不是已实际验证的shared-W1布尔门。两者的patch和半径不同，不能把格式兼容写成模型语义已经迁移。

## 1. V1→V2：包装而非修改旧版本

对已封存的原V1 payload：

1. 取完整6528B原字节及其原身份、共同parent三行、既有解码输出/来源记录。没有原件时停止，不能从显示小数或缺失模型重构。
2. 保持12条544B记录的全部字节和原index顺序，逐字复制为V2的payload。不得把半径改成0、重新选半径、重新量化中心、重新编码h/δ或重算补丁。
3. 为这12条记录显式分配稳定cell_id并冻结有序roster。若此前只有index，则记录这是一项新的ID映射，不能伪称旧wire已包含这些ID。
4. 构造192B新header及新common_context/roster。N=12，total=6720B，payload部分仍与旧6528B逐字相同。完整V2容器和generation是新物件。
5. 数学兼容性来自同一记录公式、共同parent和同一RNE语义；任何实际V2实现仍需独立审阅/准入。若安排真实兼容检查，只调用新V2，并与封存V1输出作完整字节比较；不重跑旧V1来生成新的“旧参考”。

若V2有N=12、全部R>0且满足旧V1其余合同，可将其payload原字节显式导出为legacy12视图，供原V1入口使用。R0或N≠12必须拒绝这个导出。V2 header不能直接交原V1；旧V1拒绝长度不是缺陷。

“兼容”分三层，不能混写：
- 原记录字节可逆包装、原parent引用相同；
- 按已审公式解码的旧12个绝对patch相同；
- 新gate/owner/native模型执行通过。

前两层不自动证明第三层，更不证明从shared-W1场改成12个不同patch会保持原shared-W1全部输出。

## 2. V2→V2 append的不可变前缀

沿用同一V2共同context，前驱N和generation为n,g，新增m∈{1,2}，且n+m≤64。准备新bundle需：

- 原n条record bytes逐字相同且仍为payload前缀。
- 原cell_id、index、record_sha保持逐值和顺序相同。
- 共同parent/body/quantizer/head kernel/source语义不变。
- 新roster count=n+m、generation=g+1，generation溢出直接拒绝。
- 新旧和新新支持通过单独的append几何合同；新中心必须等于对应factor hidden按同版Q16解码的中心。
- 新patch必须由各自完整factor记录和共同parent生成，保持N与索引一一对应。

payload前缀和roster前缀都用实际原字节/原值比较，SHA另作身份记录。仅拿两个未验证的摘要字符串相等，不能冒称做过逐字比较。

R=0可表达原几何方案中唯一可用的singleton-grid支持。它表示Q(h)=c的全部有效原像，不只一个真实hidden点；不把R0当空Cell或无效标志。

不能为了接现有gate而把旧半径缩小，也不能全局重新算min-distance/16。这会改变旧外圈。若新max_real半径超过gate的2^55 cap，原append API不能把截断后的半径仍标作max_real：可选已定义的zero模式，或者另立“带部署cap的最大半径”协议/版本；不得静默改提案。

任何失败都保留活动前驱。只有全部记录、几何、索引、输出和预算门成功后，owner才能以完整expected predecessor做一次原子发布。两个同base提案还必须检验彼此，不可分别通过就声称同时全局提交。

## 3. 有条件的增量解码复用

每条factor记录只依赖本记录和共同parent，所以旧记录不变时，其已核展开结果可以复用。可设计一个独立的append路径：

- 严格绑定前驱完整payload/roster、共同parent、已完成decoder版本/语义、旧展开patch字节及输出SHA。
- 直接比较旧记录前缀和旧roster顺序，把已核旧展开patch bytes原样拷贝为新展开输出前缀。
- 只对新增1或2条记录执行384*m个RNE与128*m个量化，记录新工作与旧字节验证/搬运成本。
- 新结果标明旧前缀来自哪一次已封存解码，不能把它记为本次重新计算，也不能把旧native结果迁移到新generation。

这是可检查的条件性复用，不是盲信一个“cache hit”。缺少可信旧结果原件、源语义不匹配、parent变化或任何前缀差异时必须拒绝此路径。不能自动降级重算并把两次工作压成一次。

V2的普通完整decoder仍保留1..64条的定义作为独立参考。增量路径和普通路径需要各自清楚的来源/计数；本稿没有执行任一路径。

## 4. 未来可变N gate使用新的ABI

拟入口：

q16_cell_index_bounded_v2(query:readbuf, body:readbuf, expected_generation:u64) -> u32

它不是原q16_cell_index12x128的无版本替换。query仍恰为512B，内部量化缓存仍1024B，N由经验证的body header提供，限制1..64。

新body采用32B头和N个交错520B记录，便于V2之间append时保留旧record前缀。biased Q16 center≤2^25，可无损使用u32；R仍用u64。这是新的正式layout，不改变旧u64 body：

| header偏移 | 字节 | 字段 |
|---:|---:|---|
| 0 | 8 | magic：ASCII PFTGIV2 后接NUL |
| 8 | 4 | abi_version=2 |
| 12 | 4 | n_cells，1..64 |
| 16 | 8 | generation |
| 24 | 4 | feature_dim=128 |
| 28 | 4 | flags=0 |

第i条record从32+520*i开始：
- 前512B：128个little-endian u32 biased centers，即q+2^24；它们是整数，不是F32。
- 后8B：该Cell的little-endian u64平方半径。

精确body长度32+520*N，最小552B、最大33312B。未知flags、额外尾字节、N0/N65或长度乘加不匹配均拒绝。

原fixed12 body是先全部中心、再全部半径的12384B布局，没有此header。转成V2需一次明确的字节重排和新增header，N12的新body为6272B；不能声称整个body原字节相同。逐Cell中心/R值必须相同。V2后续append则保持旧交错record前缀，但header会改变。

这种紧凑布局使N64 body低于64KiB；这只是字节上界，不表示已核当前工具的单buffer限额。若采用u64 center布局，32+1032*64=66080B会超过64KiB。最终仍需核正常工具/任务声明的实际buffer和工作预算，不能据这个比较自动扩profile。

## 5. 固定高位状态码，避免第13个Cell冲突

| u32结果 | 含义 | caller动作 |
|---|---|---|
| 0 | 合法query未命中 | 固定parent行 |
| 1..N | 首个命中Cell的index+1 | 对应绝对patch |
| 0x80000000 | query长度/有限性/±256域失败 | parent fallback并记录非法query |
| 0x80000001 | body结构/中心/半径失败 | 拒绝field求值/准入 |
| 0x80000002 | 缓存分配失败 | 拒绝该次求值 |
| 0x80000003 | body generation与expected不等 | 拒绝该次求值 |
| 其他 | ABI违约或未知码 | 拒绝，不能解释为Cell |

caller还要验证1..N，不是仅1..64。原fixed12的13/14/15错误码不能沿用：N=13时13现在是合法Cell索引。必须同时更新entry identity、调用类型、状态解释和manifest版本。

建议明确错误优先级：query长度；body最小/最大长度和header/count/总长；generation；完整body数值校验；allocation；全部128query量化；最后才距离。query长度非法可能在body前返回parent码，因此调用端仍须事先持有已准入的field generation，不能用一次非法query调用代替全field校验。

expected_generation只提供数值一致检查，不是认证。两个owner都使用generation7并不构成同一field；完整context和body/source SHA必须由外部typed owner绑定。Core不计算SHA，也不生成lease、Outcome或生产receipt。

## 6. 可复用的数值内核与新内存界

原F32→Q16 ties-even、负数u32中加bias后拓宽、全部query先验证等规则可逐字引用原helper。body center的u32可用既有LE packed-word提取逻辑读取，再无损拓宽u64；这只是读整数位，不能把center当F32再次量化。不能以“helper不变”跳过新loop/borrowed ABI准入。

body每个center≤2^25，R≤2^55。codec V2仍允许到2^57，gate-body adapter遇到更大R要明确拒绝，不能截断。R0在这个gate合同内合法。

每项绝对差≤2^25，平方≤2^50，128项和≤2^57，故u64 wrap算术在范围内等于精确整数。center循环最多64次，坐标循环最多128次；最多8192项距离累加。所有body记录先检查，最后一条坏半径不能被第一个球命中掩盖。

交错layout的最后一个center u32 offset为33300；若用原LE u64加载再取半字，最后一次center load offset为33296，读取至33304。最后半径offset为33304，读取至33312；query与cache仍是原512/1024界。所有偏移和乘加都在usize/u64安全范围。必须维持只读body/query寿命、每次borrow后loan.end及正常/失败owner.drop。

这些是未来Core的源级证明义务，尚无Core JSON、编译、VM或native结果。原12球profile的输入/循环/工作预算不会自动覆盖N64；正式工作负载须另冻结，使用正常资源路线，不修改旧profile冒充旧准入。

## 7. 索引、patch和原子generation

一次推理必须从同一已准入generation取得：
- checkpoint/body/tokenizer/preprocess；
- factor container、ordered roster、展开patch；
- gate body、gate entry/ABI、head kernel；
- 对应source/runtime与准入记录。

Cell i的绝对patch位于展开bytes的i*1536..(i+1)*1536，固定三行。选择parent与选择Cell都必须使用完整50304 head的明确执行合同；不是三行小矩阵替代，也不是重复加增量。一个body只前向一次，gate只用该次真实hidden。reader需持有整次head求值的不可变snapshot或合法lease。

发布由owner对完整前驱做CAS。失败保留旧版本；read-only recovery只观察原durable intent，不创建新的Outcome或重复执行。rollback是新的generation引用已准入旧内容，不回退计数或把旧receipt改写成新generation事实。 rollback是另一个显式操作，可能撤销后来增加的支持；不能把它标成满足本次append-only保持全部前驱支持的操作。

新codec消除了“无法编码R0/第13项”的格式障碍，未消除新目标可达、几何冲突、F32储存可行、原生margin/保持、机器图或长期质量要求。当前12局部patch也不能凭本设计宣称已经native通过。

## 8. 后续最小验证范围，当前不执行

实现前需要Root批准具体source/freeze与预算。建议有区分力的有限边界为：

- N1、N12、N13和N64合法长度/计数；N0/N65、尾字节、flags/stride/row IDs/duplicate IDs拒绝。
- N12正R对封存legacy payload做逐字wrap/unwrap；新V2输出对已有V1输出逐字比较，不重跑V1。
- R0记录被V2接受、legacy12导出拒绝；h全零仍拒绝，与R0不同。
- 截断、parent/context/roster/record hash/generation错配拒绝；跨generation缓存不能复用。
- V2 append旧record/roster/展开patch前缀逐字不变，任何改旧R/顺序/parent拒绝。
- gate对N13第13命中不得返回旧错误含义；完整尾部非法值先拒绝；闭球相等边界、未命中和高位状态码保持。
- 超过gate Rcap的factor明确停在adapter，不自动缩半径。
- 新新冲突或CAS失败不发布，也不自动重算/重试。

这只是新版本有限计划，不新增旧资格、模型、实际anchor query或阈值调参。正式实现与一次执行尚待Root决定。

# Text Static15 V2：一次独立只读全量验收

## 绑定和运行权限

唯一原科学 normal 为 `1a2b9622f20-49c7-1475`，源 MF 为 `833209d18a4bf208cf06927b6f628b3f45d599d7ec9fae65278ccec1d43d048c`。原 science ZIP 为 59,128,195 字节、1,865 成员，SHA256 `f02871153bb9b9281ce0a0025ab6abfe39beba90771a5fccb706c264e991dd85`；原 outer ZIP 为 159,333 字节、11 成员，SHA256 `c075e2be0de3f119cfc39ecf2b29e3371cff06475c410cbbe12cd9b0080af690`。它们留在 ROG，始终只读。本包未运行实际验收；根是唯一 H/normal/Git 操作者。

`ACTUAL_BINDING.json` 精确固定原 normal 四原件、publication、authorization、两档、外 receipt、已由根直接取回的小文件 pins。normal 原文整字运输；Python 解析整数，绝不经 JavaScript Number 改写。新的验收 normal 与原科学 normal 分离；旧成功不代替新验收成功。

## 检查合同

1. 原 normal 请求、START、终态、两完整流；succeeded/exit0/648+0、无重试/timeout/cancel、完整持久及最终发布。原 normal stdout 必须与原 OUTER_RECEIPT 的 JSON 值一致。
2. 两个原 ZIP 在同一只读 fd 上整 SHA/完整长度，所有名字、重复/链接/类型、每成员 SHA/CRC/EOF，全文件结尾；最终 fd 身份及全路径整 SHA 后验。outer 的 SCIENCE_ARCHIVE_RECEIPT 全成员清单须等于新独立实际读取；不以原 source-run 的 verified 标签替代全读。
3. science 中全部 149 frozen source 与原 MF 相同；原 SOURCE_BEFORE/AFTER、选定 ENVIRONMENT、完整 child/outer PROCESS、两档 receipt、publication/authorization 构成合取。完整声明 37 个本地原输入按 DATA_BINDINGS 对档内字节绑定。并不重新读 197 MB 旧 Direct 外档。
4. 全部 1,230 CAS 压缩文件完整读回、严格 zlib EOF/长度/SHA、246,493,534 unique raw bytes；458 entry 独立命名与 pins，所有数组/bytes 池均可达。原图上限 1,000,000 nodes、16,000,000 visits、depth128、512 parts、4 MiB JSONL/16 MiB pool 不改。
5. 原 qualified GraphView 的 12 个只读函数保留相同 AST；没有 Encoder、候选 import、constructor、restore_live 或 compare_original。逐图运行 inert validate，27 类的名称/字段 allowlist、完整节点/alias/tuple-list/order、每独立数组原词及 bytes 全核。允许 27 类不表示实际必须出现全部 27 类。独立返回先写 `TYPED_GRAPH_RETURNS.jsonl` 再比原返回；图完即释放。
6. 201 个 named request/return、402 ACK 与 56 额外快照等于 458。逐 phase 计数、保留 flags、请求中的累计 reservation、实际 returned work、先请求后返回、原返回关联和完整收尾。它们不是 458 次模型调用，也不是完整 CPU 指令计数。
7. 原 23 base blocks / 829287 词、kernel、旧 after11 与新 owner 的九个 nontext blocks、两 critic 数组逐词；新 T 6392 词只等于已保存的参数原件，不调用构造器。原 checkpoint identity 与新 actor/critic identity 分开。
8. 两行真实 static15、8 个 payload 文件全原字与 typed emitted 值一致；complete graph、row/cohort ACK、through-seal 全前缀、实际读回文件及目标出口顺序。原 old128 gate 没有被调用或放松，新8门只适用于本两行固定 static15。
9. 全部 752 保存 logit F64 词与八份固定94类参考返回逐词相等；原 feature/head/position/beta/身份、8 个保存预测、六份 I/A/V 旧 after payload SHA 不变。既不重算 affine/logit/argmax，也不再量化或运行 Core。
10. 只读归档已保存的三份旧 exposed exports，核原 raw/parsed 返回、law/binding/terminal 身份、封存后的次序及一次 cache reuse。不得打开原 target/source 路径。归档里的保存 target 内容可在远端内存中核对，但新 compact 绝不复制其 raw/parsed 正文、TERMINAL_DEFINITION 正文或 CAS/payload 内容。
11. 每行 visible count 从保存 Memory 的 values/missing 长度导出，不读取不存在的 property 字段。费用保留名义 Fraction 与实际 F64 fee 词，核完整16静态费用和实际 static15 扣费。hard/smooth provider、净收益、context 输入/输出/posterior、完整管线返回互相绑定；只作保存 Fraction 的加减/关系与字节比较，不重新计算 codec 质量、exp/log CE、smooth provider、模型或导数。

## 保存与限制

新输出只含完整公开控制原件、全档/源/图索引、检查流、752 字投影、费用与 hard/smooth 保存结果、自己的完整 source，以及 PROCESS/RESULT。失败保留已写前缀和 traceback，无自动重试；final receipt 必须同时要求 body、源/档后验、compact 全成员读回成功。结果中的成功标记不能脱离新的 normal 成功及完整两流使用。

这是一项证据读回，不是新实验。原科学的两行是已曝光 development P18_08/P31_06，不是 N7、holdout 或总体质量保证；8 字正确不能替代完整文本/联合质量。普通 F64 context 结果不被提升为全 IEEE 误差证明。参考原 Direct 的旧 128 payload、完整 197 MB 原档只按本次已冻结来源输入继承，不声称本验收器重新独立扫描它们。

## 有界资源

只有一个 Python3.14 进程，NumPy2.3.5 仅用于不可变原词视图。入场前核原 Python/NumPy 选定文件锁，不加载科学模块。固定 CPU 360/390 秒、工作 wall360秒、normal480秒、AS2GiB、1CPU、nice15、单线程；终结有独立剩余余量，不并行模型。此时限未实测，不声称必然可在时限内完成。

界来自实际公开索引：458图、总9,808,011 visits、最大766,419 visits/135,725 nodes、全部逻辑数组478,969,992词字节和54,625,912 immutable byte字节；唯一 CAS 原字246,493,534字节。任一时刻最多两图 fragment、64MiB CAS 缓存、12字节/node 索引及小投影；不会一次复制完整 endpoint 或全部 owner图。两原ZIP各≤96MiB、每成员≤18MiB；public compact≤32MiB、展开≤96MiB，检查/事件流各≤16MiB。达到任何门即失败保全，不跳过大图、不放宽门、不重复 science。

# V10：完整 F64 checkpoint 的真实原生正逆事务

## 已完成结果与范围

本轮实际完成一次隔离的147项完整F64参数事务。HIA页核的正向输出逐字等于旧target_012的Q147，逆向输出逐字等于原E6的Q147；完整162026 B候选checkpoint通过实际输出约束形成，完整172222 B父checkpoint原字恢复。owner最终generation=0、epoch=2、state=ready，active父对象未改变，原code lease正常释放。原记录见[RESULT](actual/RESULT.json)、[全字核对](actual/AFTER_ONLY_BYTE_VERIFICATION_V1.json)及[完整传输核对](actual/ARCHIVE_TRANSFER_VERIFICATION.json)。

本轮没有调用Actor、训练、求解器或生产模型。fresh_runtime_equivalence_attested、model_quality_admitted、quality_qualified、production_applied均为false。正常代码准入中的adopt只绑定新隔离代码slot，不是采用模型参数，也没有更新Pocket4生产权重。

## 精确对象与实现来源

| 对象 | 字节 | SHA256 |
|---|---:|---|
| 完整E6父件及最终逆件 |172222|da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d|
| 完整旧target_012候选 |162026|979cd9504a2a403534e9262c1bfb0c105a71fa9a801a7203d488a8b6745f4b93|
| 原E6 Q147 |1176|1683cd02a039d9d16d714418496a2aa9c5694cef270740bef3df2b49da54d38d|
| 旧target_012 Q147 |1176|211a6fadc5e491cd92c39bfd48ce649f7008414491bd69a8df6253a430b3a561|

Q147为三个Q读出行各48个权重及一个bias，不能当成完整网络末尾连续147词。网络共4324个F64词；binder保护其余4177词及完整模型其他字段。实际native输出经完整规范对象核对，才组成冻结的候选gzip原件；逆向返回原父gzip，不借重新压缩推断字节相等。

复用hepta-runtime固定提交22fc18ab89448566f7f5d76e17a59b5c42069a1f已有的F64核：word_patch.hepta为8711 B / 4154eeec3436ee9cd878c6de84d43de82783c29c4dccd72c6cafdd8082f92214。原READ49资格、196词集成与V9的3072 F32事务均未重跑。当前compiler为329f2fa161091262ae6f24bff91256a66047e4f5；完整worker/backend/catalog身份在[协议投影](provenance/NATIVE_PROTOCOL_SCOPE.public.json)。

原核上限仍为8192个完整F64词、1024项编辑。本轮严格收窄到147项完整写集，每页input5944 B、output1176 B，一页正向加一页逆向。同一个成本owner在首个参数效果之前预留正逆和清理费用。

## HIA与Python边界

| 部分 | 本次实际实现 |
|---|---|
| 整个64位词的dtype、finite、expected/current及old/new检查和复制 | 既有HIA页核 |
| 原生buffer和返回、终止回执 | 同authority code lease及实际native调用 |
| JSON/gzip布局、完整模型组成与原字回收 | Python binder |
| 固定E6中心的精确范数门 | Python整数运算，4224位容量门 |
| 持久化代际、成本预留与逆事务 | Python/SQLite owner |
| 新Actor、PMF、收益或NDU质量评价 | 本轮没有执行 |

有限F64以整数M乘2^-1074表示，147项差平方和的通用界小于2^4206。实现采用4224位容量，与原精确半径比较，不使用浮点减法或sqrt，也不把当前候选当作新中心。本门仅覆盖原Q147的Euclidean半径，不是BA因子预算或NDU最优性证明。

页核执行U64读取、指数位finite检查、比较及复制，没有执行F64参数加减乘。+0和-0虽数学距离为零，其CAS和逆工件身份仍分开。合法F64的某个U32半字可能是F32 Inf编码，因此本轮不采用两个独立F32页来更新一个F64词。

## 实际调用与费用

| 项目 | 实际值 |
|---|---:|
| 参数正向／逆向native |1／1|
| 代码准入native |2|
| 代码准入VM用例 |2|
| 合计实际native／VM |4／2|
| 两参数页合计实测child CPU |98,170,999 ns|
| 两参数页合计实测wall |101,918,284 ns|
| 参数事务host CPU |89,207,601 ns|
| 整个生命周期parent CPU |1.248551551 s|
| 已回收child user／system |0.459663／0.0755 s|
| 整个生命周期wall |2.738549279 s|

**参数账本中的2,000,000,000 ns是保守native CPU收费上限，不是实测时间。** 代码准入、参数页与host分别保留账本；没有只报告两个参数页的成本。详见[费用分离](actual/COST_SEPARATION.public.json)、[参数账本](actual/PARAMETER_COST.json)与[准入完整账本](actual/ADMISSION_FULL_COST_LEDGER.json)。

现有7秒CPU／12秒wall参数合同没有预留新的Actor/PMF质量评价，不能用它冒充未来完整研究流程的费用合同。

## 资格、实际回执与原件

唯一一次host ReferenceBackend资格10/10通过：CPU1.938954908秒、wall3.485340775秒，真实HIA/native/Actor调用为0。十项覆盖模型布局、精确整数容量、原半径、完整gzip逆、固定来源、typed scope、效果前完整写集、同owner正逆/完成观察、逆向预留/新key拒绝、有符号零保护。原[测试输出](qualification/finite_tests.original.stdout)与[资格结果](qualification/RESULT.original.json)保留；没有为了收尾重跑资格。

实际原生执行只有一次。完成后的只读核对逐字检查两个5944 B输入、两个1176 B输出及全部294个正逆词，并核完整候选/父件、generation/epoch和同lease释放。正常准入的2次native与2次VM均由原measurements确认。

全部97原件共2,720,203 B已保留。唯一完整私有ZIP为1,140,918 B / 8a693d2a273b62cb081e83b5bc144b58b5462ff0d94708c02386d5763becbd8f；固定版本18个分块全部取回，整SHA、ZIP CRC及97件size/SHA独立通过。公开[索引](actual/RETAINED_ORIGINALS_PUBLIC_INDEX.json)保留全部身份，参数词、模型、数据库、buffer和二进制原件留在私有证据中。

## 保留的失败与收尾

第一次结果文件读取遇SSH关闭/255，原回执保留；只重读同一immutable version，没有重投原执行。本地exporter准备遇ENOSPC后留下0 B残片，原样保存。随后重连使新的本地准备进程在创建前被拒绝，已经完成的native任务没有改变。

完整源与回执经functions缓存恢复，并逐字确认新exporter相对V9只替换root与已完成RESULT_SHA。远端有界after-only归档和核对均成功，0HIA/native/owner/Actor调用。收尾原件已复制回workspace自身持久目录：158件/6,649,593 B逐字读回通过，未删除旧失败或改写旧unknown。见[失败及恢复摘要](control/COLLECTION_FAILURES_AND_RECOVERY.public.json)。

## 复现和后继

本包提供新增binder、原中心范数、完整工件owner、实际生命周期及after-only核对源码、十项资格源与真实结果。未变V9来源通过精确SHA和既有发布路径引用；私有输入由原58项暂存清单、38项producer闭包绑定。公共包不能替代这些私有输入；本次发布也不冒称源码格式化后的副本已重新构建或测试。

后继独立事务将绑定V92新候选a7e7a611…3ec，让fresh Actor读取新事务实际native输出形成的完整checkpoint，再按冻结两个法则、原E6中心及半径验证。评价、已确认失败的inverse和清理成本须纳入同一新版本owner，历史RESULT摘要不能代替新评价。本轮V10只证明旧target_012的F64原字机制，后继质量owner接合尚未执行。


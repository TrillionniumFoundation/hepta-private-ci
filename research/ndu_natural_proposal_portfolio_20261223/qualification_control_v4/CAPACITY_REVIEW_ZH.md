# a16 V4 单次资格：源码、容量与范围

当前候选闭包为 ae0534180291b932bc8ee0e007b1eaeeda3f221e34fdfeadf04ca58ee92a3a5a。本外控只做来源绑定、完整保全、真实退出和固定172件资格输出的结构核验；没有运行新资格，也不调用模型。旧 dbe306 单次进程组/超时/HOLD/归档控制算法保持逐字不变；run_qualification_once.py 仍为 24746fe62fd10587d97eb96bcb3791043a371e6d4b5c5d6aa4b8cc29a4ab3ac1。

## 完整来源

来源仍为81件：候选29件加manifest为30；三个旧port manifest与七份旧源为10；a16 reader25件加manifest为26；b86 reader11件加manifest与protocol为13；固定retainer与codec/tree helper为2。实际暂存逐件SHA、单件262144 B、总4 MiB；执行前完整namespace，执行后原件及暂存字节/stat都核对。

V4只改生产driver最终RESULT精确编码、对应资格第19项和说明；不改变旧数学、gate、阈值或51份来源依赖。新的来源闭包不是将旧资格PASS重命名。

## 成功 child namespace 恰为172件

| 组成 | 件数 |
|---|---:|
| 全部 source |81|
| SOURCE_IDENTITIES_BEFORE与REQUEST |2|
| 三fixture完整输入与codec |6|
| 九graph原树/完整数学/binding |27|
| 19个case记录 |19|
| 原26个拒绝trace |26|
| 原process/completion fixture |2|
| 原路径sentinel |1|
| 新生产RESULT、子manifest、子terminal及旧serializer TypeError原trace |4|
| SOURCE_IDENTITIES_AFTER |1|
| qualification content/manifest/terminal |3|
| 合计 |172|

正常前缀169件小于176，最终三件后172小于192。新增结果子目录的manifest与terminal是明确的合成completion metadata，含真实原writer记录和实际序列化字节；它不是新实际driver进程的终态。第19项使用既有五图返回的真实Fraction summaries，不额外求解；整个19项suite若被授权运行，仍会执行原18项定义的九图和18次合成求解。“新增0次optimizer”只指新增case本身。

case18（零基索引17）仍保存原26项拒绝计数；case19另留一次原普通JSON编码器的Fraction TypeError，不能把这条trace漏出完整目录或冒充自然科学失败重跑。

## 容量与失败

固定 child前缀120 MiB/176尝试、总128 MiB/192保持不变。新增RESULT单件4 MiB；原serializer trace和子manifest各256 KiB，子terminal64 KiB，新增case64 KiB，单件上限额外合计4.625 MiB。这是增量上限，不能推出九图合成资格整体必然低于128 MiB；沿用原整体拒绝门，超限保留全部现存前缀，不删字段、不降低精度、不改测试、不自动重试。

未来实际1/3/5图成功写入集合仍为113/126/139件；RESULT原4 MiB cap未变，源总4 MiB cap未变，所以既有按逐件cap求和的41.280315/78.153446/115.026577 MiB上界不变。它不保证任一输入/压缩packet能通过单件门，也不声称无限失败都可完整记录。

外控stage/source/原stdio/日志/控制码另用160 MiB、512文件门。ZIP只能在leader和整组确认不存在、完整原字节收齐后封包，close后fsync/CRC/逐memberSHA及whole raw namespace重新枚举。未知或存活一律HOLD无完整ZIP。native outer真实status与完整日志另存，不能造成自包含终态的循环封包。

## 唯一执行合同尚未GO

固定一个 -I -B child，禁止-O；300秒预算，清理最多一次kill和一次wait，共用10秒monotonic deadline。系统调用延迟如实记录，不称硬实时保证。旧run_child/settle/进程组探测源码完全不改，原控制错误路径也不放宽。必须先公开新candidate/control、root与peer源审，再明确一次GO；本文件、AST和首轮失败保全都不构成新执行授权。

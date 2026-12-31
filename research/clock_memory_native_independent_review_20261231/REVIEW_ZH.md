# Clock Memory159 原始执行记录独立复核

本审阅只读取已冻结完整归档，未导入候选 model、raw、adapter、qualifier，也未执行模型 ingest、原始显式列表参考、Core VM、HIA 或 native。独立读取器从保存的 JSON、SQLite 和实际 buffer 字节核对关系。资格原件保持不变。

## 已核对结果

完整归档 SHA-256 为 57c802c8314e4aa7b7f0dd26bfb8fa106f550db32ef7063a1a8a4a14e27e9219。2809 个成员包括2808个清单成员和清单本身；每个成员及冻结 source/input 清单的完整性均通过。实际镜像与冻结镜像一致，HIA source、Hepta pin、运行时依赖完整身份一致。

153条 owned 调用的请求键、原始3个参数、intent、receipt、completion、SQLite服务记录和完整 artifact 引用逐项相符。459个返回 buffer 均由其实际存储内容验证；两个只读 buffer 始终不变。91条正例的整个状态输出等于执行前冻结的 expected 字节，62条正常拒绝（54条码10、8条码13）保持整个状态不变。

五个固定样例组共86条连接使用了上一条实际返回的状态字节。独立解析校验了完整存储 Gene 的 sparse F/G entries、config、clock tag、首样本任意合法起点、后续连续时钟、availability、全部 i32 值及事件引用。对每条正例直接核对“新输入占首行、旧有效前缀移后一行、尾部不可用项为零”的字节关系和完整 canonical state identity，未运行原始参考转换器。

同时核对321个服务 artifact 的内容、元数据去重身份与DB引用。实际 acquired lease、image、generation、owner/session binding 与全部请求及回执一致；所有调用完成时间位于该lease生命周期内。底层lease inactive，owned lease released，owner closed且active/blocked为空。17次构建服务操作的intent/response与费用行对应，无replayed记录。

## 调用账目

- 153 owned native。
- 6 build native：baseline/candidate各3，冻结状态码均为0、0、10。
- native合计159。
- 另有6 Core VM解释执行：baseline/candidate各3，native_code_executed=false。不能把“未重新运行CPU模型/原始参考转换器”误写成所有reference执行为零。
- 本次审阅新增 native、Core VM、模型ingest、原始参考轨迹、自然任务样本均为0。

## 保留失败与范围

最初的只读结构查看器使用sqlite3.deserialize读取WAL-mode数据库快照时发生OperationalError。该失败及源码被保留。正式读取器改用完整字节一致的临时副本，以mode=ro&immutable=1打开，integrity_check=ok；未更改原数据库或资格字节。这是审阅器的读取方式修正，不是候选数值失败，也没有重放任何模型调用。

本复核依赖已留存的可信服务记录和外部固定摘要。哈希及可写数据库内容本身不构成执行事实的身份认证。opaque event引用不能证明外部设备观察发生。有限五组/62拒绝不穷尽全部输入，亦不证明编译器语义精化、通用记忆充分性、生产采纳、foundation model能力或性能提升。

Library上传因本地executor离线待补；完整私有归档保存在持久设备，公开派生仅含无私有路径和服务URI的审阅源、结果与已验证记录摘要，并保留原始归档摘要。

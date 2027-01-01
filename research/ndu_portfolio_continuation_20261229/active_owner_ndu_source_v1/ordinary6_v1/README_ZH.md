# Active455 原六项普通测试：一次实际通过与原件交付

原 test_active_contract.ActiveContractTests 的六个方法已单次执行通过。原 unittest stderr 报告 6 tests / 0.035s / OK；监督记录的 scientific_seconds 为 0.1863278069977241，退出码 0，ECHILD 清场完成。调用总次数为 1，没有因收取再运行测试。

本套件仅验证原固定家族／interval／显式费用域与三个测试自有 SQLite 事务。没有创建 ActiveSession，没有模型、provider、生产 bank、renderer 或 Work 调用。源码中的计划调用数仍是计划，未改成新测量值。原测试临时数据库按原方法清理；日志保留三次实际 owner.inspect 元数据，不声明交付生产 owner 数据库。

## 绑定与资源

原 455 件已接受源码完整保留，加 ROOT 源接受、launcher 和原 supervisor 后共 458 件 source。RUN、六个方法和三个 import roots 均保持原字。使用实际可用的本地 Python 3.12.16，绑定 CPU0、每进程 AS512 MiB、CPU20秒、科学20秒＋清场5秒、外层45秒。没有声称 aggregate cgroup memory 已被证明。

在执行前，正式 HeptaRuntime CPU evaluate 观察了三个 Colab 和三个 Kaggle 候选；当次均不 ready。Colab 是其他请求的 reservation，Kaggle 为 HTTP_ERROR 与 reservation。没有释放他任务资源、轮转账号或重放旧 UNKNOWN。本地路由依据与原安全输出保存在 transport/；这不是云平台永久不可用的结论。

## 完整原件

原 ZIP 有 468 个成员：458 source、9 actual 和 1 manifest。467 个 pre-manifest 原件、源前后身份及全成员 CRC／SHA 均核对。ZIP 为 2,170,789 B，SHA256 942f0084fd91df65126c2e1030830f4cddedbd5728764a533b41e3188a80f294。

archive_byte_carrier/ 保存该 ZIP 的 34 个原字节分块和完整索引；这份 ZIP 包含全部原 source 文本，不是摘要。按各 JSON 的 data_base64 解码，逐块核 bytes／SHA256，依 offset 拼接后核整份 ZIP。originals/ 另给九个 actual 原文及原 ARCHIVE_MANIFEST.json，COMPLETE_ACTUAL_TEXT_PACKET_V1.json 包含完整十原文和458源映射。原 RUN 为完整源码身份表。

同一次编排用35次文件分块读取完成 stdout 与 ZIP 收取；ZIP 本身为34块。收取耗时66.552秒，未重置900秒／512块上限。原ZIP、terminal carrier和私有云响应三件已保存Library v0并核本地xattrs，精确ID见DELIVERY_RECEIPT_V1.json。私有云响应不进入Git；其15,092 B原件仍留Library。

ROOT_ACTUAL_ACCEPTANCE_V1.json 记录独立验收：十原文、458源前后、467项manifest、六方法和三个SQLite观察、三Library metadata均一致。该独立验收没有重跑测试。后置原文提取只读同一已持久ZIP，不导入科学模块。

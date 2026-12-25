# C revision 02：补原脚本 RECORD 对照
父版 materialization_review_v1 的8件源和1199 B / 2ff71526ff254269e32499d1373d6d1bfbc083bd962299f2d157adcae4c8a066 原MF保持，不覆盖、不执行父版。
唯一校验逻辑改动：recovery_record_check.validate_records 的 scripts 分支在 original=member(...) 已返回原脚本后，先 matches(pin(original), digest, size)，再进行原有首行划分和唯一 shebang 改写。
已有完整 archive SHA 和 installed 转换关系本来有效；这项修正补齐协议声明的“每个源 payload 对原 RECORD”覆盖，不夸大为 archive 来源已失效。
原脚本不新增读取；仅对已在内存的 bytes 求 SHA 和匹配原 RECORD 两字段。未改网络/子进程/写权限、安装命令、全字节库存、原所有预算、失败保存或实际终态要求。
另外三处文件只更新 source 目录到本 create-only revision_02：recovery_install_io.py、materialize_runtime.py、REQUESTS.proposed.json。恢复物理 ROOT、两个未来未执行阶段 key/AUTH 路径保持。
AUTH模板、原SOURCE_BINDINGS与PROTOCOL逐字保留；未形成任何实际 C/D 成功、H、安装或科学调用。source_publication_receipt仍由Root实际核验。
REVISION_02.patch 对四个变更文件可逐字重构；其余三原payload相同。D 尚未物化，其后继冻结须绑定本版完整 source MF 和两个 helper 新SHA。

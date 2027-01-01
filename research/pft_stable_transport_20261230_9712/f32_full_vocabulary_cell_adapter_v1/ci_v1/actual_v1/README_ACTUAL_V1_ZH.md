# F32 全词表适配器：一次真实类型构建与九组合成控制

固定四份Rust候选在真实hepta-types依赖下完成一次编译，原九项指定合成测试全部通过。原始Actions run为53118138258、job164487012826，源提交f6181e51d938506becbc9c2e0fcdabb8805c2b4e。一次locked依赖获取、一次offline编译、一次test binary执行的七个管理阶段均正常退出0、完整EOF，无timeout、kill或UNKNOWN。

本目录保留完整原ZIP（1378043 B，SHA256 58d7b58bc57f03b75399c55d0e8dcf7d9d07bc536ea79172c5be991e3185c4f3）、原job文本导出、下载回读和Root保存记录核对。ZIP含27成员，展开1374271 B；Root核全部成员与本地原件相同。4候选、9CI源、226生产来源身份、228staging身份前后相同。source/lock及17registry包的锁与身份链已核对。

实际编译器为Rust/Cargo1.100.1，原生产声明仍为1.96.0。此结果是实际stable环境兼容性构建，不是1.96复现。真实types和sha2-asm已编译；HIA-native feature未启用。被编译的registry benchmark bin未执行。九项测试验证绝对三行替换、父头完整输出、失败raw保留、门错误拒绝、重复/UNKNOWN不再次分派等指定合成场景；真实生产owner、模型、HIA执行、CAS激活与整个工作区CI仍需独立接线验收。

原七阶段完整wait4 CPU合计6.667450秒；父自身截止最终JSON前为0.531498秒、wall19.692961631秒。因此已知CPU合计7.198948秒，但checkout、上传及最后写出不在此截止点内，不能报成完整workflow总费用。各阶段wall已包含于父wall，不重复相加；RSS不按阶段求和。

原CI作者完成两次只读元数据检查，均有929/929的工具可见结果；第一次完整JSON在临时store重置时丢失，明确保存为PARTIAL_RECORD。第二次同源同46输入恢复检查有81619 B完整逐项结果，先写入并fsync再保全到Git。两次元数据成本分开，没有重跑Rust/Cargo/CI/模型。作者身份见[作者报告](../../../f32_ci_saved_record_author_review_v1/SAVED_RECORD_REVIEW_V1_ZH.md)。

artifact保留日志、锁、清单和快照；不含10504368 B编译后ELF、crate正文或全部生产源。ELF的SHA仅为原receipt记录，不能称独立保全了可执行文件。原源码另由固定Git提交引用。

[Root实际记录核对](ROOT_ACTUAL_REVIEW_V1.json)保存具体范围；[真实owner审计](../../../f32_cell_owner_integration_audit_v1/REAL_F32_OWNER_INTEGRATION_AUDIT_V1_ZH.md)列出完整raw sidecar、真实body/head、跨阶段lease与实际恢复的具体缺口。

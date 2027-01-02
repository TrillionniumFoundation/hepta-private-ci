# Root唯一装配与派发

1. 审完整源、证明、资源与freeze；SOURCE_PACKAGE.zip仅含冻结成员加freeze，均S_IFREG|0600。只在新ROG根/home/qian-qi/HeptaRuntimeTasks/wsp-same12-record-flush-bd719729-r1/package物化，不能覆盖旧namespace。
2. 使用精确冻结ROG解释器与timeout，在新身份一次metadata。只装载control/runtime_probe，不能导入same12pkg；原typing alias所有检查保留。真实源/运行库前后观察和外部exit0保全后，Root才将RUNTIME_EXPECTED的qualified_by_root设true。
3. 原StageA ZIP、新完整source ZIP、真实runtime、finalreview与Rootadmission为恰好五输入，固定private_inputs。prepare_local.py只create-only装配，不改变profile、权限或旧记录。
4. ROOT_REVIEWED_LOCAL_TIMEOUT枚举保留，表示ROG上的直接timeout。Root须绑定真解释器/timeout、单核、nice≥15、原600秒+1cleanup、stdout/stderr上限和H资源。metadata外层仍30秒。换host不增加worker/owner/臂预算。
5. 新science只有Root可派一次。执行前正常Library检查点收集必须就绪；运行期间只读取已闭合成员。完整/失败后收回全部原目录、输出、provider真实终态，上传成本单列。
6. 所有模板仍false。原cold/warm/三臂及其UNKNOWN、丢失身份禁止重放。metadata成功不是science准入，source review不是实际完成。

数值规模、完整KKT与F32 coarse-halving不变。若任何时间/位宽/输出门失败，保持INCOMPLETE_NOT_COMPARABLE；部分BP不能与DIRECT作最终公平排名。

## 新观测增量

本版 source/phase_metrics.py 必须包含在 SOURCE_FREEZE 与 source ZIP 内，worker 通过原 TaskLoader 读取。旧 source/runtime_probe.py 原字，same12pkg.* 的原有排除规则只是区分任务源与系统运行库；任务源仍全量前后 hash 验收。不得把这一排除当成无绑定新模块权限。

先读 RECORD_FLUSH_PROOF_ZH.md、SOURCE_DELTA.json/patch 和静态 AST 结果，尤其 observer 只是观察、失败可能改变完成前缀、原资源门不扩展。Root 科学许可在真实新 metadata 完整终态后另给，当前全 false。新增私有 PERFORMANCE 文件同属正常完整/失败 artifact 收集，无网络后台或新增进程。

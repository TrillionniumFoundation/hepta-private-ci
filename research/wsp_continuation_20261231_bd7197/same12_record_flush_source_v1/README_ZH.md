# Same12 单记录 token 刷盘与阶段观测 r1

本包仅源码，独立身份 wsp-bd719729-same12-matched-execution-v5-record-flush-r1。原 Schur 数学、DIRECT、128 次 scalar F64 反向图、严格 warm 工作集、所有 379 行 KKT、原 coarse-halving F32 和全部预算不变。新接口不能自行派发，Root 拥有新的真实 metadata、admission 和唯一科学执行。

## 已做的最小变更

每条 canonical JSON 记录生成全部新 token 后、第一次物理引用读回之前，统一对 dirty 对象 fd fsync；rollover 先 flush 再关闭。每次引用仍真实完整 pread 并逐字比较，独立 decoder 仍把整条记录精确恢复。结果与二进制格式不变，没有跨科学步骤缓存或跳过独立检查。

所有证据写入先扣完整尝试字节与新文件数，partial IO 失败不退款，最终真实目录库存仍权威。每个既有 checkpoint 增加一份累计阶段/IO私有成本快照；最终 control 有同类前缀。新文件仍共用原 20 MiB science 和 23 MiB run 门。

source/phase_metrics.py 只观察 wall/CPU、context switches、block operation counts。区间含子调用，不能简单相加；没有直接测 scheduler wait。原 wall/CPU 差距不能单独证明 IO 瓶颈，也不预报该版本速度、128 完成或质量增量。完整证明见 RECORD_FLUSH_PROOF_ZH.md。

## 原字与前史

history/schur_r1 保留所有本次改写原件、原 freeze 和完整 Git readback 表。其余沿用的数学源和控制外层原字未改。完整旧 source tree cfc30219012f4ad04cb6e524bc454becfbf354ab 仍不可变。旧失败、输出丢失和 Schur 60/128 都留在 FAILURE_HISTORY.json，不重放旧key，不补造未取原日志。

新的 ROG 根为 /home/qian-qi/HeptaRuntimeTasks/wsp-same12-record-flush-bd719729-r1。禁止把唯一实际证据放在临时 ChatGPT 文件系统。SOURCE_PACKAGE.zip 包含所有 freeze 成员加 freeze，明确 regular 0600；Root 正常外层及只读 Library checkpoint 必须先就绪。

运行时保持原 ROG typing.py 精确 pin 与全部 alias 检查，新的全源和实际运行库 metadata 不能复用旧 admission。所有模板的科学许可保持 false。当前只完成字节准备、Git 保全与明确的 AST/compile-only 元数据；没有执行新目标或组件fixture。

# Agentd warm v2 执行与消费合同

## 固定身份

本源不是原失败 H 的重放。旧原始 H 为 1a2b0e9a25c-d253-2cbe5，唯一 Cargo 的保存 receipt 为 returncode −9 / absolute_deadline，process_group_absent=false，八测试全部 not_run。旧11原件已完整读回，正常提交4f9d3ab5a93027bcc8c20094d8726b2d13cd2ba8。历史 PID/PGID 未记录，保持 null。

新 SOURCE / OUTPUT / AUTH 分别是同任务 source_v2 / run_v2 / transport_v2/AUTH.json。保留源码实际 commit eed3f9e1e63c775135294da4c539c4361befa3c0；不把仓库后续其他生产改动装入这次 workspace。原10492源码、2268 cache以及原锁/default features/ci-test/-j1与原8个精确名字不变。

## Root 在派发前填的两个文件

AUTH.template.json 的 approved 与两个授权布尔值均为 false，source_publication、observation_actual 的 receipt_pin/publication 仍为 null。RESULT/MF 两 pin 已从真实成功观察的正常提交 d93b459fb5add2ae027b294ef1a5039ef4261221 全文读回绑定；这不代替完整13快照收件或 Root 授权。模板不能运行。Root 在完整阅读真实观察原件及终态后，再明确接受有限观察范围和这次写域。不得以 source-only 计划预填成功。

OBSERVATION_RECEIPTS.template.json 只接受原实际材料：

- request：原 typed 请求的完整 JSON 对象；
- dispatch：原 start_response 的内层返回对象（含 job、launch、audit_recorded 等），不是整个 Root wrapper；
- status：原完整 terminal status；
- read：原一次完整双流投影，stdout/stderr 包含 bytes_hex、UTF-8 text、offset=0、next_offset、size、eof；不能只保存选摘；
- publication：真实原件正常发布的40位 commit；
- Root_review：明确 accepted、RESULT/MF 原 pin、接受的有限未知范围。global_writer_absence_claimed=false，observation_itself_grants_compile=false。

运行代码逐字段核同一 job ID、原 argv、source-freeze、AUTH SHA、本观察固定 H180 / 1GiB / CPU100；核真实完整双 EOF、字节数及 stdout 内 RESULT/MF pin。新暖 H 的实际 AUTH 本身全文 hash 进入唯一 argv，不能用预期 request_digest 伪造实际 receipt。

## 执行顺序

1. create-only 创建 run_v2，验证新源8件+freeze、完整外源、原runtime15项和显式新AUTH。
2. 通过保留观察器的只读函数完整读旧MF/10原件、原source9+freeze/原AUTH/11 external，核原失败、原完整准备与10492文件映射。不调用任何原冷复制函数。
3. 完整读新观察13原件+MF，核 before/after、FIX01 freeze、有限进程结果和 Root 原H回执；观察本身不授权编译。
4. 当前 compiler 完整 profile 必须等于已保存64682B / 76838ac4... 原profile；本次完整 source/cache 内容和四树metadata必须与观察 AFTER一致。target至少有真实文件。
5. 原祖先配置、当前整根12GiB/2GiB余量、当前受限process检查全部通过；所有此前 Python close 均无错误才记录 admitted。
6. 唯一原 Cargo --offline --locked --lib --no-run --profile ci-test --target x86_64-unknown-linux-gnu -j1。Owner7新cadence60使用同任务cache/target/tmp。
7. 唯一真实编译产物复制并完成独立身份；对副本一次完整 --list，明确八个新名无漏/无空过滤，再依原顺序八次独立 --exact --nocapture --test-threads=1。
8. 尝试完整收尾，保存第一错误、所有已完成命令及案例前缀、完整argv/双流/receipt、compiler首末、source清单、WARM_ADMISSION/WARM_AFTER和RESULT/MF。二进制另由manifest.execution_artifact固定其真实位置与pin。

## 实际成功必须同时成立

外层 H 必须真正成功、完整、durable、双EOF且未超时/取消；RESULT schema是hepta.agentd-neuron.warm-qualification-result.v2，passed=true、passed_cases=8，phases admission/warm/rust全completed，first_error=null，cleanup_errors/python_cleanup空。十个原command.complete全部true、每个原Owner passed/close/EOF/PGID/Wait/ECHILD门全过；测试断言ok本身不能替代Owner完全关闭。

固定输入首末必须相等；当前workspace全内容与metadata不变；原2268缓存与十pair原规则必须成立。Cargo允许生成额外cache/target/tmp，额外生成文件完成全量 metadata 扫描，保存数量与 canonical hash；不另序列化 target/生成 cache 的整张逐路径表，也不声称其全内容 hash。独立执行产物必须complete，原件与副本全内容及metadata首末匹配。

Root还须完整读取和核对最终MF、所有命令与其产物记录、最后H status/read。任何FINALIZATION_FAILED、非零H、缺终态、缺原件或late输出错误都不算通过。保留本轮失败，不清理、不自动重放；如果发生新失败，必须另行解释和冻结后继。

## 范围

原8例含真实Agentd owner、Fleet/readiness、FinalUse、DurableInferenceControl、NeuronMicrobatchWorker与journal/witness链，使用固定测试矩阵，不声称部署权重、真实媒体encoder或NDU全局最优。旧40/Native35/CLI/Owner7资格不重跑。冻结运行计划的四个 actual 槽继续为 null；已发生的只读观察单列于 OBSERVATION_PRECONDITION.json。新 warm H、artifact、八例及 Root 批准仍为空。

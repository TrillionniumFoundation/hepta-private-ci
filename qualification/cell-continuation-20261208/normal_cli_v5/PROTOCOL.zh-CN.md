# 普通 learned 软件任务链：请求、原件和成本协议

本目录是待执行 driver 源码；不是新的已运行证据。只做了 Python AST 语法解析，未导入 driver、启动子进程、运行测试、模型、程序、梯度或行为抽样。根端在 V8 原生门禁和 fix/fmt 完成后冻结本协议的实际参数。`normal_cli_v5` 是 driver 版本；V8 是拟对应的原生门禁 epoch。

## 五条普通命令

顺序固定为 CREATE → PROGRAM → TRAIN → COLD → LEARNED-PROGRAM。全部使用同一个完整 SHA 校验后持有的原 native executable FD，通过 `/proc/self/fd` 启动；每条命令前后复验同 FD 的设备、inode、模式、长度、mtime、ctime。CREATE 前完成 driver、完整二进制、Python 源、assets、basis 与两原 workload 的核验和耗时记录。

前四条沿原程序/训练/冷恢复合同。最后一条 operation=`learned_research_program`、schema=`hepta.learned-research-program-command.v1`；candidate 的 payload/readout/full_manifest/native_dataset 四 SHA 来自本次真实 TRAIN publication，并与本次 COLD 全模型原件交叉核对。它直接进入 learned 消费，不先插入 shadow。`predecessor:null` 只允许真实最初 Replay rev1→rev2；source session 与 decision ModelUse 都用预先给定的新 ID。

本轮不调用 warm-start/gen3 命令。旧 V4 namespace、过期 grant 或旧签名都不被续用。原 V4 配置 SHA `1d13b8e0d0ae4fbd8a9bbac6edf98b15fd1994b4c4d86a0769f6a1819dcc7bd3` 仅固定已有 workload、公开输入、basis 和预算。新 output、namespace、run/attempt/Dataset/ModelUpdate/ModelUse/session 身份明确变化；不按 V4 的返回选择规则或新任务。

## 冻结输入

`run_normal.py --config ABS_CONFIG --config-sha256 SHA --execution-pin ABS_PIN --execution-pin-sha256 SHA`。

config 精确顶层字段为 `schema, namespace, output, process, program, training, learned_program, source_session_id, decision_model_use_lease_id`；schema=`hepta.actual-normal-learned-readout-experiment.v1`。process 与原 V4 完全相同；program 与原 V4 program、learned_program 与原 V4 next_program 除 directory/run_id 外逐字段相同。目录固定为新 output 下 `software-task`、`gradient`、`software-learned-task`。training 除目录与三操作 ID 外逐字段相同。

execution pin schema=`hepta.normal-learned-native-execution-pin.v1`，由根端在真实门禁完成后给出，包含：

- `config_sha256`、实际 `compiled_source_commit`、`native_binary:{path,sha256}`。
- `gate:{directory,result_sha256,postfix_result_sha256,required_passes}`。实际 RESULT 仍须原 `TEST_PASS_POSTFIX_PENDING`、源码完整未变；required_passes 精确列出各真实 gate 的名字和 count，至少 core、cli。POSTFIX 必须实际 build/fix/fmt 均返回 0、测试后无重测、binary 未改变。参数不能代替真实门禁原件。
- `baseline_config:{path,sha256}`；上述完整旧配置 SHA 不变。
- `driver_source_pins` 精确包含本目录 `native_io.py,validate_originals.py,costs.py,run_normal.py` 四份原完整源码。
- `prior_attempt_records:[{path,sha256},...]`，保留历史失败、UNKNOWN 和 V4 工程结果的原始成本回执。缺失成本不得补零；旧科学操作不得自动重跑。

原上限保持 namespace 900000ms、Memory 600000ms、ModelUpdate 60000ms、数值 5000000µs、每次 source 30000000µs、actor 30000ms、feature 60000ms、新 source session 120s、decision ModelUse 60000ms。所有实际原 owner/ancestor 的更早截止仍有约束力。

## 原始事实验收

只读验收按原字节串接完整六帧 learned semantic source、ModelUse 全部 scope/source/lease、原 score 和唯一 OS word、完整 Decision append bundle 与原 ACK、两 actual Registry witness、独立 FinalUse witness、一次 65B release、真实原 actor terminal、完整 Observation、两个 Observer 签名、原 Outcome ACK 与当前 Memory reception。Python 只核原件的完整性及一致性；原生接收器执行真实 owner/签名/当前性验证。它不产生新权限。

真实 actor 必须原终态且进程组消失得到确认；UNKNOWN/部分输入/原件归档失败保留原返回后停止。已发生程序的历史 Outcome 与后来的 source postcheck 分开记录。观察到任务失败也可以完成工程机制验收，不能把失败标签抹掉。

完整行为质量固定 winner=3×2^30、loser=2^30、abstain=0；公开 tie 规则不变，唯一 OS u32LE 使用 left-first CDF。验收重算同 cached features 下 authored 0.5 基线、两组 μ、TV 和同 word 的未执行反事实动作。**TV=0、同 word 动作相同都不触发拒绝、重抽或重选任务。** 单次未执行反事实没有 outcome，不能计算该反事实效用。

## 成本和结论边界

成功路径预期实际 4 次冻结 Qwen forward、2 个程序返回、1 个真实训练行上的 4 个梯度步、2 次新任务 readout dot 和 1 个行为随机字。32B FinalUse anti-replay nonce 与正常 key/issuer 随机性单独保留，不能称第二次行为抽样。实际数目必须来自回执；失败路径只记录已观测值，缺失仍为 unknown。

每条命令保留真实 PID/退出码/stdout/stderr/request/receipt SHA、墙钟和 wait 返回的子进程 CPU。TRAIN 原 runtime 完整哈希、preparation、数值进度、途中步骤和已付算术计数均保留；COLD 必须 0 重训。source scope、Artifact 检查、actor interval 等是相互包含的诊断项，**不能加到完整命令时长上重复计费**。driver 总时长另含前置哈希、归档、只读验收；最终输出标明测量截止点，durable supervisor 的完整作业时长另保留。未测设备能耗不伪造为 0。

工程成功只证明本次完整 gen2→learned Decision→实际任务→独立标签接缝。分别报告模型被用、μ 是否变、实际抽样动作是否变与任务失败/成功。没有同信息/同预算强 ordinary 比较、独立新科学样本或旧能力保持证明，因此仍为 `independent_science_n=0`、`NO_ADOPTION`、无正式 qualified risk、无系统净收益结论、无 gen3 训练与 RSI 结论。

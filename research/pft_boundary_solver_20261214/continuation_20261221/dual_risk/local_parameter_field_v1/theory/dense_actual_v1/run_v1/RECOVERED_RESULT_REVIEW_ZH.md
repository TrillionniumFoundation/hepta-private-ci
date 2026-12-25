# 已完成 dense 实测的现场回收与范围审计

## 结论

原 `dense_actual_v1` 实测已完成，不能再按“只有冻结协议、尚未实测”安排第二次前瞻验收。本次只回收既有结果，没有调用模型、重新拟合系数或抽取新样本。原过程 `1a29a123444-d253-55b9` 的权威终态为 succeeded、exit 0，无自动重试、超时或取消；终态时间为 2026-12-21 19:27:07.020 UTC（纽约时间同日 14:27:07.020）。

本目录的 [RESULTS.json](RESULTS.json) 是原文件逐字节副本：135785 字节，SHA256 `008b1ff2a22e5e0258771057c9e234bbe4f6bd2fffbf59766a95a47180732835`。它报告 27/27 科学门通过。完整数组的独立复算属于另一项审计；本报告不把 JSON 自述替代独立数组核验。

## 原始身份与执行

原固定源提交是 [5a2bee2f68a8856541198d034a680ea313cf9aad](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5a2bee2f68a8856541198d034a680ea313cf9aad)。原 MANIFEST SHA256 是 `2e871024b4d64e62014826e27a2dd9b3f2d08c5ffb255006d5395d32a47f6eb7`，run.py SHA256 是 `a09d881673e318227441379f990375317d7398f3bf7035b5a80274d43d8e9c73`。原启动请求传入该 manifest 和已保存的 `dense_mixed` 候选，没有重新求解候选。

[ORIGINAL_PROCESS_RECEIPT.json](ORIGINAL_PROCESS_RECEIPT.json) 保存原 job 的权威状态、完整 stdout/stderr、规范化参数及资源请求。原请求为 CPUQuota 200%、MemoryMax 2147483648 字节、nice 15、外层 600 秒；runner 参数为 540 秒，四个数值线程环境为 2。资源数值来自 durable request，本次没有另测 cgroup 内核状态。runner 自身明确写出 `provider_postconditions_evaluated_by_this_runner=false`，因此不把其结果 JSON 当作独立的资源执行证明。

原 stdout 138 字节报告 completed 和 all_scientific_checks 为 true。stderr 50 字节仅为 torch_dtype 的弃用提示。日志权威状态完整、持久、未截断。原始含主机路径的 request 私下保留在仓库外；公开回执不包含该账户 home、模型绝对路径或连接端点。

## 结果范围

| 项目 | 原始保存结果 |
| --- | ---: |
| 目标路径的实际概率 | 0.9510000288485206 |
| 未编辑父模型的相同路径概率 | 6.477002314498024e-58 |
| 不提供目标 token 的自由 greedy | 33 步含 EOS，与目标完全一致 |
| 旧面板和前瞻面板 | 7 个面板，共 368 行 |
| 368 行激活数 | 0 |
| 368 行全词表 F32 logits | 逐位不变 |
| 旧 96 行原 28 列风险 | 0 |
| 旧 96 行全词表风险 | 0 |
| teacher 最大实际输出振荡 | 17.30512809753418，小于固定 G=18 |
| backbone/head 次数 | 各 182 |
| 模型前缀数与输入 token 数 | 467；61360 |
| field 次数与行数 | 41；434 |
| runner 墙时与 CPU 秒 | 11.329069768078625；12.054987128 |
| 最大 RSS | 618544 KiB |
| field 墙时与 CPU 秒 | 0.020951886428520083；0.03714246600000015 |

七面板包含原来已暴露的 304 行和这次固定协议的未来 64 行。未来样本由原程序在加载模型前持久化，随后已经用于验收；它们现在是已暴露样本，不可再充作新的盲测集。本次仅恢复原 [FUTURE64_SAMPLES.json](FUTURE64_SAMPLES.json)。

本次实际验收对应 33×50304 的 F64 `dense_mixed` 系数、F32 输出及 hidden-dependent 局部参数场。其缓存能量为 0.13644333046409543，stationarity 7.44122453377738e-8。它是原预先保存中间表示的一次另外冻结的实际验证，不撤销 `dense_stored` 主表示 stationarity 超门的旧失败，也不是新的优化结果。它不等价于求出整个 LLM 的唯一全局权重，不能代替跨任务泛化、全域训练收敛、去中心化加速或随机 FBSDE 实测。

该 64 行验收没有宣称新的总体 0.01 风险上界。旧 G=17 的 5092 样本界也不能直接用于 G=18；需要按新幅度和预先冻结统计协议处理。保留集不变说明有限面板的实际保护结果，不说明任意分布上的零风险或正迁移。

## 字节回收和旧状态标记

[RECOVERY_RECEIPT.json](RECOVERY_RECEIPT.json) 记录三段固定 version 的只读传输、各段 SHA256、完整重组 SHA256 以及其它小文件身份。RESULTS 的读取版本为 `66306:45627018:135785:1797881226147819739:1797881226147819739`；三段偏移为 0、65536、131072。没有传输大数组。

[PUBLIC_ARTIFACTS.json](PUBLIC_ARTIFACTS.json) 保留原 16 个结果文件的完整清单与 hashes；full logits 的 NPZ 仍在原执行主机。该清单的 `github_binary_archival_performed_by_runner=false` 意味着程序没有自行归档二进制，不能表述为原始大数组已在 Git。

[RUNNING.json](RUNNING.json) 是启动时的不可变旧快照；[COMPLETION.json](COMPLETION.json) 和权威终态说明已经结束。上级 [DELIVERABLE_MANIFEST.json](../DELIVERABLE_MANIFEST.json) 是准备阶段快照，其中 actual_model_runs=0、future_draws=0 不是最新执行状态；保留原字节，不事后改写历史。

## 静态 runner 核查

已逐段读取固定 runner 及其数据、观察、field 和 runtime 依赖。对这次固定实例未发现阻止其有限范围结论的静态正确性错误。未来 64 抽样是均匀有放回，保留重复，不按旧结果剔除；保存全部 50304 列，并按实际标签计算 NLL；old96 的 64/96 与 32/96 权重及二分之一平方风险一致；greedy 接口使用实际 argmax，没有接收目标序列。零门分支直接返回原 F32 数组，父模型与系数身份在前后核对。调用预算与样本长度公式一致。字段计时包含门距离、内积、写入和零激活行的计算。

资源约束依赖外层 runtime；有限样本和单一目标的科学范围如上。冻结协议和源码未因本次回收而改动。

## 其他现场已有成果

另见 [LOCAL_PROGRESS_INVENTORY.json](../../../audit/prior_recovery_20261221_0bf8/LOCAL_PROGRESS_INVENTORY.json)。该清单相对固定 5a2bee2 基线记录：

- `theory/shared_kernel_field_v2/run_v1/RESULTS.json`：已有三个 fixture、337 个生产检查；结果 SHA256 `d9da17da42b3bfd8f30e8cf8bd0d72f142d253c05ea483135b29972a95f9f6bb`。
- `audit/shared_kernel_field_review_v1`：已有独立保存解复算 713/713；RESULT_REPLAY SHA256 `0f7b7c4a544f5fbc3ac8a244ed55067431e1fdd1c512ee96eda4e66014bd4483`，原 job `1a29a057886-d253-54a3`。它使用 F64，保留近零负 gap，不声称严格向外舍入包围；不调用模型、优化器或新样本。其原审阅正文和交付清单已按原字节回收。
- `theory/matched_noise_fbsde_v1`：现场已有 PROOF_ZH.md、PROTOCOL.json 和 check_synthetic.py；成功目录读取只见这三文件，没有正式 run 目录。已有独立数学/源码 review 已回收。后续补充不能将其 HJB、匹配扩散、Gibbs 终态及 FBSDE 主体重复计作新的理论成果。
- `native/shared_backbone_batch_v1`：固定 Git 5a2bee2 只有准备材料，但连接恢复后的精确现场读取已确认原正式实测和分析都已完成。原 job `1a299f7095d-d253-536d`，原保存数组独立复算 1434/1434；三轮 B=8/B=32 模型区间中位吞吐分别为 B=1 的约 2.51564/2.76644 倍。原 10 个小结果/分析文件已回收，完整独立复算文件只核对 664519 字节及 SHA256 `2c8f0ce64dab9f2937e860c1998349e2ff44c4187acc1a6126e20c824db051f1`。没有复制大数组或启动模型，具体范围见该目录的原 RESULT_REVIEW_ZH.md 与补充回收回执。

这次会话的额外目录元数据扫描 job `1a29b3d6e87-d253-6d29` 返回 launch_unknown，后续权威状态读取同样被传输失败阻断。它仅运行目录元数据脚本，30 秒、1 CPU、128 MiB，不导入或执行模型，也没有自动重发；不要把它计作新的实验。

补充回收已将 matched_noise 的三个原始文件一并保存。原目录扫描 job 在连接恢复后的状态查询返回远端私有 job 目录不存在；没有宣称该扫描成功，也没有重发启动。

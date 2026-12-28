# v6 ROG 有界协调器

此合同只描述 `run_bounded_rog_pipeline.py`。27 个科学源与协议已分别冻结，host 不修改它们。

authority 必须绑定真实 Git 预注册 commit、协议身份、逐字 readback、readiness 收据，以及 driver/prepare_packet/prepare_protocol 三个 host 文件的完整 hash。driver 在任何科学前检查三文件身份。只接受明确的 `authorized_bounded_rog_fallback`。

root 提供现有绝对解释器路径，运行时保留该入口，符号链接 realpath 只记录，避免丢失虚拟环境。第一子进程只导入 NumPy、SciPy、threadpoolctl 并记录 Python/库/线程池/affinity/nice/limits；不安装软件，失败时科学阶段为零。

顺序固定最大 95 个科学阶段：compile 1、四 witness×五 family 的 fit 20、TRAIN 验证 2、TRAIN 聚合 1、selection/seal 1、物化 1、entropy 1、test 32、全局聚合 1、fixed-eta support 32、support 汇总 1、statistics 1、finalize 1。若五个选择完整 checkpoint 都逐字等于 E6，第 27 阶段按预注册 identity 出口结束，test 世界为零。无重试、换种子或预算调整。

每子进程 pre-exec 真正设置 CPU soft/hard=45/46 秒、AS=1 GiB、FSIZE=4 MiB、core=0、nofile=64、单核 affinity、nice 至少 15、60 秒 real timer。外层 H 应选择 nice≤15；若父 nice 已更低优先级，子进程保留实际 max(15,parent nice) 并记录。科学 entry 再核资源与线程池。subprocess 的 65 秒 timeout 只是最后兜底，不延长科学 entry 的 60 秒期限。父总 wall≤7,200 秒、CPU≤600/601 秒，正常完成立即退出。

每阶段独占创建 packet、execution、stdout/stderr 文件。source_entry stdout 不覆盖，也不是唯一完成依据：返回码为零，STAGE_COMPLETE.json 与 ZIP 的 request/protocol/source/input 快照、全部成员 hash 均通过后，工件才进入下一阶段。任何超时、非零退出、缺失回执、限额、runtime 或身份失败立即停止，原失败目录保留。

工件按 SHA256 内容寻址保存，重复模型在 objects 仅存一份。仅 finalize 的研究 staging 允许替换为保存的完整原 gzip；immutable candidate、失败门与 raw fit 不删除。整原 checkpoint 只在真实 selection seal 后首次读取。

HOST_FAILURE 记录失败子进程 CPU；PIPELINE_RESULT 区分完成科学子进程 CPU、全部子进程 CPU（含失败/依赖预检）、协调器 CPU 和 wall。不可只报告成功阶段或 solver 成本。

root 提供 `--prepared`、`--authority`、`--run-root`、`--original-checkpoint`、`--interpreter`。run-root 必须不存在。最终总账为 PIPELINE_RESULT.json；按 hash 汇集的逻辑文件索引为 ARTIFACT_INDEX.json。root 可先读小总账与结果，再按索引打包私有证据，避免把全部测试图下载到紧张的工作盘。

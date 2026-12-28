# 两代采用链的固定 38 项人工验证

唯一原作业为 Pocket4 `1a2a50491ad-d253-16460`，原 key `fcf2-chain-ledger-38-qualification-v1-20261223`。权威退出码为 0，无取消、无超时、无自动重试，stderr 为空。38/38 固定人工案例全部通过，全部八份科学源码在执行前后保持原字节。

本片检查原记录投影的结构、顺序和精确指标：固定七臂八种子、每单位两代、第二代完整实际保留父头、固定 Q/K 与共同 profile、失败和成功调用全局去重、真实 next-use 的身份及实际已提交分数、112 个关闭记录后的唯一 E 解封、三次独立的 E slot，以及失败仍保留在八种子分母。全 56 单位案例保留完整人工输入、所有操作和原拒绝，不以人工通过数充当 Reader/训练次数。

内部记录的 wall 为 658931129 ns，process CPU 为 635078199 ns，累计峰值 RSS 为 69066752 B；末次结果写入和退出由原 runtime 时段覆盖，不能假称包含在此前内部采样。原合同为 120 秒外层上限、512 MiB、CPUQuota 100%、nice 15；没有为达到时长而延长计算。

Reader、HIA、UCI、训练、实际采用均为 0。此模块总是报告 actual_runtime_provenance_verified=false、cost_limits_verified=false、rsi_verified=false。真实 CURRENT/owner/原 Reader/Cell 日志必须由 A2 检查；成本由单独账本核对。这里不授予执行或采用权限。人工正例 Brier 差值 7/64 与 5/64 只检验状态机，不是任务效用。

原 V1 独立审查发现失败 receipt 没有与成功操作共享全局去重；正式执行前修复并新增两个固定案例，V1/V2 审查、未执行草稿及差异全部保留。资格只执行一次，没有把失败后重跑改写成首次成功。

原始日志、BEGIN/RESULT、38 份逐案原件、源码、GO、两次独立静审及所有保留草稿均按原字节归档。分片按编号连接后即为 RAW_EVIDENCE.tar.gz；MANIFEST.json 列出归档每项的字节数和 SHA256。归档不再 import 科学模块或执行资格。

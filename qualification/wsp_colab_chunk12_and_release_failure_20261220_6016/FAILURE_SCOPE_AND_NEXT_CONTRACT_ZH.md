# 新分块 release 的第一次正常准备失败

普通 native upload 已成功，155795 字节 ZIP 的三片正常 readback 重组与冻结原件完全相等。source staging durable job `1a295476ee0-d253-d08` 原终态 succeeded/exit0/output_complete/output_durable；原 SOURCE_PREPARED 为 5995 字节、SHA `bc22b61bb642f0658719e29b2e5d92c2e02df689b33744d94e063508c8adddcd`。39 件共 542004 字节随后全部通过正常 h 文件读取，与冻结源逐字相同。

唯一 release prepare durable job `1a295497b1c-d253-d2c` 真实 exit2、failed、timeout false，stdout369 字节和 stderr28 字节完整。原报错只记录 `pinned_stage_publication_dispatcher.DispatchError`，阶段 PREFLIGHT，copied=[]，partial_targets_retained=false，registry_writes=0；CPU0.024330966 秒、wall0.024556702002882957 秒。没有执行 CAS、重新安装或自动重试。随后正常 registry 全字读取仍为原 17277 字节、SHA `d26d1aa95edec571a5ef86fb0d7c544ab0d7291bae6c52bb6472da025a5ddd4b`。

完整原 dispatcher 的 `_release_map` 要求 `runner_sha256 == files['remote_runner.py']`，并要求该 runner SHA 在所有保留 job release 中唯一。冻结 candidate 同时保留旧 `private-inputs-phase-receipts-v1` 和新增 `private-inputs-phase-chunks-v1`，二者均使用 `620c79e53c8ecac05dfa544b5241b4d628ab3caa21aec042c47ca26cba38faea`。所以 candidate 必须被原 `DISPATCH_RELEASE_MAP_AMBIGUOUS` 门拒绝。现场回执未含具体异常字符串，因此不把这项确定的候选缺陷说成已经直接观测到的唯一异常位置。

该门是原正确的版本身份合同，不应删除旧版本、重定义 runner hash、放宽唯一性或用空注释/无用常量改变 SHA。下一修订应使新 runner 实际验证其固定 adapter/private-protocol/sink source 身份和声明的 chunk 传输合同，并把绑定的 manifest/archive/chunk 信息作为声明性上下文报告到新 runner 回执；它仍不能把自己的声明当作成功 PUT 的实际证据。新增行为需要限定的独立功能资格。原 12 项真实传输功能结果继续保留，不重跑；原失败版本完整保留，通过同一 release 任务的显式修订续接提交审阅。

真实两块云 probe 和 Adam 都尚未执行。原 QP 的未知云状态不受此次本地控制源码准备影响。

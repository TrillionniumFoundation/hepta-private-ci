# 冷恢复 CURRENT 重复读取修正（未测试源码阶段）

父线新 realm v3 的首 worker 实际 exit 0、完整输入 252,348 B、15.386506896 s；完整 checkpoint 已保存，整条 nextest 在 60.011 s 截断。父线 v4 仅将该集成测试总 harness 增至 180 s：首 worker 同样 exit 0（15.285223420 s），Artifact transactions 0..4、signed CURRENT、snapshot、完整 payload 和 958,526 B 原证明均已持久化；没有 restored intent/worker，131.349 s 时真实 Memory Replay deadline 拒绝在冷 prior preview。两次为独立 fresh realm，旧原件不续跑。

本源码阶段不改变 worker 25 s、Replay 30 s、ModelUpdate 60 s，不重执行旧软件任务，不修改冻结的 127-file Python epoch。尚未编译、执行、fix 或 fmt；这些实际时长由父线原 job 回读，完整原件仍由父线门禁归档保存。

## 保持的权限条件

每次 prior 检查都从原 ArtifactOwnerCurrentReader 新读真正 signed CURRENT 和精确 snapshot；原 required floor、fork/rollback、expiry、候选完整 manifest 与 eligibility 检查不变。新 current_observation_for_owner 在真实 opaque VerifiedCurrentRegistryView 移入 RevalidatingCandidate 前，将同一 view 交实际 LearningArtifactOwnerService.revalidate_current_registry_view。该 owner 按自己的 recovery 状态、storage binding、私有 registry head/record count、trust 和 signer/expiry 校验；没有从摘要重建 view，也没有缓存上次 CURRENT。

因此仅删除原 count prior 中第二次 owner.current_registry_view 全盘读取。原 full V2 manifest 仍由真实 withdrawal_registry.admit_manifest 校验；source Dataset 精确匹配仍保留。RevalidatingCandidate 仍要求新 registry 中相同 manifest 和 eligibility，随后 count 层核该 manifest 对应完整 V2 projection。

新增真实不同 owner 负例：同一 reader view 对原 owner 通过，对另一个实际 owner 拒绝并永久关闭候选；callback 原返回与失败 postcheck 分开保存。原真实 head advance 与 Memory withdrawal 测试改为使用新 owner 方法。任何 refresh 不确定仍关闭原候选，不能旧 view fallback。

## 计时口径

记录 full Dataset admission、Dataset current 次数/耗时、prior current 次数/耗时、callback 与完整 scope；common refresh 另记真实 Memory checks、CURRENT reads、owner checks、candidate check 的次数和耗时。prior、Dataset、Artifact 时段嵌套，不能直接相加。失败错误包含当次已收集的实际 cost；成功 preview 与实际第二 worker scope 保存 PRIOR-PREVIEW-COST.json / PRIOR-ACTUAL-COST.json。记录失败不丢失已返回的 child 结果，其失败附入独立 postcheck。

## stdin EOF 审计边界

固定 201de28 child main 先执行 sys.stdin.buffer.read(16 MiB + 1)，完整返回后才进入 apply_request；restore/observe/retract 都在该函数内。header 读取和 Python 模块导入发生在 EOF 前，所以不能声称没有任何进程副作用。当前首 worker 已成功，故本阶段不据推测改 pipe 检查频率；若后续优化，仍必须同时证明 source 暴露权限、ModelUpdate admission、真实 deadline 和最后 EOF 前的 current 门禁。

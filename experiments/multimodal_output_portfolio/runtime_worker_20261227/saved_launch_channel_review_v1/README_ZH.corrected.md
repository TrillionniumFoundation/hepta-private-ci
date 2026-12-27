# T 启动通道：保存证据与源码审阅

## 结论

当前 T 恢复请求已经正常成功。首个请求仍为历史执行未知；已保存证据不能定位它在 SSH、远端解释器、目录建立、helper 返回或 ACK 校验的哪个阶段发生了问题。可以确定一个源码层诊断缺口：所读 `preserve_launch_outcome` 将无效 ACK 和所有错误统一保存为 `Remote launch outcome unavailable`，未在该结果保留上游具体错误或原 ACK。

## 已观察事实

旧 job `1a2b66a4196-d253-3b4ec` 有本地 durable 身份；首次结果为 `launch_unknown`。同 key 的后续调用 reused=true、retried_launch=false；当次 status/read 报它的远端 job 目录缺失。与此同时 host_health 的固定 SSH 测量成功。这些事实只说明那些观察的结果，不能证明历史未执行。

正式 retire-unobserved 返回 future_original_launch_fenced=true，并明确 historical_execution_outcome=unknown、current_process_quiescence_verified=false、business_effects_reverted=false。随后唯一显式恢复将 key 加 `-launch-recovery-1`；全部其余请求字段逐字相同，完整请求 digest 也相同。新 job `1a2b66db5fe-d253-3b5a2` 获 systemd 正 ACK，终态 succeeded/exit0，完整且 durable 的 stdout/stderr 为 170/0 B。这里没有为诊断新增 START 或读取任何目标。

## 源码说明与适用范围

已逐字读取 pinned `jobs.rs`、`ssh.rs`、`launch_retirement.py` 及 retirement 兼容说明。三份实现的 Git blob 在 read commit `22478bbaadce72f3bcc2335bd575e14779ab392c` 与本次观察到的 main `ba4ff924efcf02d166394bf6da010631de2f4eac` 相同；这只核了这些源文件，不是全仓 CI，也不是线上部署证明。

正常路径先保存本地身份，再进行远端 launch。operator helper 有独立 20 秒 deadline，覆盖编码、排队和 SSH；它独立于这次正常进程请求的 300 秒上限；T 科学工作边界为 180 秒，子进程上限为 240 秒。远端固定 helper 在 request/runner/backend 之前严格验证 state/jobs/job 私有目录并取得 launch lock。单独文件 API 或 host_health 成功不能证明这整个路径成功。缺目录与 helper 在创建目录前失败相容，但也不能排除证据未覆盖的其他历史情形。

另有明确版本边界：实际收到的是 fresh v1 retirement ACK，而所读源码只接受 reused v1、对 fresh 发布使用 v2。兼容文档也明确旧 helper hash 标的是被资格覆盖的消费者，而不是不确定历史 job 的创建 helper。因此不把当前 Git 源直接等同于实际服务，也不据此把已收到的旧版管理回执改判失败。文档提到的旧 fixture 本次 API 返回 404，原错误保留，没有从猜测路径替代。

## 最小后续诊断合同

无需为已完成的 T 再跑启动探测。若以后修正常启动可观测性，先取得实际部署身份；在现有一次调用中保存原 transport result/error 或 ACK 的受界完整原件及具体阶段，再继续给出保守的 unknown。保持原 request/job、严格私有目录和 ACK 准入，不自动换 key，不修改凭据/SSH 设置，不把目录缺失转成“从未执行”。`DIAGNOSTIC_CONTRACT.json` 只是建议，未应用任何生产改动。

所有具体代码范围、完整源身份和实际控制原件见 `SOURCE_BINDINGS.json`、`LAUNCH_CHAIN_MAP.json`、`actual_originals/` 与 `SAVED_EVIDENCE_CHECKS.json`。本审阅不阻塞已成功恢复的 T 或其独立只读验收。

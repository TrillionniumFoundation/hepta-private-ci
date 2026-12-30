# 私有云第一次实际提交：远端效果尚未确认

## 已确认的进展

原始恢复提交 deb42739 的 28 项输入身份全部通过。完整科学入口与执行包在 1cc334c71f2557b39644bdf414c53b14d0921904 冻结，26 个发布文件已从 GitHub 逐一回读内容及 blob 一致。实际本地 18 项完整执行器控制和 2 项归档控制通过，两个真实归档展开后再获原始 input_gate 的 28/28。它们均没有执行编码器或拟合自然文本二次读出。

随后确实通过已安装 HeptaRuntime 的既有 private CPU600 合同提交唯一请求 b949-quadratic-frozen-four-seed-20261230-v1。新的只读 readiness 为 3/3 ready、authenticated、profile-bound，均无 active runtime；显式选择其中首个就绪配置，不轮换账号。正常 plan 得到 PLANNED。计划绑定入口 SHA256 9249d347012d2a13a6cea0a94344ed1ecdc1836331ef8c11da87d27ca63cf88a 和私有 manifest SHA256 0c4e65e00e4734c4613e86b219259599d9481b988891bbb19998d34606319887。

## 实际失败与不确定性

唯一 execute 调用返回 CLI exit0、ok=true，但 owner 状态是 RECONCILIATION_REQUIRED，这不是训练成功。owner 已确认一次 runtime 分配、一次 kernel 绑定、一次本地 queued 记录；run.submit_attempts=1。run 与正常 inspect 的 observation 都是 state=unknown、ConnectionError、cloud_execution_stopped=false，artifact_manifest 为空。

正常 diagnose-inputs 对同一 request 返回 INPUT_DIAGNOSTIC_ORIGINAL_ROW_SCOPE_INVALID（exit2）。没有修改其范围检查、调用旧模块绕过拒绝，或冒用原始记录。正常 collect 同 request 返回 REMOTE_COMPLETION_UNCONFIRMED（exit2），没有取回科学产物。

因此云端有限控制、四种子预检、隐藏调用数、二次拟合数和科学耗时目前均为 unknown/null，不能写成 0，也不能把缺失产物当作模型质量失败。原始四种子的输入恢复阻塞已关闭，实际诊断完成仍被远端通信与效果核对阻塞。没有重新 execute、重建权重、换账号、改变候选、分拆种子或补写成功回执。

## 成本与证据边界

已测控制调用：readiness 16.942250967 秒、plan 14.644731025 秒、execute 72.678818159 秒、inspect 20.033774214 秒、diagnose-inputs 0.099986620 秒、collect 6.251135793 秒。这些是控制/观测往返时间，不是科学执行时间。provider 分配存在也不证明任何模型调用发生。

本目录保存实际调用控制器、不含账号值的派生回执、私有输入声明和原始完整 stdout/stderr 的 SHA256。完整 owner 回执仅保存在已授权 ROG 项目下本请求目录；没有读取无关系统任务或修改运行时策略。

当前继续沿同一不可变请求做正常 owner 观察。本记录是中途持久检查点，不声称远端已经停止，也不声称二次读出实验完成。

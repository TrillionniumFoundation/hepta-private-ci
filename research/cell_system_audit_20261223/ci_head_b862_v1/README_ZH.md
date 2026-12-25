# b862 当前 CI 原始快照

本目录保存产品提交 b86253c338c667d1af2eb07abaa58a70be4b9da7 的原始 CI 读取结果。快照时间为 2026-12-23 22:53:04 UTC；这不是最终 CI 结论。

## 覆盖范围

直接以 per_page=100 读取完整 check-runs 页：total_count=62，实际返回62。其状态为24 success、4 skipped、8 failure、9 cancelled、1 neutral、16 in_progress。blocking-ci run51451863731 同样完整返回39/39 jobs，其中16 success、15 in_progress、5 cancelled、3 skipped。两者有重叠，不能相加。

## 八个 V8 失败

八份原始 job 日志逐一读取并原样保存，身份列于 MANIFEST.json。每一份都在外部仓库获取阶段出现 BuildBuddy RemoteExecutionCapabilitiesException / UNAVAILABLE，然后退出37；尚未编译目标代码。不能把这个日志证据扩展为所有取消或未完成作业的原因。日志里的 shell 脚本 echo 文本也不等于该条件分支真的执行失败。

V8 的四个 macOS 作业是 cancelled。产品架构收敛 workflow 已 success。Windows Native Hepta paths 与 WAL lane 已 success，但四个 Windows Bazel test shards、Windows release build 与 clippy 仍在运行；前两项成功不等于原47个 OS33 失败用例已经在 Windows 验收。

## 关联的已完成修复

b862 的10个测试文件改为通过原持锁 writer 的 handle 读取快照，保留并恢复位置。Linux 原 targeted47全部通过、完整相关库792通过3skip；原 targeted 外层错误来自 JUnit 路径观察，不改变原子命令成功记录。完整原始证据保存在 ../windows_writer_handle_v7。最终 fix/fmt 后没有再跑测试，格式差异已独立审阅。

本目录只读取并保存 CI 证据，没有重跑任何 job、改动服务配置或凭据、放宽测试或把外部基础设施失败改成 PASS。当前 Windows 目标测试结果仍需后续原始 CI 证据。

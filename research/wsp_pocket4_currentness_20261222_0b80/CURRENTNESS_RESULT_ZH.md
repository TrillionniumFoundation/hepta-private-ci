# Pocket4 真实候选与训练记录：当前性复核

## 结论

工具记录观测时间为 **2026-12-22 04:20:31.819614 America/New_York**（09:20:31 UTC）。固定候选目录的 `candidate.json`、9,988 B adapter 和 base manifest 均与此前19:52观测保持完整 SHA 相同；controller 当前登记的最新候选仍指向同一 `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`。本轮没有加载模型或重新测量质量。

现存 controller 文件记录 ADMITTED=0、RUNNING=0、COMPLETED=114、FAILED=2，状态为 `HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE`，原因包含 `HOST_AVAILABLE_MEMORY_BELOW_8GIB`。这只是读回控制器已有字段，不是新的内存探针，也不证明机器上全部可能程序的运行状态。COMPLETED=114 仍不能解释成114次连续累积参数更新：现存 lineage 明示每job重置optimizer，completed_jobs_are_cumulative_updates=false。

原 input controller 当前段记录 `CAPTURE_UNAVAILABLE`、QUOTE=0、FAILURE=16、连续失败16、quote_fresh_now=false。该段与先前42失败段不同，不能用两次段计数相减判断修复或恶化；本次没有读取具体错误正文，不能把新16条都归因于旧SOCKET_CONNECT_FAILED。

## 权重身份

| 对象 | 本次读取 | 完整 SHA256／边界 |
|---|---:|---|
| candidate.json |219,353 B|4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9|
| adapter.safetensors |9,988 B|94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0|
| base-manifest.json |1,416 B|3e5ec6c86be1cfa0bad3835467a7dd4b06f59f76dc956e920a3fcd2de6428701|
| base model.safetensors |0 内容字节|只 O_PATH/fstat；大小643,835,514 B。没有重算基座全文SHA或宣称本次逐字核基座。|

父ID仍为 `76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6`。保存候选的 max_rows=32、max_steps=64、训练截止与验证窗口均未变。固定已知目录与controller最新ID相等，没有追踪任何新路径。

controller 中旧 registration 字段仍为 NO_FORWARD_TRIAL、future_observations=0；其 checked_at_ms 本身是旧登记时间。**它不覆盖另一已封存 WATCH226 evaluation-only cohort，不能据此把整个项目的未来样本数写成0。** 本次也没有把该226行用于训练或选择参数。

## 一次执行与完整证据

唯一 H job：`1a29d0d52b6-d253-927c`；事件key：`wsp0b80-pocket4-currentness-metadata-v1`。原终态 succeeded/exit0，非超时、非取消，output durable/complete、terminal publication均true。完整stdout6,661 B、stderr0 B，原hex与UTF8原字及stored/seen/synced/EOF全部一致。没有重启检查或换key。

源 SHA `89434b5734038455d0c048fcf56d7bab24a71b78266b898d589b98cb71d423c8`；冻结协议 SHA `bbea4f4ae6344865e9ed1b48abe09ce96a7d90d6e6fc9e226f68a17942efb29e`；原请求 SHA `c0ec4606d9605746437d6934a67bbdc9ff289ecb73f5a29edfab7d6aeee70442`。完整源、原请求、H启动/状态/日志、stdout原字、RESULT和独立保存字核验收据同目录保存。

总正文读取258,537 B，五文件fd前后身份均稳定。计时点为写RESULT前：CPU0.003608567秒、wall0.004339735954999924秒；不是完整Agent/SSH时间。源码在最终stdout flush后另核CPU≤3秒、wall<5秒，真实exit0证明该门通过。CPU软3/硬4、AS128MiB、32fd、5秒alarm由进程设定；H1CPU/128MiB/8秒/nice15为原请求属性，不额外宣称已独立读取父cgroup。H资源合同和内部时钟范围分别记录。

只读固定5小文件和1个基座stat，fd-relative路径拒绝symlink；正文NOATIME失败不降级。没有/proc、systemctl、Torch、GPU、lease、模型调用、训练启动、服务/生产配置或权重写入、broker/网络动作。逐文件稳定不等于跨文件原子快照。

Library配额仍阻塞，本交付不重复上传或删除用户文件；完整小证据使用私有Git新增路径，最终commit与全字读回状态由独立交付收据记录。这里确认的是工件未变与已有控制状态，既不是模型质量进步，也没有关闭资源/数据来源或Colab认证阻塞。

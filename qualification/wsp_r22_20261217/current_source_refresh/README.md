# 当前训练候选与实际服务：2026-12-17再核验

09:08:42–09:10:54 UTC 的只读快照显示：四个相关 user service 均 active/running；trainer/evaluator 的进程入口是 resource guard。控制器处于 `HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE`，其当前资源阻塞是 `HOST_FULL_MEMORY_PSI_PRESSURE`，RUNNING训练job为0，COMPLETED114、FAILED2，worker lease=false。服务存活不等于优化器正在训练。

已知候选树内114个adapter完整SHA全部不同、文件读取稳定；按mtime最新仍为9988B的 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`，不是捕获了更新checkpoint却继续沿用旧身份。父artifact仍是 `52adec4b...`。该结论只限这个既有候选树；latest trained candidate不能称为已切换生产推理权重。控制器automatic_trading=false且canonical owner未连接。

四个epoch在同一episode内连续保持optimizer；不同jobs从configured parent起步并重置optimizer。114不是114次连续累计模型更新。不同checkpoint SHA也不能单独证明所有输入不同、或不存在重复训练；本次没有用数量武断下算力浪费结论。

## 源码与服务角色

| 角色 | 实际入口/版本 |
|---|---|
| trainer、evaluator | historical_training.resident_resource_guard，release08082d837b9c… |
| source health | laya_cell.source_readiness，releaseb6d69fd56b20… |
| feed | laya_cell.resident_feed及shadow_source，releasecfd9bff500ea… |
| 最新训练candidate的冻结job | runtime08082…、base revisione4e9dd…、原dataset3d433188…、原32条训练顺序SHA1d42ea52… |

第一次查询误用system manager显示inactive；这条观察被明确保留但不适用于user服务。第二个正式只读作业使用 `systemctl --user`，成功得到上述状态，不是通过启停服务纠正的。

## 六factor与父模型差异

FACTOR_AUDIT.json比较source94a实际6个张量，与新真实父捕获保存的完整6张量。原parent artifact本身只含4个scorer张量；其4份字节与捕获的父scorer一致。父ACT A由原构造器确定，B=0。

| 张量 | source相对完整parent改变的F32字 |
|---|---:|
| scorer.1.A | 1536 |
| scorer.1.B | 8 |
| scorer.3.A | 669 |
| scorer.3.B | 1 |
| act_head.2.A | 35 |
| act_head.2.B | 2 |

source ACT两项B均非零，其A/B并非parent字节。因此parent ACT margin/尺度不能冒充source94a全图观测；新的source四态捕获须独立绑定这6份原字节，原行/原数字模式及旧source hidden/probability门，并再次验证pooled及固定ACT第一层。

当前所有数值证明仍明确以parent52adec为基准。这里没有新增训练、模型运行、candidate写入、服务变更或交易调用。完整原请求、原stdout及元数据保存在私有证据中；公共JSON只保留任务相关摘要与全哈希。

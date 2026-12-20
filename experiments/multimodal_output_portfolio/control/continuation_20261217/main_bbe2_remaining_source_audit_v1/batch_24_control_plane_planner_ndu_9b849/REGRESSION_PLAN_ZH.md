# Batch24：窄验证计划与证据等级

本文件仅列未来验证需求，未运行任何 Rust 测试或模型。本批事实仅为完整源码阅读与标准库元数据验收。ROOT 是唯一项目/native/H 执行者。

## 功能修复的必要验证

| 对象 | 具体正常行为要求 | 必须保留的边界 |
|---|---|---|
| F24-01 两旧文件后端 | 同锁路径同时只有一个 writer；正常句柄关闭后新 owner 能读取原完整历史；OS 锁释放后已有 lock 文件不表示 Busy；失败 CAS 不重写历史 | 不移除活锁 inode，不猜测旧进程状态，不用时间阈值删标记，不跳过 anchor/publication 对账 |
| F24-02 独立 attempt | 每个拒绝的时钟回退调用保持全部前态 bytes/digest/phase/sequence；之后 verify 和合法转换仍正常 | 原 phase、deadline、UNKNOWN/late/revoke 约束保持，owner clone 包装不弱化 |
| 跨日志 owner 冷恢复 | 先冻结完整 journal 与原 publication 意图身份，再验证 exact-once 对账的未来合同 | 未发布尾部保持不可用；不得删尾部或生成新 attempt 来制造正常状态 |

执行 gate 遵循仓库 AGENTS：just fmt、just test，而非把直接 cargo test 输出当作规定 gate。若需要改依赖，先正常 just bazel-lock-update 并保留 MODULE.bazel.lock 变化。不要因缺少本地 Rust 回执把静态提案写成已修复或已部署。

## NDU 适配的功能闭环

复用现有 planner_ndu/planner_weight 的真实调用，固定原有非负质量、单位、metric/law、cost placement、required owner、baseline/candidate 与 scope。新增集成先选一个真正已加载的数值模型，记录实际 encoder/head 输出；不得沿用 wsp_test_support 的默认 qualified=true、+0.25、固定价格作为生产证据。

最低需要的区分是：无绝对质量或成本返回 Unpriced；declared scenario 保持条件性；完整注册/calibrated observations 才允许 profile-bound advisory；跨 owner Sum 之外的规则继续拒绝，不能默认线性近似。即使有限候选被选中，all-state net noninferiority/global optimum 的两个否定标记也不得未经新证明删除。

## 检查点与执行观察

保持模型 numerical payload、planner 日志 checkpoint、runtime dispatch snapshot 三种对象分开。对真实模型的 cold loader 检查应在新进程确认同输入预测、完整权重身份和零再训练；planner/organ 事件恢复只验证其各自协议，不能替代这一结果。

源码中 present 的测试只算“有回归定义”。实际成功必须另有完整 native receipt；未开始、失败、部分输出与 UNKNOWN 都保留原状态，不由 hash、目录存在或额外诊断自动改写。

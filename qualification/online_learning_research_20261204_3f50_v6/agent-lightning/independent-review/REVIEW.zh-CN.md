# Agent Lightning 独立源码复核

核心结论成立；需两处小文案精度修正。本次没有运行第三方代码、模型、训练、原测试或 root 的精确检查脚本。

复核对象为固定 `microsoft/agent-lightning@6d7f272806d0f210f6c98b32081adeccdeb343f7`。20 个源实体、248,730 字节的 SHA/Git blob 全部相符。除大型 adapter 测试文件只读明确函数块与名称索引外，其余 19 个选定文件全文读过；这不等于全仓、verl 依赖或论文实验审计。root 报告原 SHA `ebaa56150f46e5aee2d8ff4bc45a0399a524085e395fbd57f0f6cd9b994f06e6` 未修改。

## 已核清的实际调用

- `Model.version=0` 与 event helper 的 `model_version=None` 是不同默认值。实际 manager 注册只传 model/endpoint，route 原样保存，捕获从 server.version 取值。报告对这条默认路径的结论正确。
- 配置共享 key 后相关路由确实验证 Bearer 或 x-api-key；health 例外，空 key 关闭认证。认证不能推出用途/权重身份授权。
- 实际 proxy 先重写 model、temperature 等，再将 prepared body 交 forward/capture。最多六次上游尝试，且最后传输失败或取消可能在事件记录前结束。
- 轨迹合并严格比较实际 token ID 前缀，观察 token 只作条件。响应截断后 reward 保留到最后一个生成 token，过长初始 prompt 在 actor update 前真实丢行。
- `trainer._train_step` 先执行丢行和 mini-batch 对齐，随后按 `len(batch)` 归一化 rollout token mass。示例中两 rollout 各为 1/3；不能删去与理想各 1/2 的整体比例差。未读外部 optimizer 不作更强保证。
- SFT 不需要教师 log probability；这不意味着任意 PPO/off-policy 比率可以从闭源文本重造。所审 pipeline 的实际 actor update 仍交给 verl。

## 两处建议修正

1. §7 的“固定历史模式仍生成新学生响应”明确为 **fixed-history OPD**。同一论文的 SFT 分支使用教师响应；6400 次学生响应的说法不可跨分支。原文位置为 2611.28618v1 §3.4、附录 H 的 S11 表及算法 S1。
2. §4 的“拒绝不同标量奖励”明确为“不满足原 `torch.allclose` 容差时拒绝”。真实 helper 不是逐 bit 相等判据。

## 额外材料边界

原 raw view 不能当作完整不可变审计日志：旧 route 张量会被移除；公开查询选择当前 last_attempt；manager 读后清理完成 rollout。通用事件路由也只是共享服务信任域内的写入。报告原先已经区分 in-memory 框架与 Hepta durable owner，所以这不是对原文主论点的推翻。

原 20 步构造、token 解码反例与相同日志的未观察动作反例均在其明示条件下成立。只复核推导，不把原计算结果当新运行，更不把 20 步写成时长实验。论文只读相关方法/成本段；不重复作者实验、不把四条历史当四次总训练成本。

逐项 source 路径、hash、阅读范围、函数与论文定位在 `REVIEW.json`。本次不接替 A 最终 254-member 归档资格读回。

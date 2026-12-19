# 主分支增量复核：c88fb902（2026-12-14）

本记录把上一份[主分支增量审查](MAIN_DELTA.md)的快照03ee8cbc推进到c88fb902634ee664a1598649d815648bb00eccfe。研究分支的冻结实验、模型、数据和阈值没有随main变化。

GitHub compare核对：从7c2c37af到c88共84个提交、44个变更文件、7,753行增删；其中03ee之后9个提交仅修改engram.rs和engram_tests.rs，共1,728行增删。完整目录见[清单](main_delta_c88_inventory.json)。提交数或源码行数不是模型能力完成率。

## 1. 这9个提交的实际职责

直接审读engram生产源码前后差异，并检查新增测试的覆盖结构：

- 将每次settling调用使用的节点/边解析为借用期内的有序索引、u16端点和邻接offset；每次调用仍重新验证可变公开snapshot，没有以地址或调用者digest免检复用。
- 用连续数组及按source的边散射替代部分BTreeMap中间对象；代码保留每个target的Q32累加顺序，在整步完成后更新activation。
- 路径排序与population截断使用已验证节点序号作为稳定tie-breaker；资源收据仍计入声明的全部eligible edges，而非把跳过的inactive work改写为旧收据含义。
- snapshot和recall digest改为分块输入Digest32Builder，保持原先字段编码顺序，减少整块中间bytes复制。
- 新测试包括索引版与独立旧参考的比较、错误优先级、流式与完整编码digest比较，以及目标主机延迟benchmark入口。

本轮没有执行这些Rust测试，也未读取相应benchmark实测产物，因此只确认源码和测试入口存在，不报告延迟改善倍数或全仓CI通过。生产源码仍明示纯确定性核心：不拥有store、encoder、clock、model invocation或外部effect authority。

与本研究的联系是未来NDU控制状态可接收有界、版本绑定的记忆结果；这9个提交没有增加全模态生成器、条件概率校准或递归NDU求解器。

## 2. NDU接口可达性再次核对

当前lib.rs公开generation_rollout的完成轨迹评价接口，但没有把modality_portfolio.rs放入production library。后者确实有可达消费者：src/bin/ndu-modality-portfolio.rs以path模块包含它与protocol，提供独立MP1研究stdin/stdout可执行入口。不能将其误判成完全孤立源码，也不能把独立研究可执行入口描述成production dispatcher。

MP1仍使用固定profile，接收外部continuation值，计费并等待refinement/最终输出确认；它没有自己运行神经网络或求解Bellman。generation_rollout评价已完成轨迹，也不自动成为在线递归控制器。

docs/learning/NDU_FBSDE_SPEC.md当前仍明确：P是主体偏好，X是任务状态，目标J不可变，终值依赖独立观察的Y；文档closed状态只指列举的规格，不意味着stochastic solver实现或效果已闭合。本研究的entropic条件树是有明确假设的一个profile，不能覆盖全部NDU定义。

## 3. 对本轮结论的影响

上一份03ee审查中确认的Q24完整投影桥、学习迭代/下一次真实使用收据、完成轨迹适配等结论继续适用于本次快照。新增engram优化不改变当前实验的数学目标、冻结权重或输出质量证据。

仍须分别验证：学习得到的条件分布与critic、真实多模态共同效用、包含规划/解码/通信的费用、端到端递归训练、全规模性能，以及HIA原生张量和特殊函数执行。不能用main持续出现的新提交数量替代这些验收。

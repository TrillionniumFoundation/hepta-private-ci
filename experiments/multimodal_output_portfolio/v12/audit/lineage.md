# 分支端点的生成代码对照

**有一条容易遗漏的四路执行链。** [独立研究分支 1b589b66](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1b589b66b4e342200ef595b4c49cd1fad2de4e63/research/ndu-portfolio-control/20261209) 位于通常的输出组合实验目录之外。[执行代码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1b589b66b4e342200ef595b4c49cd1fad2de4e63/research/ndu-portfolio-control/20261209/joint-generator-common-primal-f5db/generator_owner.py) 把冻结的 SampledJointGeneratorV3 接入编码、共享更新、停止和带种子的采样。[记录器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1b589b66b4e342200ef595b4c49cd1fad2de4e63/research/ndu-portfolio-control/20261209/joint-generator-common-primal-f5db/evidence.py) 先保存并读回实际前向结果，另行核对可求导表示的状态或输出与随机数终态。

[历史 Kaggle 运行说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1b589b66b4e342200ef595b4c49cd1fad2de4e63/research/ndu-portfolio-control/20261209/observable-control-f5db/compute/joint-generator-v1/README.zh-CN.md)、[原始结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1b589b66b4e342200ef595b4c49cd1fad2de4e63/research/ndu-portfolio-control/20261209/observable-control-f5db/compute/joint-generator-v1/original-output/RESULT.json) 与[独立读回记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1b589b66b4e342200ef595b4c49cd1fad2de4e63/research/ndu-portfolio-control/20261209/observable-control-f5db/compute/joint-generator-v1/INDEPENDENT_READBACK.json) 显示 15 个检查完成。固定动作是两次共享更新后停止、交付。四种梯度模式下文字、声音、图片和动画文件一致。67 个参数块中的 55 个、589,968 个标量接上了平滑探针梯度。另 12 块均来自 actor、critic 和 delivery_critic。优化器更新为零。本次对照源码与结果对象，未重新运行历史模型。接下来可复用这条交付链，替换固定动作并对接联合风险训练，同时检查上述 12 块及实际语义收益。

## 同路径版本

[机器记录](lineage.json) 给出每个变体的完整 Git 对象号、代表分支与提交。分支数按端点计数。与主线相同要求同一路径、同一对象。不同对象可能是旧版，无从仅凭计数推断未合并的新贡献。

| Rust 文件 | 有此路径的端点 | 不同内容 | 同主线 |
|---|---:|---:|---:|
| multimodal_stem.rs | 1,112 | 1 | 1,112 |
| shared_encoder.rs | 1,112 | 15 | 50 |
| continuous_time.rs | 953 | 3 | 707 |
| hcsn_qvi.rs | 204 | 1 | 204 |
| recursive.rs、conditional_moments.rs、covariance.rs，各自 | 5,793 | 1 | 5,793 |
| generation_rollout.rs | 853 | 2 | 53 |
| MP1 入口、状态机、协议，各自 | 462 | 1 | 462 |
| output_portfolio.rs | 539 | 43 | 0 |
| output_portfolio_types.rs | 539 | 12 | 0 |
| cell_generation_control.rs | 2,018 | 8 | 0 |
| bin/ndu-generation-rollout.rs | 804 | 1 | 0 |

三个已取回的研究快照共用 shared_encoder.rs 的 29d81885 版本。与主线 de693d7e 的 38 行差异集中在索引排序、二分查询和重复 Cell 检测，保留了驱动调用与输入次序。其余 13 个同名变体没有逐份内容审读。末四项路径均未进入该主线快照。其中 [5c4834fb](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5c4834fb92b10d0baa9f8ab05c43b9b11136ee0a/codex-rs/hepta-ndu/src) 另有唯一的 output_portfolio_digest.rs。此组只确认了对象分布。合并前应先核对动作、扣费和交付次序，不能将它们直接计作 MP1 兼容实现。

## 覆盖与复算

[脚本](lineage.py) 在 5,796 个端点按目录树、前缀与分支位集联合遍历，复核 73,679 个目录对象，82,858,361 个路径实例对应 199,981 个不同路径。筛选 rs、py、hepta、hia、hiaasm 后共 47,914 个路径、76,252 种内容，其中 68,889 种在主线任何路径都没有同一对象。四个本地快照的 7,976 个源码对象全部进行精确字符串检索，含测试、注释和副本。上文单独查阅的 1b589b66 不计入四快照检索。表中路径覆盖与内容覆盖分开计。历史提交、宏展开和真实调用频次不能由此推断。

在有对应端点清单的裸仓库与含四个快照源码对象的本地仓库上执行，脚本禁用自动取回。分支清单 SHA-256 与 [全树清点](../branches.json) 一致。

~~~sh
python3 -B lineage.py "$BARE_INVENTORY" "$LOCAL_OBJECTS"
~~~

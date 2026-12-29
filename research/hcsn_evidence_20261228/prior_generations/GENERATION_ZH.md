# 历史代际切换能证明什么

**旧代码的代数计数可以无限增加，但它只允许两套既定权重交替。** [468e5eb9 的事件代际实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/468e5eb9ac82521611fde5d312419cb793c3f1f3/research/hcsn_foundation_20261227/stream_readback/event_generations.py)只接受原版和一个 ACT 编辑版，两套模型共享不可变输入投影和主干，头使用不同存储。当前代号 n 的读出必须等于给定二元组的第 n mod 2 项，写入目标必须等于第 (n+1) mod 2 项。因此，若调用方遵守固定版本合同，第 0、2、4 代均使用原版，第 1、3、5 代均使用同一个编辑版。

这能支持同一请求保留旧状态、跨请求切换与回退。上游还包含八个写入尝试竞争同一代、只期待一个成功的测试。此次按 Git 对象和内容摘要检查源码，并静态核对初始化、读取及提交条件，没有复跑上游 PyTorch 或 SQLite 测试。不能由这条证据推出第三套权重已产生、后代收益改善或生产用户采用。

[3c08dbbe 的历史架构说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3c08dbbe4931ba4e61e5f2e6bc6a02e533453ffb/research/hcsn_foundation_20261227/ARCHITECTURE.md)也将输入条件化双状态 renewal 作为事件主干。三状态 MovingImplicit 数值研究另列。[需求分解](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3c08dbbe4931ba4e61e5f2e6bc6a02e533453ffb/research/hcsn_foundation_20261227/CELL_REQUIREMENTS.md)中，CTRL 对应 Value、Decision、Planner、Router，另六个头各对应一项，Communication 为横跨各头的第十一项。与冻结主线 [CellRoleV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/codex-rs/hepta-types/src/cell_role.rs) 逐项核对，11 个角色名一一对应。该对应关系说明要验证哪些接口，尚未证明各项能力。

## 实际权重的分片下界

依据主线 [PFT 分片](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs)与[候选绑定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs)的源码，使用每份有效载荷 64 MiB、最多 16 份这一数值约束。V1 校验的是已绑定的可训练参数计数。下述测算假设要发布整个稠密模型，若只发布局部编辑，必须另有与之相符的参数布局和明确的基座绑定。原说明按近似档位列出 6、30、60 个 F32 块的粗下界。按当前实物重新计算，前两档分别还差 643,184 和 1,482,864 字节，不能装进 6 和 30 个块。这里不把文件头、签发材料和所有权转换计入有效载荷。

| 规模 | 实际 F32 标量 | 实际 NPY 文件数 | 任意切分至少 | 整张量至少 | 沿用逻辑组且整组不拆至少 |
|---|---:|---:|---:|---:|---:|
| 0.1B | 100,824,092 | 208 | 7 | 7 | 8 |
| 0.5B | 503,687,196 | 496 | 31 | 31 | 单组即超限 |
| 1B | 996,692,508 | 776 | 60 | 76 | 单组即超限 |

数值下界来自有效载荷总量除以容量后向上取整。若张量不可拆，再对 j 从 1 到 64，计数大于容量除以 (j+1) 的张量，每个块最多容纳 j 个这类张量。所有下界取最大。按体积从大到小依次放入当前能容纳的首个块，三个实际实例都达到了相应下界。1B 有 152 张各 25 MiB 的方阵，64 MiB 不能放三张，故至少 76 个整张量块。[排列记录](placement.json)按原清单顺序给出假想块编号，可逐项核对。只计算数字容量，不分配所有者或更改任何主干。

当前清单的逻辑组标签分别有 24、30、38 个。表中“整组”仍允许多组共享一个假想块。如果每个逻辑组都要求一个不同的 V1 归属方，三档都超出 16 个的数量限制。0.1B 的字节容量可行性仍需要另行解决身份、张量归属、格式和接收条件。F64 仅列出假设成本，未生成 F64 模型。

## 复核

- 运行 `python -B placement.py models` 核对三份父清单、1,480 个 NPY 文件的格式、长度、摘要和 784 个张量的有效载荷，再重算数值打包。该清点不重算已发布的每个增量，保持形状的局部编辑不改变这些容量。
- 根据[固定源码清单](sources.tsv)从对应提交与路径取文件，用完整 Git blob 号作文件名。运行 `python -B verify_generation.py 目录` 核对 13 件研究资料和 3 件主线源码，并静态解析旧代际条件、角色名与分片约束。脚本不导入或执行所读取的程序。

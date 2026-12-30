# Rust 能否直接接手本轮 PERC 感知头

**可复用主线 PFT 分片校验与存储。现有证据只到文件内容匹配。** 仍缺直接赋权候选的正式发布规则、独立采纳决定，以及能在 Hepta Cell 内按正确数值语义消费该候选的宿主。三者须分别验收。

在固定主线 b5b4cf1 下，选读三包的 26 个 Rust 文件，含全部路径带 HCSN 的 Rust 文件、三份 lib.rs、PFT 及宿主相关实现。对 695 个非主线系统对象中这三包的全部 97 个 Rust 对象逐一核对 Git 身份并索引源码，其中 hepta-neuron 49、hepta-agentd 29、hepta-learning-artifacts 19。它们对应 71 个路径，65 个路径在主线缺席，6 个在主线内容不同。20 个代表提交不构成同一构建。未编译或运行仓库代码，测试名称与断言仅作设计证据。未覆盖的主线通用实现保留未知。

## 现有权重能交到哪一步

依照[主线分片格式](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs#L115-L191)与[读取检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs#L222-L336)，离线重算三档父模型、六份图源码、布局和六个真实 F32LE 分片的 SHA-256。三份 342 字节清单均匹配第 1 代、逻辑 owner 0 和 1、字节数与编码。三档共用同一份空间场内容。

| 档位 | 解码器字节 | 空间场字节 | 两分片标量合计 |
|---|---:|---:|---:|
| 0.1B | 131,072 | 11,059,200 | 2,797,568 |
| 0.5B | 262,144 | 11,059,200 | 2,830,336 |
| 1B | 327,680 | 11,059,200 | 2,846,720 |

- [落盘和重载](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-learning-artifacts/src/pft_parameter_shard_storage.rs#L297-L375)已有保留收据、布局、容量与字节复验。[owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-learning-artifacts/src/owner_pft_sidecars.rs#L170-L235)还检查当前写租约、持久事务、撤回范围与磁盘内容，普通发布入口[拒收分片清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-learning-artifacts/src/owner_pft_sidecars.rs#L37-L67)。两个逻辑分片都由同一 artifact owner 保存，无法据此推出独立评审。
- [专用发布](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs#L338-L359)要求各分片内容与布局摘要进入谱系，还须通过[边界求解交接](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs#L127-L218)。包括承诺的度量、批次和边界、Converged、参与方与参数覆盖、求解记录、线性检查、前向检查、worker 收据与 DatasetDerived 来源。[宿主须独立核验数学检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs#L1-L7)。主线另有 [HCSN V1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs#L95-L170)，要求任务损失反传。不能给手写权重补造这些历史。
- [主线已导出选择和读取入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-learning-artifacts/src/lib.rs#L202-L223)，静态核验未提供本轮签名发布收据、选中代次、CURRENT、源使用许可或冷启动后的任务结果。分片一致性不能证明这些步骤已完成。

## 历史接线的复用边界

| 实现 | 能复用的部分 | 与本轮的差距 |
|---|---|---|
| 010069 [ProgrammaticWeightEdit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/010069a9574a328c8358e9f1c72dca55289f9641/codex-rs/hepta-learning-artifacts/src/hcsn_research.rs#L224-L338) | 校验变更掩码、同名同角色等长字节、发现与应用和评估成本。要求程序及发现收据摘要，应用阶段零反传和优化步 | 只返回 Candidate 或 NoUpdate。[单组最多 1024 个命名项、总计 64 MiB](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/010069a9574a328c8358e9f1c72dca55289f9641/codex-rs/hepta-learning-artifacts/src/hcsn_research.rs#L168-L201)，须先定义固定形状的头部版本，新增字段不能伪装成等长修改 |
| a35a68 [参数块](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a35a68359871462c6526982ac76f621de8af5f38/codex-rs/hepta-learning-artifacts/src/hcsn_parameters_v2.rs#L57-L111)与[只读消费者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a35a68359871462c6526982ac76f621de8af5f38/codex-rs/hepta-learning-artifacts/src/hcsn_parameter_consumer_v2.rs#L172-L216) | 每次复验 owner、当前注册表、时钟与输入契约，失败丢弃缓存，返回 DENY_ALL | 同名 HcsnLearningRuleV2 在[这一版](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a35a68359871462c6526982ac76f621de8af5f38/codex-rs/hepta-learning-artifacts/src/hcsn_learning_v2.rs#L26-L47)只有停止路径 EM 和保护式极小极大编辑。后者须有[求解轨迹、评估和成本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a35a68359871462c6526982ac76f621de8af5f38/codex-rs/hepta-learning-artifacts/src/hcsn_learning_v2.rs#L193-L257)。输入优先大端 f64，逐项 FMA，宽度 1–4096，输出 2–256。四行旧头可转置加常数特征表示，数值仍需复核 |
| 010069 [Cell 更新端口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/010069a9574a328c8358e9f1c72dca55289f9641/codex-rs/hepta-neuron/src/hcsn_streaming_update.rs#L63-L185) | 一次性提案，检查代次、代价和参数白名单 | 接受至多 1 MiB 的 weight 和 bias 读出，检查岭回归正规方程。空间场本身已超限。0640b7 的[混合验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0640b7a9b7aa07a98cb56abc32f734222229cc51/codex-rs/hepta-learning-artifacts/src/hcsn_hybrid.rs#L1-L23)另要求梯度和全头正则，a35a68 的 [V3](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a35a68359871462c6526982ac76f621de8af5f38/codex-rs/hepta-learning-artifacts/src/hcsn_coupled_parameters_v3.rs#L141-L166)固定五输入一漂移 |
| 4f815f [续发内核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/codex-rs/hepta-neuron/src/hcsn_renewal.rs#L128-L155) | [74 槽输入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/codex-rs/hepta-neuron/src/hcsn_renewal_tick.rs#L15-L55)、20 状态、检查点和[冷重放测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/codex-rs/hepta-neuron/src/cell_hcsn_journal_tests.rs#L299-L364) | 强制弃权，[Q24 截断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/codex-rs/hepta-neuron/src/hcsn_renewal.rs#L285-L299)不保存 Q38 余数。[18 个历史原生向量](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/codex-rs/hepta-neuron/src/hcsn_renewal_native_tests.rs#L1-L14)来自另一 ELF |
| 主线 [Agentd](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-agentd/src/shared_terminal_pen_runtime.rs#L59-L102) 和 55cbc6 [Cell 恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/55cbc64fe18be113759c03a875c8c4f9d48c2348/codex-rs/hepta-agentd/src/hcsn_cell_input.rs#L90-L131) | 恢复后仍需重新装载验证。主线[每次预测复验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-agentd/src/hcsn_pen_model.rs#L241-L268) | 专用 Pen 模型 10,664 字节，输入 16 字节。[两项原生恢复测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/55cbc64fe18be113759c03a875c8c4f9d48c2348/codex-rs/hepta-agentd/src/hcsn_cell_input_tests.rs#L347-L425)显式忽略，需另备特定样例。c3a090 的 [QVI 宿主](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/codex-rs/hepta-agentd/src/hcsn_qvi_model.rs#L247-L274)也只接受五特征序列 |
| 010069 [自动化宿主](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/010069a9574a328c8358e9f1c72dca55289f9641/codex-rs/hepta-agentd/src/automation_hcsn_host.rs#L303-L311) | 已定义受控训练命令 | 索引中的三个版本仅映射训练 start 和 cancel，不处理视觉标签、桌面或手机动作 |

**两个数值反例决定接口边界。** 空间场每次对 320 维向量算 8,640 个点积，再按 10 类、8 路、108 变体取最大和前两路加权。若用上表线性块保留全部原始分数，至少要 34 块，仍需池化与整组一致性。主线[影子读出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs#L334-L370)固定七入一出。时间侧，设一个 Q24 整数状态初值为 1，后续每步实数计算为 x/2 + 1，初始余数零。逐步向下取整得到 1、1，保留余数得到 1、2。即使这些系数能精确表示，两者也不能共享恢复格式。

**优先补齐的链条**是独立承诺父检查点、候选程序、掩码、来源和成本，给直接编辑新增诚实的发布规则，复用 PFT 存储与 owner 验证。随后在 Agentd 加专用只读加载与预测，对齐 32×W 解码器、双事件、256 维边缘旁路、定点池化和真实输出协议。用撤回、过期、换代、重启与错误分片验证失败后拒绝使用。最后单独检验未来窗口、独立选择与回滚。分类结果不发放动作权限。

## 复核

在本目录运行下列只读检查。缓存按 40 位 Git 对象号命名。没有原始分片时省略 --shards，仅能核验清单与源码身份。legacy_ports.json 的 historical 每行依次为路径、对象号、代表提交、输入索引计数、同路径主线对象号。词项行号包括注释和测试，仅用于定位。

```sh
python -B legacy_ports.py --from-report legacy_ports.json --cache /tmp/hcsn_scan --shards /tmp/pftgen
```

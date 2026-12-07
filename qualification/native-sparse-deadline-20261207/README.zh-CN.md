# 原生稀疏 Circuit 的显式接收期限资格实验

## 已完成的结论

在原有 6 个 native CellHead 模型、原 sender、原 HNM1 消息与原 Q24 推理都不改变的条件下，
增加一个单独选择的接收期限合同，可以闭合已知的有界延迟与首事件丢包问题：
当单次有效事件最晚发生在 tick 36、固定传输延迟为 3 tick、每个来源的首事件消息丢失，
接收期限 41 可保留两份有效输入。3,072 个新鲜 episode 的实际 Rust 运行确认了该结论。

这改变了任务允许的接收时间。原 deadline 39 的 SLA 没有被改善或证明可达。
结果也不代表训练加速、真实 WAN、通用多事件流或 foundation model。
本实验没有模型拟合、BP、权重编辑或 teacher 调用；6 个完整模型的字节均未改变。

## 源码与前序证据的身份

- 执行 worktree 的 base：`a711531c6e21b4cd26a236daed011b9db1dd206f`。
- 对应 GitHub 源码审阅 base：PR #8093，`d15fcc8df8e74ce363ef34378a3eef0b84d0b3c5`。
- 二者完整 `codex-rs` 子树均为 `adefc1f9d82b446e4b77fa27bfa2916069b471d6`；
  `hepta-neuron` 子树均为 `6b43f3d06a79e60189fcc7a292158eba54a21289`。
  全仓树和 qualification 树不同，因此这里没有把两个 commit 宣称为同一 commit。
- 原采样器 `original_policy.py` SHA256：
  `bd9fe3668265f785c41d73bf9196511b669415e619e599f5479c655a500ae78e`。
- 实际运行 release binary SHA256：
  `88dfa903a01ec167545c8b4acee9a293781dabcd4e3104371a45681d6026a23e`。
- 原 native sparse 证据包 SHA256：
  `b7c11f162350297ca9b0a27d5e46463a9bbb8fc43037fddb9ce125dc72a1778a`。

之前的 native sparse 实验已报告：延迟 3 tick 时，仅 6/12 分组达标，
晚事件分组在 deadline 39 之前收不到所需信息。本次沿用那些已训练模型，
使用新的 episode seeds 和域标识，专门考察接收期限与丢包的交互，没有重新挑选模型。

## 精确因果边界与推导

原 source 先发出已有状态，再读取当前 tick 的输入。事件发生于 s 时，首份反映该事件
的消息最早在 s+1 发出。FirstEventRetry 对首事件在 s+2 再发送一次。
因此，对本实验明确覆盖的单事件范围：

- 无丢包且传输延迟最大 D，最坏情况需要接收期限至少 s+1+D。
- 首事件消息丢失、下一次重试成功且传输延迟最大 D，需要至少 s+2+D。
- s=36、D=3 时，两个界分别为 40 与 41。

tick 36 的事件此前尚未发生，tick 32 的 heartbeat 不包含它；tick 40 又超出了原
40 tick sender 的发送范围。因而 deadline 39 不能接收到该事件；丢首包时 deadline 40
仍不能接收到它。实际统计中的失败位置与这两个界一致。

更一般地，取接收历史完全相同、目标分别为 +a 和 -a 的两个等概率环境。
任何只依赖该历史的预测 f 都满足：

```text
[(f-a)^2 + (f+a)^2] / 2 = f^2 + a^2 >= a^2.
```

随机预测也在对内部随机性取期望后保留该下界。BP、权重编辑、HIA 或更大的模型
无法从同一份历史中可靠恢复一个独立且尚未到达的值。这个论证是可辨识性的必要条件，
不是从固定实验 seeds 推断独立性，更不是给当前采样分布计算了完整 Bayes risk。

这也说明为什么不能把延长期限写成“保持原 SLA 的优化”。若要保持 deadline 39，
必须改变另外的约束，例如更早可见的输入、提前冗余传输、较小延迟或允许拒答。
单纯更换训练算法不能消除因果信息缺口。

## 实现内容

`SparseMemoryReceiverV1::accept` 保持原 tick 39 的接收上界。
内部共享解析器新增显式 receive deadline，并继续拒绝超出原 sender 范围的 tick。
新类型 `SparseMemoryDeadlineReceiverV1` 只允许显式选择 39..43 的有界合同，
保留真实 arrival tick，不修改发送时间、包序号、消息字节或已有 API 的时钟语义。

接收合同摘要绑定 scope、原 sender profile、选定 source pair 与 receive deadline。
成功接收时间必须不回退；认证、域、序号、值和时间检查全部在状态变更之前完成。
新 observation 保留实际 last arrival、合同摘要与原 DENY_ALL authority。
`both_sources_observed` 只表示本单值任务的两份 marker 均已观察到，
没有宣称一般流中的“最新值”、新鲜度或者自动可执行权限。

原示例增加显式 `deadline` 模式，直接调用原生 sender、编码/认证、
接收器、已冻结 CellHead 的实际 decode/predict 路径。
新模式同时保留缺值预测与 availability flag，MSE 不丢弃失败样本。
所有发送包都计入字节，包括丢失与晚到的包。

## 实验协议与原始结果

协议在生成新数据之前固定。6 个 template 为 66231、66239、66247、66311、66319、66323，
各覆盖 wide 与 late 两个 law，每组 256 个 episode，总计 3,072 个独立新 episode。
new seeds 为 5,000,000+suffix 与 5,100,000+suffix，episode scope 使用新的固定命名空间。
实际 Python 3.9.6、NumPy 2.0.2；完整 source/model/protocol/binary 哈希见 PRE_FRESH_FREEZE.json。

每组在独立原生进程中预测。macOS sandbox 明确拒绝 private 目录的数据读取并拒绝网络，
12 次 probe 分别验证 model/source 可读而 label/owner 不可读，累计 24 次实际读取拒绝。
这验证本机进程的既定文件边界，不能推导恶意宿主无法取得数据。

首先封存所有预测字节，再在不读标签的独立 Python 路径上重算 receiver 每一维、
Q24 head 的整数乘加与向零截断、availability、实际 arrival 和各类消息计数；
73,728 条视图行逐项完全相同。它们是同一批 3,072 个 episode 的复用视图，
并不是 73,728 个独立样本。随后才打开私有标签计算全部行的误差。

以下是 frozen sparse-selected head 的 delay 3 结果。
每项的 12 个分组均由 6 template × 2 law 构成；分组通过阈值为 MSE <= 0.05。

| 接收期限 | 丢首事件包 | 达标分组 | 最大分组 MSE | 全分组平均 MSE | 两来源均观察到 |
|---:|:---:|---:|---:|---:|---:|
| 39 | 否 | 6/12 | 0.1985927605 | 0.0828113827 | 75.0000% |
| 39 | 是 | 6/12 | 0.4292788680 | 0.1892298400 | 46.9076% |
| 40 | 否 | 12/12 | 4.258128212e-9 | 2.684378022e-9 | 100% |
| 40 | 是 | 6/12 | 0.1985927605 | 0.0828113827 | 75.0000% |
| 41 | 否 | 12/12 | 4.258128212e-9 | 2.684378022e-9 | 100% |
| 41 | 是 | 12/12 | 4.258128212e-9 | 2.684378022e-9 | 100% |

delay 0 的全部 6 种 deadline/drop 组合各通过 12/12 分组。
冻结 dense-selected head 的所有对应 MSE 与通过分组结果相同。
稀疏发送平均 1598.4361979167 字节/episode，dense 为 9280 字节，
减少约 82.7755%。这是 116 字节 HNM1 消息的应用层统计；
没有 TCP/TLS、物理 NIC、跨机调度或重传栈开销，不能写成 WAN 带宽测量。

12 个 native 进程与 12 个 sandbox probe 顺序运行，合计 wall 5.636359079 秒、
child CPU 4.743076 秒。这只是此次正确性运行的成本记录，
不是 BP 对照、吞吐上限或模型训练速度结果。

## 验证记录与版本边界

- `just test --locked --offline -p codex-hepta-neuron`：446/446 通过，0 skipped。
- `just test --locked --offline -p codex-hepta-neuron --example native_sparse_memory`：
  4/4 通过，0 skipped。
- release example 构建成功；binary 身份已在 fresh generation 前固定。
- 4 个新增库测试覆盖：原 receiver 时间边界保持、真实 late arrival 保留；
  onset 0..36 的首事件丢失与三 tick 延迟以及 deadline 40 反例；
  认证/重放/时钟回退/期限过期时原子不变；重新认证的 sender tick 40 仍被拒绝。
- `just fix --locked --offline -p codex-hepta-neuron` 与 `just fmt` 均退出 0。
  按 AGENTS.md，fix/fmt 之后没有再次运行测试。完整 style diff 已逐项审阅，
  只包含 import/module 排序与 rustfmt 展开；没有语义改变。
- evidence 同时保留 tested-source 与最终格式化 source、二者差异和全部日志。
  实际运行的二进制由 tested-source 构建；不会把格式化后文件哈希冒充为实验时哈希。

运行身份：
library tests `1a24f955218-e37d-16d0b`；
example tests/build `1a24f97f26e-e37d-16d10`；
fresh study `1a24f998acf-e37d-16d18`；
style `1a24f9b8534-e37d-16d1b`。

## 保持开放的 blocker

该资格范围可以记为“固定 sender、onset <=36、D<=3、仅首事件丢失时，
deadline 41 的信息交付与冻结 head 推理已验证”。不能把它扩大成以下结论：

1. 原 deadline 39 可达，或不改变任务合同就能消除其信息缺口。
2. 任意 onset、多次值更新、任意抖动/乱序/多次丢包均可恢复最新状态。
   例如 onset 38 的重试 tick 40 已不在原 sender 发送范围；新 receiver 不会创造未发送消息。
3. 真实跨机通信、恶意宿主、隐私保护、去中心化共识或 useful-work 的独立结算。
4. 在线真实 agent 轨迹学习、跨任务 composition、自发形成组织、全局表征对齐、
   用户数量增加时质量必然增长，或者权重编辑普遍取代 BP。

下一步通用多事件协议应把 event version、状态年龄、确认/重传、
epoch 边界和 deadline 合同一起定义，再用真实多主机网络验证。
这属于新的实现与资格范围，不能复用本次单值实验的通过标志。

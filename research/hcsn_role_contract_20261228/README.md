# 从七个物理头到十一项离线角色定义

实际重跑[三档共享编码器](../hcsn_rust_consume_20261228/README.md)。用第一条公开 16 步序列的 Q24 输入逐步计算，每档 448 个头分数，保存[七头输出](logits.jsonl)和含隐藏向量的整段输出摘要。重跑的权重、输入和整段输出摘要必须等于第一次独立运行结果。三个模型各自的主干与输出摘要不同。

[HIA v9 的 Q24 判据](../hcsn_device_readout_20261228/STRESS_ZH.md)读取 ACT、VERIFY 和许可，给出保持、暂缓或动作编号。Python 封装[只读输入](inputs.jsonl)，绑定主干字节、原始前向结果、事件、HIA 源和中间程序、Rust 适配器。Rust 1.95.0 离线构建未改动的 hepta-types。适配器创建原始 CellCapabilityProfileV1 和 CellDefinitionV2，并逐个检查内容和能力摘要。所有角色推理期只读，使用 DENY_ALL。旧端点、身份头或生产凭据均未使用。

| 原始角色 | 当前可运行输出 | 语义限制 |
|---|---|---|
| Representation | PERC 四路观测 | 只读事件，无开放模态 |
| MemoryRead | MEM 慢迹 | 不能恢复全部历史 |
| Predictor | PRED 分数 | 不保证跨域校准 |
| Value | CTRL 即时值 | 未拟合长期回报 |
| Decision | HIA 区间裁决，Rust 独立复算 | 输出仅作候选 |
| Evaluator | VERIFY 四路分数 | 不能代替独立裁判 |
| Planner | 从 CTRL 再扣一次 min(费用, 1−费用)，使假设费用为 min(2 倍费用, 1) | 固定预测下的单步压力测试，未重算加价对主干的影响 |
| Router | 许可且 VERIFY 上界大于零的候选掩码 | 不作实际调度 |
| ActionProposal | ACT 分数向量 | 独立于最终执行 |
| Plasticity | LEARN 快慢差 | 不自动写回 |
| Communication | 按固定次序合并事件、角色定义、输出和前序摘要 | 本地摘要链，没有对端确认或发信 |

[实测 Rust 输出](rust.jsonl)各 16 个事件、176 个角色结果。三档共 528 个结果，包括 48 个通信摘要。全程仅 48 次输入，不能视作 528 个独立场景。三档决定与原有序列相同。每项定义改动角色、目标、状态模式、版本、参数包、谱系和回退中的一项后重新验收。每档 77 个变更都被拒绝，再拒绝一次非零权限请求。部分拒绝来自适配器与固定摘要的比较，不能归因于上游定义自身。未生成 CellStepReceiptV1 或任何生产成功凭证。

[独立回放](results.json)重新执行整数判据、重算各角色的四项输出和跨事件摘要，核对 Rust 给出的全部定义标识与末端链值。定义标识的语义由上游 Rust 代码验证。Python 端把它们作为固定输入。三档封装输入再次构建均逐字节一致。

## 复算入口

在仓库根目录运行。前两项仅读取已发布分数和封装输入，只需要 NumPy。后三项分别需要原始编译器和 Cargo 离线依赖、三份权重的父清单和编辑因子、HIA Python 包。构建日志可能包含 pinned 行，保留 JSON 行即可。提取实物步骤会使用完整主干并在临时目录写权重。

```bash
P=tools.hcsn.role_contract_20261228
R=research/hcsn_role_contract_20261228
python -B -m "$P.verify" research | cmp - "$R/results.json"
python -B -m unittest "$P.test_roles"
python -B -m "$P.extract" codex-rs models edits/drive research | grep '^{' | cmp - "$R/logits.jsonl"
python -B -m "$P.prepare" research | cmp - "$R/inputs.jsonl"
python -B -m "$P.consume" codex-rs research | grep '^{' | cmp - "$R/rust.jsonl"
```

压缩流的字节依赖 zlib 版本。若压缩编码不同，应比对解码后的完整字节和绑定摘要。此处证明原始类型、输入和输出可以在受控环境中连接，没有验证十一项能力均成熟或可线上发布。

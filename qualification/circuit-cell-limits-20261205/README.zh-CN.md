# Circuit retained prediction 的逐 Cell token cap 修复

## 本轮实际结果

在 `integrate/native-circuit-candidate-20261130-f84b` 的确切提交
`48ad021075fbd44663a8166468a151fc28359ed3` 上重现并修复一个契约缺口：
`check_prediction` 原先只用 Circuit 的较宽预算限制 retained node 输出，
没有把每个 node 的实际输入、输出数量限制在该 Cell 冻结的 runtime maxima 内。
此外，输出中声明的 `max_new_tokens` 只做 Python 数值相等比较，
因此 Cell 配置为整数 `1` 时，布尔值 `True` 和浮点值 `1.0` 也能通过。

本补丁在现有校验入口增加逐 Cell 输入、输出上限，并要求输出声明的生成上限
为确切的 `int`。模型配置本身已有的 native chat、确切整数、正数和不超过
Circuit 预算检查继续由 `_registry` 负责。EOS 规则保持原契约。

修复前，新回归的 8 个负例全部被错误接受。修复后，新回归和已有 online /
runtime binding 回归共 **20 tests 通过，0 skipped，1.868 秒**。
这关闭的是保留预测记录的逐 Cell 资源契约缺口；它不能作为新增学习收益、
真实用户训练入口、候选自动采用或生产 Neural Circuit 集成的证明。

## 修改点与实测

| 项目 | 旧代码结果 | 修复后结果 |
| --- | --- | --- |
| 第一个 Cell 实际输入超过其 cap，但未超过 Circuit cap | 接受 | 拒绝 |
| 第二个 Cell 连同 answer relay 的实际输入超过其 cap，但未超过 Circuit cap | 接受 | 拒绝 |
| 任意 Cell 的输出 token 数超过其 cap，但未超过 Circuit cap；同步更新答案和总计费摘要 | 接受，共 2 例 | 拒绝 |
| 任意 Cell 的输出声明 `max_new_tokens=True` 或 `1.0`，冻结值为整数 `1` | 接受，共 4 例 | 拒绝 |
| 第二个 Cell 输入恰好达到 cap 5，第一 Cell 输入为 1 | 接受 | 接受 |
| 原有空输出、EOS 结束、提前 EOS、长度达到上限等终止规则 | 接受 | 接受 |

所有负例均走实际的 `fit_bundle`、bundle/router 绑定和 `check_prediction`
入口，并使用原归档的冻结模型文件及 tokenizer 材料。输出变异后重新计算
aggregate prediction，避免通过无关 hash 或总成本不一致制造假阳性。
provider 使用已有的脚本 fixture，不执行神经网络 forward，也没有长时间训练。
正向回读验证同时确认 `check_prediction` 不新增 provider 调用。

受影响的真实回读调用点是
`scripts/cell_experiments/paired_cold.py` 的 retained prediction 校验。
实际 `coding_sft.Predictor.predict` 在输入超过模型 `max_input_tokens` 时本来就会
抛错；因此补丁让 retained record 的验收条件与该 producer 的限制一致。
普通 provider 的正常生成路径未新增推理调用。

`execution_binding()` 包含 `circuit_bundle.py` 的源码摘要，因此本修复会改变
新 runtime 的冻结执行身份。已有 bundle 继续保留其历史身份；采用修复代码时，
须重建或重新冻结新 bundle 并通过原有准入，不应原地改写旧 manifest 冒充
同一份已冻结执行。独立审查已确认新增计数比较发生在既有严格类型、配置上限
检查之后，并与 Chain counterpart 的逐 Cell 合同一致。

## 来源和复现

- 仓库：`TrillionniumFoundation/hepta-private-ci`。
- 基线：[48ad021075fbd44663a8166468a151fc28359ed3](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/48ad021075fbd44663a8166468a151fc28359ed3)。
- 修改生产文件：`scripts/cell_experiments/online_v4/circuit_bundle.py`。
- 新增回归：`scripts/cell_experiments/online_v4/test_circuit_cell_limits.py`。
- 本地最小 source closure 的 32 个原始 Python 文件逐一通过 Git blob SHA 校验。
  `SOURCE.json` 列明各文件原始 SHA、SHA-256 和字节数。
- 既有 fixture：`qualification/paired-consumer-circuit-20261123/CONSUMER_CIRCUIT_ORIGINALS.zip`，
  76,934 字节，SHA-256
  `08640f268030dbb74b97cc63f1631e510848c99b8522231314b1f2a9b5c83099`。
- Python 3.12.16；无需 torch、transformers 或 peft。

在基线工作树应用 `SOURCE_DIFF.patch` 后，运行：

```sh
PYTHONPATH=scripts python -m unittest \
  cell_experiments.online_v4.test_circuit_cell_limits \
  cell_experiments.online_v4.test_circuit_bundle_online \
  cell_experiments.online_v4.test_circuit_runtime_binding -v
```

`before.log` 为基线代码加新回归的真实失败记录，5 tests 中 8 个 subcase
失败，耗时 0.117 秒。`after.log` 为修复后的 20 tests 完整记录。
按仓库 `AGENTS.md` 执行 `just fmt` 成功，使用仓库锁定的 Ruff 0.15.13
和本地安装的 Just 1.59.0。格式化只处理这次更改的 Python 文件；根据该文件
要求，格式化后没有重复跑测试。`fmt.log` 为空是该成功命令的正常输出。
`SOURCE.json` 保存实际命令、退出结果及日志/补丁摘要。

## 仍未闭合的 production caller

此 Python Circuit 子系统在独立集成分支上，不能把本补丁说成已进入 main 的
常驻 Cell 训练系统。它也没有把外部 agent 捕获、Memory 行编码、worker fit、
保留用户隔离评估、Ledger 结算和 candidate adoption 自动串起来。

最新 Rust Memory source-fit 分支已经补上 Memory 原始 typed source 到现有
ModelUpdate 消费器的边界，但 native turn capture 仍是显式调用路径；
最新 Reserved V3 writer 仍接收 caller 提交的输出承诺，且现有
`shared_terminal_source_binding` 不接受 V3。不得通过降级成 V2 丢失 reservation
祖先关系来冒充闭环。生产端仍需保留原始身份及祖先关系的明确跨组件接入，
并通过真实 A 用户训练、冻结 B 用户测试和学习 Circuit 对等预算因果消融验收。

本补丁对这些剩余问题不作通过声明。

# 七类 HIA 计算经 Agentd 确认的购买

[协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c387c21870a7eb9fb3d8982134c907f4fd0b2760/research/seven_cell_robust_credit/SEVEN_LIVE_PLAN.md) · [选择](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/87ad6739a4034b5198386081dd41fdbed2c802a8/research/seven_cell_robust_credit/seven_live_lock.json) · [预测摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da54e0170b917e22cf2517d31e45cb28fd2ab9f6/research/seven_cell_robust_credit/seven_live_predictions.json) · [计分](seven_live_score.json) · [Agentd 实测](seven_live_agentd.json)

**84 个决策全部得到任务确认，交付 36 份付费输入。净分与父策略持平，低于全不读 4 分。** 这是已研究过的两个公开数据来源上的集成验收。沿用每条正确 16 分、每次购买 1 分。评分不含拟合、执行、签名、启动及宿主的时间费用。

| 来源 | 选择 | 答对 / 42 | 购买 | 付费特征字节 | 净分 |
|---|---|---:|---:|---:|---:|
| 小麦 | 不读 | 40 | 0 | 0 | 640 |
| 小麦 | 全读 | 41 | 42 | 168 | 614 |
| 小麦 | 父代，也是本次选择 | 41 | 20 | 80 | 636 |
| 声呐 | 不读，也是父代 | 30 | 0 | 0 | 480 |
| 声呐 | 全读 | 30 | 42 | 1,260 | 438 |
| 声呐 | 本次选择 | 31 | 16 | 480 | 480 |

小麦在 B 拒绝新提案，保留 6 票阈值。声呐在 B 净增 5 分，通过一次验证。到 C，多答对一条恰好抵消 16 次购买。两源合计比全读多答对一条，少买 48 次，多 64 分。比全不读多答对两条，多买 36 次。若只更改结算价 p 且固定行动，后一差额为 32−36p。价格低于 8/9 才严格胜出。重新定价通常还会改变训练和选择。

## 数据从哪里经过

1. [分段工具](seven_inputs.py)固定公开数据和输入顺序，数值进程只接收例库、A、B 和 C 免费列。A 与 B 使用配对读数训练和复核，C 标签与额外列均不在该输入文件中。分段方可以访问整个原始 CSV。
2. [十六模块](JOINT.md)映射后，[数值程序](seven_roles.py)重做训练和选择，并比对已提交的整份锁。对这两项任务，PERC 调用 251 次、MEM 167 次、PRED 640 次、CTRL 14 次、LEARN 64 次、VERIFY 2 次、ACT 84 次。只有 PERC 和 ACT 每个 C 请求都需再调用。其余负责前序阶段。另有[五个训练情境](SUCCESSIONS.md)独立使用预测和评价通道。它们没有用本页数据重训表格头。
3. [订单入口](../../codex-rs/hepta-agentd/tests/support/learning_orders.rs)从[监督程序](seven_live.py)取本次决定，经过真实驱动和本地固定回应服务，逐次检查签名捕获、动作、连续账本序号与记录数。正确回显只说明动作完成，不能作为分类标签。数值进程收到按顺序的确认帧，宿主无须交出凭据或原始回执。只有整套执行成功才写出订单。同一研究者持有这些程序，确认帧不是独立签发的生产证据。
4. [交付与计分](seven_delivery.py)读取已核对摘要的订单，独立导出请求的行。预测步骤只接收免费输入和交付文件。先提交预测摘要，再作全量反事实计价。评分时另行用整数函数重算 A、B 选择、C 组号和所有行动。560 字节为交给预测端的数值特征，不含 JSON 封装、提供端全表读取或通信费用。

## 失败和修正

第一次 334 项通过、1 项失败、6 项跳过。测试账本固定 64 条。每任务两条，另有一个预先登记的启动任务，故在 31 条确认后到达容量。框架自动重试未取得新的订单，未发布任何部分结果。保留原上限，改为每表两个新进程，每进程 21 个真实订单和一个启动任务，分别使用 44 条账本记录。数值端在四个进程之间持续运行，保持同一套 A、B 参数、查询顺序与读取预算。这里没有验证单一账本扩容或滚动持久化。

[联测版本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/492551b206b1f20f4773c6ac447239be6a4c6988)在 ROG 上执行 Agentd 包，335 项通过、6 项跳过，测试 24.124 秒，含构建与监督 33.787 秒。`just fix -p codex-hepta-agentd` 与 `just fmt` 成功，前者没有改动两个源文件，后者只排版新增的订单文件。仍有警告，按仓库约定未在排版后再次运行 Rust 测试。其他已经通过的 Agentd 测试数字与本轮重叠。未指定数字端时只测试两次本地回显，不代表 84 项验收。

## 重现

在上述版本按[十六模块](JOINT.md)准备环境和[公开表](REPRODUCE.md)，工作目录仅在本地持有。指定的目录须能供同一可信测试环境读取。以下是一机重现命令。本次实际将免费输入送至 ROG，按摘要取回确认清单，其余数据处理在另一工作区执行。

```sh
set -eu
dir="$work/live"
mkdir -m 700 "$dir"
python3 -B "$lab/seven_inputs.py" "$work/Datasets" visible "$dir/visible.json"
python3 -B "$lab/seven_roles.py" "$work/joint/package" "$dir/visible.json" "$dir/seven_live_lock.json"
cmp "$lab/seven_live_lock.json" "$dir/seven_live_lock.json"
(cd "$repo/codex-rs" && cargo build --locked -p codex-cli --bin codex)
python3 -B "$lab/seven_live.py" "$repo/codex-rs" "$work/joint/package" "$dir" "$dir/orders.json"
python3 -B "$lab/seven_inputs.py" "$work/Datasets" store "$dir/store.json"
set -- "$dir/visible.json" "$dir/orders.json" b52a60b24705b94fc7b921dfa570d03e5b04d3faacfd4d32f031ce964e8a2978
python3 -B "$lab/seven_delivery.py" deliver "$@" "$dir/store.json" "$dir/provided.json"
python3 -B "$lab/seven_delivery.py" predict "$@" "$dir/provided.json" "$dir/predictions.json"
python3 -B "$lab/seven_inputs.py" "$work/Datasets" labels "$dir/labels.json"
python3 -B "$lab/seven_delivery.py" score "$@" "$dir/store.json" "$dir/labels.json" "$dir/predictions.json" 88fd13be5051539c2ab782e16d61bdd434a26effad1f4e686a2e674d929a5a8b > "$dir/score.json"
cmp "$dir/score.json" "$lab/seven_live_score.json"
(cd "$lab" && python3 -B -m unittest test_seven_live test_veto test_mix test_coupled)
```

最后一组运行 26 项通过，含 [7 项数值和订单测试](test_seven_live.py)。

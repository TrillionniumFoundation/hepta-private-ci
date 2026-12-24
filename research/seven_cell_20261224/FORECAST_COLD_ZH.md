# 一笔预测在进程退出后还能否收到原来的反馈

[前一版](FORECAST_ZH.md)把实际读集、预测、选择后评估和反馈连起来，内存中的待定项随进程退出而消失。本次新增可选择的[持久所有者](../../codex-rs/hepta-agentd/src/intelligence_forecast_owner.rs)，在同一研究夹具中用它完成登记和两次结算。普通 daemon 没有启用它。输入仍为受控数值，两个反馈位由测试给定。这个试验检查信用的身份、恢复和重复行为，不能据此判断行动的效用。

## 为什么损失的摘要不够

登记问题时损失不变。若只保存上一轮反馈的摘要，登记前、登记后两个状态都与它相容。前者能再次发问，后者必须等待。检查点因此绑定整份状态，待定项还保留实际 Ready 的评估回执。两个候选按方向有序，宿主传入其稳定标识。解码时核对标识对、版本、数据长度、数值范围、最近反馈的摘要、谱系、时序和尾部。宿主从独立见证取得预期摘要。单独对手里的一份旧文件重新求摘要不能证明它是最新版。

[编码](../../codex-rs/hepta-agentd/src/intelligence_forecast_checkpoint.rs)采用大端整数。固定部分 146 字节，最近结算增加 105 字节，待定问题增加 272 字节，最大 523 字节。九个损失以 Q44 保存，若 $0\le L\le 16\cdot 2^{44}$，则最近舍入的 $15L/16$ 不超过 $15\cdot 2^{44}$，再加一个 Q22 误差的平方不会越界。恢复时可依靠相同整数算法重算置信度。

| 已确认的次序 | 状态 | 有效载荷字节 | 槽位 |
|---:|---|---:|---:|
| 1 | 初始 | 146 | 0 |
| 2 | 首次预测等待结果 | 418 | 1 |
| 3 | 首次反馈已结算 | 251 | 0 |
| 4 | 新预测等待结果 | 523 | 1 |
| 5 | 第二次反馈已结算 | 251 | 0 |

## 一次提交的边界

宿主提供两个已授权、独占、可读写、可定位且非追加打开的普通文件，文件名的持久化由宿主完成。不得和源 Sparse/MEM 日志共用。每次先在内存副本中校验并计算，向非当前槽写入带序号、长度和零填充的 544 字节，执行同步和原位读回。然后用仓内 [FileAnchorWitnessStore](../../codex-rs/hepta-neuron/src/witness.rs) 将旧锚点比较并置换成新锚点。成功才切换内存。两槽至多 1,088 字节。独立见证包含一个头和每次确认的 112 字节，本例共 672 字节。每代最多 4,096 条，初始占一条，每个完整问题再用两条。因此一代最多完整结算 2,047 个问题。发问时必须剩下两条空间。

设上次确认的槽为 $i$。写入另一个槽不会触及 $i$。只要见证仍可读且保留上次确认，写入中断就只能读回 $i$。若新确认已持久化，其槽在先前步骤已同步并核对，重开只接受与该确认匹配的字节。此论证假定写入不破坏另一槽、文件系统履行同步约定、一个写者持有两个句柄、见证独立保留。见证本身断写、当前槽损坏、初次开通未完成时拒绝恢复，不回退猜测。两个文件一起被换回旧版本、主机目录不持久、错误的业务证据和跨多个所有者的原子提交均不在保证内。

同一条最近反馈重送不写、不调数值端口。上一条反馈在新问题未决时重送也不会覆盖新问题。写入或发布结果不确定时，旧句柄不再可读写，重开后由见证决定继续点。若在数值计算后、提交前中断，算术可能重做。没有在这里承诺外部动作只发生一次。当前只允许一个未决问题和最近一个完全重复的结果。

## 执行与独立复核

[生产步骤](../../codex-rs/hepta-agentd/src/intelligence_forecast_tests.rs)使用实际 Agentd 选择器和测试授权。真实 HIA 调用为七笔 MEM、三个预测和两个更新。两次准备后均落盘并重新打开。另一个[测试进程](../../codex-rs/hepta-agentd/src/intelligence_forecast_cold_tests.rs)从保留的两个待定检查点分别计算反馈，共 18 次标量调用，并重开最终的双槽与见证，检查重复反馈不再调用算术。两个历史重算使用各自单独保留的快照，最终双槽不会保留全部历史。

[存储测试](../../codex-rs/hepta-agentd/src/intelligence_forecast_owner_tests.rs)检查锁冲突、重复初始化、代次、目标、候选错配、余量不足、只读写入失败，以及五种未确认写入长度、旧载荷、当前槽损坏、截尾与断写见证。故障在独立副本上模拟，未做实际断电试验。[Python 复核](forecast_cold.py)重算每笔分数、原生输入输出、完整反馈、槽位及所有见证记录。原件前后共核对 39 个文件、217,058 字节。[摘要及载荷](forecast_cold.json)和[复核结果](forecast_cold_check.json)可离线复算。

在[原准备步骤](FORECAST_ZH.md)建立全新目录并复制依赖后，先执行一次生产资格，再运行第二进程。两个资格都应使用同一批次的原件。以下命令从 `codex-rs` 目录运行。

```sh
mkdir "$HEPTA_FORECAST_LAB/cold"
cp "$HEPTA_FORECAST_LAB/"decay*.so "$HEPTA_FORECAST_LAB/forecast_native.py" "$HEPTA_FORECAST_LAB/cold/"
just test --locked -p codex-hepta-agentd --retries 0 --test-threads 2 forecast
just test --locked -p codex-hepta-agentd --retries 0 --test-threads 2 --run-ignored ignored-only forecast_canonical_native_qualification
just test --locked -p codex-hepta-agentd --retries 0 --test-threads 2 --run-ignored ignored-only forecast_cold_qualification
just test --locked -p codex-hepta-agentd --retries 0 --test-threads 2
python3 -B "$R/forecast_cold.py" "$HEPTA_FORECAST_LAB"
python3 -B "$R/forecast_cold.py" | cmp - "$R/forecast_cold_check.json"
```

三个限定测试包含在普通包的 384 通过中。默认跳过 10 项，其中上述两个原生资格各另行通过一次。测试后按仓库顺序执行 `just fix -p codex-hepta-agentd` 和 `just fmt`，不在格式化后重跑。所列测试对应[测试时源码](checkpoint_source.json)。

限定的七份文件在 fix 前后完全相同。fmt 调整六份实现和测试的排版与尾逗号，另将 lib.rs 的重新导出按名称排序。复核阶段保留原警告。

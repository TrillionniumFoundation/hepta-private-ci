# 持久记忆的 HIA 改写在两台机器上通过预设门槛

[预案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0f40c2f9325ac87bb1ad8bd08e5585bba8611297/research/seven_cell_robust_credit/REGISTER_PLAN.md) · [源码](register_live.hepta) · [可重做的改写](register_edit.py) · [库清单](register_variants.json) · [首次结果](register_result.json) · [第二台复测](register_recheck.json) · [共享日志复测](register_restart.json)

**建议把改写后的寄存器作为新建 CJ06 的候选。** 在同一调用器及完整寄存器核验下，原版用时除以候选用时的配对中位数分别为 **2.41 和 2.37**。每台机器的 24 轮中，候选都在 24 轮更快。预设条件为至少 20 轮且比值至少 1.10。这里的完整路径只包含一批数值状态更新和返回核验，不覆盖大模型推理或整次 Agent 服务。

## 为什么能改写

读取位于[原程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/research/cell_biomimetic_20261221/continuation_v2/persistent_memory/cell_persistent_register_q24.hepta) f0 中。f1 与 f2 对固定索引 i 先算 8i，再作小端字读取。f5 对 j 使用同样的地址规则写入，返回输入字。直接版把三处辅助函数的调用按每个调用点已知的索引展开。仅改动固定索引访问，所有判断、四字节有符号值的转换、写操作顺序和返回路径保持。每个存储调用的返回值都没有其他引用。生成器首先限定完整原程序摘要，然后逐条检查操作和引用次数。任何源程序变化都需要重新分析。

在这次受支持的 68、88、68 字节 ABI 上，读索引为 0 至 7，访问的最后一个字节最多为 63。输出索引为 0 至 9，最多访问字节 79。8 倍索引都不可能整数溢出。调用方按约定提供独立、完整且在调用期间稳定的缓冲区。未使用的 41 个头字段读取不能改变状态，也不会在上述输入域触发越界。删除它们不改变其余计算的输入。这是固定程序与此输入域上的局部论证，依赖编译器忠实执行，不能当作一般机器码正确性证明。

原程序有 87 次这类读取和 10 次这类存储。直接版的实际代码从 23,484 增到 24,411 字节，保留 46 次有用读取和全部 10 次存储的版本降到 20,885 字节。时间变化主要出现在从原版展开访问这一步。两版分别经过汇编、独立 Core 核验及直接机器码发射，两次从头构建的结果完全相同。给这两个变体单独的库身份，不改原标识。

## 数值与时间

三个版本都完成原先 36 路的 13,509 个时点，逐次验证了 43,184 条寄存器命令及输出，每条路径的收发摘要与原试验一致。另用零、±1 个最小刻度、±8 边界、保持、双读和重置做独立微操作检查。原生计时循环每次都检查实际 88 字节输出、边界和两个输入，并核对全部状态。初测重放原始 CSV。第二台用独立程序从预先编码的同一输入与 B 选择重建，六份库映射均校验，另行编译 C 宿主。两台机器的完整状态摘要相同。没有把相同数据的再次运行当作独立任务。

| 机器和路径 | 原版毫秒 | 直接版毫秒 | 删去无用读取毫秒 | 原版／最终版配对中位 | 严格改善 |
|---|---:|---:|---:|---:|---:|
| 第一台，全数值路径 | 46.815 | 21.701 | 20.080 | 2.411 | 24/24 |
| 第一台，仅寄存器和检查 | 44.877 | 20.740 | 17.710 | 2.506 | 24/24 |
| 第二台，全数值路径 | 17.548 | 7.558 | 7.372 | 2.373 | 24/24 |
| 第二台，仅寄存器和检查 | 16.809 | 7.008 | 6.771 | 2.475 | 24/24 |

两台 C 编译器版本分别为 14.2.0 和 15.2.0。原始时延有波动，分组按全部六种顺序各四次；表中单项时间的中位数之比不一定等于配对中位数。该数值实验不会使[事件写入的预测结果](EVENT.md)自动通过。

## 进入 Rust 的验证

[新的四进程测试](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/95709a216e5bf021784e91b3393a911c8ebb0b1c)使用独立的优化库及原时间库。四个阶段共 24 次寄存器调用、2 次时间步，最后一个进程 0 次计算，所有收发摘要与[最初结果](pair_live.json)逐段相同。第四进程还检查不同库身份不能打开原表，文件和见证都不变，之后用原身份打开仍得到同一头。Neuron 424 项通过，无跳过，包含前一轮用例。定向修复退出 0 且未改测试文件，格式化调整一个文件。受控模型与私有测试宿主仍是前提。这不是已有安装的热切换授权。

## 重做

沿用[原生宿主准备](NATIVE.md)和同一 Linux x86-64 环境。第二台可以只复制已核验的程序、输入与所需的数值库。任何固定摘要不匹配都应先定位原因。

```sh
set -eu
python3 -B "$lab/register_edit.py" "$work/register" "$work/Hepta" "$work/edits"
cmp "$work/edits/variants.json" "$lab/register_variants.json"
cmp "$work/edits/live/register.hepta" "$lab/register_live.hepta"
python3 -B "$lab/register_profile.py" "$work/Rdatasets/csv" "$work/register/register.so" \
  "$work/orders/native/temporal.so" "$work/event" "$work/fused" "$work/edits" "$work/profile.json"
python3 -B "$lab/register_recheck.py" pack "$work/Rdatasets/csv" "$work/inputs.bin"
python3 -B "$lab/register_recheck.py" run "$work/inputs.bin" "$work/register/register.so" \
  "$work/edits/direct/register.so" "$work/edits/live/register.so" "$work/orders/native/temporal.so" \
  "$work/event/event_write.so" "$work/fused/event_step.so" > "$work/second-host.json"
python3 -B "$lab/register_restart.py" "$repo/codex-rs" "$work/edits/live/register.so" \
  "$work/orders/native/temporal.so" > "$work/restart.json"
```

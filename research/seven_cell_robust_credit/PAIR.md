# 真实 HIA 寄存器、时间迹与冷恢复

[试验前约定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11594db03ae0311d0a7ad12e282515ccf3110c11/research/seven_cell_robust_credit/PAIR_PLAN.md) · [共同日志](CJ06.md) · [Rust 侧](../../codex-rs/hepta-neuron/src/cell_paired_native_tests.rs) · [数值端](pair_peer.py) · [执行摘要](pair_live.json) · [版本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/52741f9f61a8e379be509f5ee914ad10c9ecdd42)

在一个共享的 CJ06 日志和原有的独立见证上先后启动四个新的 Rust 进程。父进程检查每个子进程都完成了指定阶段。HIA 数值端跨阶段保持运行，仅持有固定库和预期调用次序。每次寄存器调用的原状态和命令均由 Rust 发出。最后一个进程建立空会话并显式结束，期间没有新计算。

| 子进程 | HIA 寄存器调用 | HIA 时间步 | 检验 |
|---|---:|---:|---|
| 首次写入 | 5 | 0 | 初始化时间迹为 (4, 0)，写入 6，持久化原始结果，记忆操作尚未提交 |
| 首次恢复 | 4 | 2 | 读回两次只提交一次。从记忆得到 6，时间核输出 (5, 2)，与 Rust 的逐维结果一致，把 HIA 的第一维 5 送回记忆，保留结果 |
| 再次恢复 | 15 | 0 | 读回首次与末次值为 (6, 5)。写入有效零后保持，再重置为空，最后写入 −8。旧观察已失效 |
| 只读复核及已完成操作重放 | 0 | 0 | 重读最后和最初回执，确认最新值均为 −8，修订号为 6，共享头不变 |

寄存器用 [cbae9bf 的原始程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/research/cell_biomimetic_20261221/continuation_v2/persistent_memory/cell_persistent_register_q24.hepta)，三个缓冲区分别为 68、88、68 字节。直接发射的显式借用接口还返回高 32 位状态。外层接口成功、内层返回 88、源和命令不变、六个保护区未变、Rust 独立重算的 88 个字节都一致才推进。两份库合计核对已映射代码 26,911 字节。寄存器是额外加入的缓冲区模块，时间核来自十八模块清单。

这是普通进程退出后的冷重开。只模拟提交前退出，未在物理掉电下测试。两次模型推理由受控端口产生。时间核在这条路径上为交叉核对与写回供值，Rust 仍是时间检查点的所有者。此版本把寄存器数值转成原测试编码器可识别的字节，相同值的新旧写入在后续请求中没有独立的版本字段。不能由此推出学习收益、生产可用性或递归改进。另有[逐字节前缀](CJ06.md)检查文件恢复行为。

带显式数值端的单包实测通过 421 项，无跳过，和上一轮 420 项重叠。`just fix` 没有改变两份源文件，`just fmt` 调整了一个测试文件。执行前后均保存摘要。缺少显式数值端时相同测试走固定字节夹具，其通过不能代替本轮实测。

## 复现

按[十八模块](SCHEDULE.md)准备同版本的 Hepta 编译器、Rust 测试依赖、原始输入和已构建的 temporal.so。在本仓取回原始研究提交。使用受信任 Linux x86-64 测试机，保持链接器版本与参数一致。每次构建使用新的工作目录。第二个参数可以是持有原提交的单独仓库。

```sh
set -eu
git -C "$repo" fetch --no-tags --depth=1 origin cbae9bf26407225452148539dc1cacf6b4ceea1c
python3 -B "$lab/mem_image.py" "$work/Hepta" "$repo" "$work/register"
cmp "$work/register/pair_lock.json" "$lab/pair_lock.json"
python3 -B "$lab/pair_peer.py" "$repo/codex-rs" \
  "$work/register/register.so" "$work/orders/native/temporal.so" > "$work/paired.json"
```

数值端报告四次会话和按真实顺序计算的收发摘要。对照 `pre_format_test.runs`。这里只给已知项目库加载封存映像，不能推广为不信任原生代码时的隔离机制。

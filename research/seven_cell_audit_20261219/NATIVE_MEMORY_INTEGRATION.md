# 冻结 Q12 MEM 的原生请求接线

本批实际接通 `CellOwner → ToolCell → HostToolPort → native_memory_operations → hia-native Rust driver`。它在七 lineage 的研究 population 中放入一枚冻结 MEM `deterministic/tool_wrapper`；其余六枚为数值占位组件，plasticity cap 为 0。模型是已有合成 HMCELL3/Q12 hard-tanh 资格夹具，未宣称来自 Python 学习头转换，也未获得 serving admission。

## 工件与调用身份

`NativeMemoryArtifacts` 先固定 binary、model、manifest、构建证据、native profile、adapter 源码与 port 源码的摘要。`native_memory_cell` 据此构造 `ToolCell`，然后才把真实 `ToolCell.identity.digest` 绑定为 adapter 的 caller。native component 摘要另包含 partition 和 epoch，因此它与 caller 摘要有不同职责，没有循环定义。

最初 adapter 逐字节复制，原 SHA256 `a45dd1dceac4cf82c4f934d77ef78506b8e6b32bd4fc765c3e57897ebc52326f` 的文件及 v1–v3 冻结包均保留。发布候选 v4 对三文件使用锁定 Ruff 0.15.13 格式化，逐文件 AST 一致；依赖基础版本为 `9c0638387fbc3851d61bb1c7e1a42617becba1a6`。实际 Rust driver SHA256 为 `5181675317c396785ce4de08cf7bee63d6cc134e9136be94bfd85590a77e63d6`，数值 profile 为 `6cc5f5b3e5d9b492ec098a8b62569043e1ca7174eb157c243eb5c532bad07440`。摘要提供一致性，不构成执行权限。

| 发布源文件 | SHA256 | 行数 |
|---|---|---:|
| native_memory_operations.py | 3debeea187655058c679af1e512f9b899a3fa932dd485e492e45166824e58cf1 | 487 |
| native_memory_port.py | 2326939998852dcf92bc3b0ab83e4cd4dcbee74d502254c8b5f11b321e5530d7 | 379 |
| native_population_validation.py | 059e0c0ababebe8bd31446863705e9a9cde16a138797b7a6c21720953aab0809 | 497 |

每个 partition/epoch 使用独立 native owner 目录。首次 `invoke` 可以 enroll；`readback` 只读取原身份、收据及 owner attempt，不 enroll、不执行。工具名、工具摘要、caller、partition、epoch、request、operation、参数和预算均与原 owner pending intent 交叉核对。这里不接收 retrieval view。

## 成本与未知结果

固定 work 为 `2*(n*h+(h+1)*bits)` 个 dense MAC 对；当前 `n=1,h=1,bits=2` 夹具为 10。它不是 FLOPs、能耗或全系统工作量。预算不足会在 native enroll/execute 前拒绝；Python owner 对已预留的未知调用继续保留 pending。

正常返回由 `CellOwner` 测量完整 Python invocation。adapter 的 `original_cost.elapsed_ns` 仅为 Rust 子进程墙钟，不能替代完整 invocation。ACK 丢失后的 readback 必须找到原 `owner.sqlite` 中该 partition/request 唯一 `phase='invocation'` 的完整 elapsed；没有记录时保持 pending，不补 0，也不以 child wall 代替。

## 实际验证与复现

`native_population_validation.py` 在 rog 的 Python 3.14.4 环境调用真实 hia-native binary。发布候选 v4 运行 11 个冷 Python 子进程，覆盖正常执行、原请求冷重启使用相同 artifact、重复 request 不增长 native sequence、新 request 独立 scope、已知原耗时的 ACK 恢复，以及 native 完成后真实 `os._exit(76)` 导致原完整耗时未知时继续 pending。

负控先对真实 missing session 的 pending `read:1` 执行只读 `_validate` 并通过，再逐项扰动 10 字段验证拒绝。独立低 work budget population 未创建 native store。v2 修正 v1 缺少合法 pending 负控基线的问题；v3 用 `contextlib.closing` 显式关闭只读 SQLite 连接并验证最终无未收集 WAL；v4 在 AST 相同的格式化源及格式化依赖上通过相同 11 进程、6 项契约。v2 原件连同当时 WAL/shm 完整保留，未重写。各轮不是独立效能样本。

v4 `RESULT.json` SHA256 为 `d02db7cfc421db0abc65b00a1607b76d15ab6d82e432a1765ba8a82e4201738f`，完整源包 SHA256 为 `a0cffa3c4d39738d486a9aa370534d8b38444e104ddc58fd6aed81e6e5abedc8`。四项已提交操作的完整 owner invocation 为 `603279450,300329069,582223913,578007335 ns`，对应 native child wall 为 `232773643,224196619,221521275,226826422 ns`。这些观测不支持速度优越性或物理总成本结论。源码清单、stdout/stderr、native 收据、SQLite 与 manifest 均保留。

冷重启验证使用同一冻结 source 包。跨代码版本恢复仍需要宿主加载原历史工件，不能把当前格式化后的新身份冒充旧身份，也不会自动改用 latest。

```bash
PYTHONPATH=scripts python3 -B -m hepta_cells.native_population_validation \
  --binary /absolute/path/to/memory_cell_read-native-identity \
  --model /absolute/path/to/model.bin \
  --manifest /absolute/path/to/manifest.json \
  --build-evidence /absolute/path/to/rust-identity-examples-run.json \
  --output /absolute/new/output-directory
```

此功能依赖现有 adapter 的 POSIX `flock/fsync` 和已测 native binary。它没有改 Rust 编译器、没有训练模型、没有接入 Agentd 生产服务；接线一致性仍不能推出七类已学习能力、递归改进或全局 NDU 提升。

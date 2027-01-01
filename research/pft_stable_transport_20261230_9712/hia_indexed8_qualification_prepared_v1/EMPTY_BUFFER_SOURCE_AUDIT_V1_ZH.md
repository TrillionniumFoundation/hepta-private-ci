# 零长度 readbuf：源合同核对

本核对只阅读源文件，没有调用任何 VM、native、Core verifier、模型或 journal adapter。

## 原件

固定源是 TrillionniumFoundation/Hepta 的提交 `2c9b23acfc4d25293797acc22221b1cf0e3e443c`：

| 文件 | Git blob | 阅读范围 |
|---|---|---|
| hepta/hia_agent_buffers.py | 8c1074a9437d4343f0d00c36b8dc3c24c68ce2a0 | 完整文件 |
| hepta/hia_native_byte_abi.py | 1c5e935b9544f824b1f589c36d34c8bf8a3aadce | 完整文件 |
| hepta/hia_agent_runner.py | df3f4f241c4859fd74e6f31e718890cb2ce502b7 | 完整 run_native_batch、_sealed_native_functions、main、_run_request |

三份相关源保存在 basis。默认 backend/validation 的新鲜已发行原件及 manifest 保存在 contracts/discovery；其 implementation identities 与原 inline2 一致。此处固定源阅读不冒称所有已安装 owner 的闭包证明，未来正常链仍逐阶段核验实际安装和 receipts。

## VM 的两个外部 root

`reference_observation` 对每个 loan 参数无条件构造 `_Owner(-index-1, bytearray(buffer_bytes(value)))`，随后将它加入 external。零长度没有跳过分支；两参数恰为两个不同的负 root identity。报告的 `distinct_roots` 是 `len(external)`，因此案例 3 的两个空 readbuf 仍然是 2，案例 4 的 512 B query 与空 body 也是 2。

外部长度是两个 buffer observation 的长度总和：案例 3 为 0，案例 4 为 512。它们不进入 Core heap 账。两条早退都不执行 buffer.try_new，因此 allocation_attempts/allocations/frees/owners_created/owners_dropped/peak_bytes/loans_started/loans_ended 全为 0。live owner、bytes、local loans、chains 和 chain nodes 也应为 0。

## native 的零长度 backing 与 ABI

正常 `run_native_batch` 对零字节 snapshot 写入一个 backing 零字节，但 record.byte_length 保留 0。子进程用 `mmap(max(1,len(initial)))` 创建存活 backing，传给 wrapper 的参数是 `(address,len(initial))`，没有把 backing 的 1 B 冒充语义长度。

`_reference_emit_wrapper` 先校验 length 不超过 extent，再对 length 做零判断。0 直接到 admitted_empty，跳过非空才要求的 null/address-overflow 分支。两参数均 readbuf，既有 ABI 不要求只读区互斥；本普通 runner 仍为每个参数独立创建 backing。这里不通过实际裸指针调用来测试 null/alias；提交的是正常字节 snapshots。

子进程 reset、hash 和 readonly 比较均使用 `mapping[:len(initial)]`；父进程确认子进程终态后，要求 backing 长度为 `max(1,size)`，再截取 `data[:size]` 并重算 observation。故语义长度 0 的 SHA256 是空串的 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`，不是 1 B 零的 SHA。冻结 workload 对案例 3 的两 buffer、案例 4 的 body 均用该空串身份。

这说明零长度案例符合已有普通调用合同。只有实际新 VM/native 原件能确认该固定 Core 在当前部署中的本次行为；旧两例仅是非空案例，未被挪用成空缓冲已观察证据。

# BP v2：实际停止证据与零调用终态冻结

这是执行接口说明，不是实际停止回执，也不批准训练或读出。必须先得到全部三个固定方法的原 supervisor 回执，再由独立审阅者确认各自已经停止。代码只校验已审阅声明及原始回执的 bytes/hash；它不自行认证 H 或其他远程 scheduler。

## 外部声明字段

外部 JSON 顶层必须含下列字段。不得将下表中的描述文字当作实际值。

| 字段 | 必须满足 |
|---|---|
| schema | `weightcode-offline-scan-reviewed-external-terminals-v2` |
| input_lock_sha256 | 实际经批准的 `PREPARATION_LOCK.json` SHA256 |
| method_order | `seq_grad_emb_head`、`rulegen_mixed_grad_full`、`rulegen_mixed_sparse19_sal`，顺序固定 |
| methods | 恰好上述三个 key，各含下表字段 |
| all_method_processes_authoritatively_observed_stopped | `true`；必须有实际原回执支持 |
| reviewed_before_any_sealed_model_forward | `true`；这也是实际执行顺序要求 |

每方法对象必须含：

| 字段 | 必须满足 |
|---|---|
| status | `succeeded`、`failed`、`timed_out`、`killed` 之一；unknown/running 不接受 |
| known_stopped、no_active_method_process | 均为 `true`，由原始停止证据支持 |
| attempt_count | 整数 `1` |
| job_id | 此方法唯一实际物理 job ID，三个 ID 不重复 |
| exit_code | succeeded 必须是整数 `0`；failed 必须非零整数；timed_out/killed 可以是 null 或非零整数 |
| cpu_max | `400000 100000` |
| memory_max | `8589934592` |
| maximum_phase_seconds | 65 行方法为 `3600`；另两个方法各为 `10800` |
| stop_basis | 说明观察到的实际停止依据；仅“没有回信”不足以确认停止 |
| raw_receipts | 非空数组；每项为 `{path, bytes, sha256}`，引用外部声明同目录下原样保存的 supervisor 回执 |

`path` 必须是规范相对路径，不能越过声明所在目录；每份回执路径在三个方法之间也必须唯一。`bytes` 与 SHA256 必须等于实际原字节，不能重写后伪称原件。单份回执上限为 32 MiB。本接口没有把任意自报 JSON 转化为远程执行证明；独立审阅者还须核对 job、实际资源、退出状态、全树停止和原物理命令。

## 执行顺序

1. 准备得到实际 source/input lock；三个 fit 都按各自一次物理命令运行。任何未知 launch 保留，不补一次。
2. 全部三个方法已知停止后，保留成功、失败、超时、kill/OOM 的全部可得输出、checkpoint、成本、phase marker 与原始 supervisor 回执。
3. 审阅者制作上述声明，并记录其准确 SHA256。
4. 在原准备目录调用下面的零模型冻结动作。它仍会核验所有共享输入、完整成功网格、失败证据、原预约和原选择；失败或未知不能靠声明绕过输入核验。

```text
python implementation/run_bp.py freeze-terminals
  --root <原准备目录>
  --expected-lock-sha256 <实际已批准 input lock SHA256>
  --stops <独立审阅后的实际停止声明>
  --expected-stops-sha256 <该声明准确 SHA256>
```

这一步只读和复制证据，没有模型、backward 或 optimizer 调用，也不授权最终读出。它生成 create-only `TERMINAL_MANIFEST.json`，保存所有三种状态和成功方法的选择，并封住随后 fit。原已批准输入代码/数据不变。

5. 独立核对终态清单的准确 SHA256。用 `readout` 不带 `--execute` 可以做零调用预检；实际一次读出还需独立批准的物理命令。

```text
python implementation/run_bp.py readout
  --root <原准备目录>
  --expected-lock-sha256 <实际已批准 input lock SHA256>
  --expected-terminal-manifest-sha256 <实际已批准终态清单 SHA256>
  [--execute]
```

只有完整成功方法读取固定的被选 child，全部成功方法都读取，失败方法无 child。三个方法全失败时 `--execute` 也只写明确零调用行政摘要，过程可返回 0 但 `execution_complete=false`、`usable_bp_result=false`；不能把正常保存失败报告的退出码误当成 BP 实验成功。

freeze/readout 仍可能因输入不一致、未知状态或保存失败而拒绝；这些错误不许可自动清除 marker 或重跑科学。只读审查可继续，任何新的科学修订必须保留原失败并另行事前声明。此同目录协作约束不提供跨主机或目录复制的全局执行认证。

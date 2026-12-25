# HIA mixed96 实际结果独立只读复核

## 结论与范围

未发现确定差错。原 H `1a2a80f7a9b-d253-1c3ca` 的实际 status/read 均已独立取得：exit 0，output_complete、output_durable、terminal_publication_confirmed 为真，未超时或取消；stdout 223 B、stderr 164 B 均双 EOF。具体原件路径与完整 SHA 见 BINDINGS.json。

本次仅读取既有结果、原始逐调用输出、快照字节和必要源码，检查保存记录的一致性。没有启动 H 作业、Native、SMT、模型、资格、打包或 Git 写操作；所有原件未修改。

## 逐调用完整性

完整读取 NATIVE_OBSERVATIONS、OWNER_FINAL、STAGE、COMMIT、RESTORE 五份大原件，绑定每块文件版本并核完整 SHA。192 个事件、192 条 ledger call、192 个不同 Native PID、192 份不同 process-output receipt 相互对应。

顺序恰为 96 forward 与 96 inverse，每方向索引 0–95。逐调用参数与固定 stage 字值相等，逆向准确交换原字/候选字；所有不安全整数按原十进制字面量保留，没有经 JavaScript 浮点取整。ledger 内 receipt 与独立 event 完整相等。

384 个流引用及回执对应 385 个去重 artifact 文件，共 470401 B，均已完整读取并核对 SHA/长度。每个原始 stdout 报告与 event 内 Native report 相等；每次只测量一次，warmup 0、repetitions 1，返回字值准确，mismatch false。逐调用 stderr 为 0 B。所有调用真实返回、终态确认、进程组消失和双流完整，无未决调用、缺失位置或额外重放。

## 模型字节与阶段头

完整读取原模型与候选的两份 119864 B artifact，逐一核对 21 角色切片 SHA；96 个 stage 字值也与真实模型两个选区逐字对应。

| 项目 | 实际身份或数量 |
| --- | --- |
| 原模型/恢复模型 SHA | 116d4a470398ca3fe540b04e837f7ca1aa7d4a4d4f61c955bcc0424e8e85aaf8 |
| 完整候选 SHA | 005708692ad0c941a294bc2870bb3ba022e1a524ffb9b01bc24b67d0192bd656 |
| image_refiner__2__bias | [75672,76184)，512 B，64 字变化 |
| image_refiner__0__bias | [52376,52632)，256 B，4 字变化 |
| 选区外 | 19 角色、119096 B 逐字不变 |
| 同值位置 | 每方向 28 字，仍全部真实调用并计费 |

| 阶段 | generation / epoch | 活跃模型 | 费用状态 | 已完成调用 |
| --- | --- | --- | --- | ---: |
| Stage | 0 / 1 | 原模型 | await_decision | 96 |
| Commit | 1 / 2 | 完整候选 | await_decision | 96 |
| Restore | 2 / 3 | 原模型 | complete | 192 |

最终 head 为 ready，pending_stage、candidate_artifact、reservation 皆 null。三条 operation 为 complete，其原保存 reply 与阶段原件相等。同一代码 lease 正常释放，service 最终 active=0；代码 slot generation 与模型 owner generation 分属两个协议，不混用。

## 成本范围

| 原始测量窗口 | 实际值 |
| --- | ---: |
| 192 字调用 Native measured time | 1639797 ns |
| 两次 fresh-admission Native measured time | 14567 ns |
| 194 次 Native measured time 合计 | 1654364 ns |
| 192 次 host call wall time 加总 | 37.081735495 s |
| 事务开始至末次 transition | 40.089733504 s |
| worker 写 RESULT 前 | 44.558110700 s |
| owned child receipt 窗口 | 44.709164921 s |
| 外层 stdout 收尾窗口 | 46.609020446 s |

这些窗口有包含关系，不相加为总费用。Native measured time 保持原 ctypes/FFI 调用口径；192 项 actual_native_cpu_ns 仍为 null，未补成 CPU 测量。完整预留为 192 × 10 s，事务上限 1970 s；实际较快不改原上限或未来保证。

Fresh admission 的四份实际 child 回执与八个流引用完整：2 reference 加 2 Native。两个实际 build 对应四个完成的 linker 命令，原 refinement evidence 保留五个 solver query。新增普通 service 成本记录九条，均 completed、非 replay；192 lease 调用在独立 word ledger 中结算。

## 最终库存与警告

13 个主机检查全部 true。manifest 的 562 个前置原件加最终 RESULT 与 OUTPUT_MANIFEST，恰为 564 件、10432776 B，与原 H stdout 相同。完整原始输出库存依照已读 manifest 绑定；本审没有重复读取全部 SQLite/父树或所有 564 payload。

外层 stderr 原样保留 164 B，SHA256 `30b17b567faee10251f4ee3948437d30fa20268cc25b986f80200f6d8958e01b`：

```text
/home/qian-qi/.cache/ndu-hia-mixed96-model-snapshot-source-282018167c22-v1/source_v1/run_model_copy.py:147: SyntaxWarning: 'return' in a 'finally' block
  return 1
```

该警告属于外层 H；事务 child 的空 stderr 不覆盖它。两次只读大文件 chunk 请求曾因 SSH session refused 返回工具错误，随后绑定同一 version 完整读回成功；这不是科学重跑或新的实验失败。

## 实际出口

结果支持固定 7103/k0 两 bias 在隔离真实模型快照上的 u64 apply/commit/restore。model forward、registered Linear MAC 都为 0；floating continuation、scientific quality adopted、production applied、hardware/batch CAS、global NDU qualified 均为 false。原 fresh evaluation 的 outcome=unchanged，按既有 allow_unchanged 首次准入合同采用隔离代码 slot，不能解读为模型质量改进或生产权重采用。

来源/runtime 首末一致性使用原闭合 RESULT；本审没有重新读取 4453 件父树，也没有改变旧失败、旧 UNKNOWN 或其他运行。

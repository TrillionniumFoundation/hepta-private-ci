# 已保存 q2 语义回滚证据：独立只读审计

**结论：冻结的单次独立审计通过。** 本审计没有导入原模型或执行器，没有运行新模型、原生函数、反向传播或参数补丁。审计对象是原 q1/q2 私有归档的实际字节、请求及返回、输出与 SQLite 记录，不是重新开展实验。

## 身份与执行

源码为 48,549 B，SHA-256 `dc0b9a2d3239461c33e21d2277955f2fb5d1cee98a17df664e18a8c787533c6a`；协议为 5,561 B，SHA-256 `a8ade23345e64fb616257209d913e9bd93670e7fafce66825c97c1d24cbf5680`。根代理先逐段静审批准，随后仅执行一次，原源码和协议前后身份相同。

原审计结果 `RESULT.json` 为 7,528 B，SHA-256 `b46c804cf60a4f0669bd4d51ae1a8cd49627a14c80202ec4aea7628214789b25`。外部执行回执 `execution_q1/EXECUTION_RECEIPT.json` 为 1,812 B，SHA-256 `78646f81dfc671301a478171e2f639077ccd2442a8e832b3a2eb408a79a7d683`。退出码 0，stderr 为空；内部 CPU 0.103089861 秒、wall 0.104671056 秒，外部 wall 0.215823994 秒，峰值 RSS 20,608 KiB。实际读取的 CPU soft/hard 限额为 30/35 秒、地址空间 512 MiB、affinity 为单核；外部超时为 75 秒。

## 原始证据对账

| 原始材料 | 独立检查 | 结果 |
|---|---|---|
| 固定私有 ZIP 2,350,851 B，SHA `215ac9e6…` | 575 个唯一安全成员、574 个 payload 逐项 SHA 与 CRC，归档前后身份 | 全通过 |
| q1 原始失败与 106,496 B SQLite | 原 jsonschema 缺失、exit 1、request/nonce/witness；contexts、requests、costs、execution_budgets、slots、leases 均 0；无 owned 表、无 evaluator 产物 | 保留原失败，未当作成功 |
| 原始、修改后、恢复后 9,988 B safetensors | 固定 B 描述符；仅 payload 第 64、65 个 F32 词改为 +0；472 B 头部及其余 2,377 词保持；逆操作后全文件逐字节相等 | 通过 |
| 23 组 JSON-RPC 工具请求/返回 | 8 个 binary_read 页重组 4 个实际缓冲，逐页 SHA、版本、游标、EOF；inverse 的输入等于实际 stage 返回 | 通过 |
| 两次相同请求键重放 | 每次原 job receipt 和完整返回保持一致；与原生 intent、SQLite 请求和结果关联 | 通过 |
| 基线、stage、restored 三份 576 B logits | 独立解码 72×2 F32；重算 tie=0 argmax、原始 ACT 标签、覆盖率、半单位离散代价与四个 gate | stage 拒绝；恢复接受 |
| q2 241,664 B SQLite | 私有副本 `mode=ro&immutable=1`、只读 authorizer、完整性检查与关闭后原 SHA；2 complete owned calls、3 released leases、1 closed owner、0 active/0 pending | 通过 |
| 原生与控制器 journal、进程终态 | 原角色计划、参数、槽/代际/工件/lease、close intent/ACK/cleanup；外层和 worker 的 request/exit/witness 与可信状态；两个 call client 和 close client 退出 0 | 通过 |

## 语义验收

stage 的 72 行 logits 都与基线不同，四门中只有 `PRICE32_ACT2_logits_byte_preserved` 为假，因此必须拒绝。ACT40 的 raw correct 均为 20，coverage 均为 40，总代价均为 40 个半单位；三个 ACT 门保持。这不构成新能力改善。

inverse 后 72 行 logits 原始字节和完整 v2 观察对象全部回到基线，四门全部通过。两次原评价共保存 144 个 head 返回和 144 次内部 base hook，内部 hook 不另计为 144 次新增完整前向。

编译准入另有一例零记录补丁 workload，已从原 artifact 引用解析并核字节。它与两次 owned 调用分别计数；不能把“2 owned calls”表述为编译评估在内的所有原生入口总数。质量和 affine 角色没有执行调用。

## 结论范围

本结论证明已归档的固定负对照确实经历拒绝、逆操作与恢复，并完成该次生命周期清理。它不证明普遍回滚正确性、隐藏测试质量收益、完整 encoder 行为、交易安全或生产采用。原运行实际 Runtime 为 `73e12d840c9c9a8c47661c0432483d820b01d010`，`05e4420d…` 是后续文档契约提交；两者未混称。

softmax 概率来自原保存返回，本审计检查其 logits/输入身份、有限值、范围和原决策规则，没有重新执行或证明 Torch softmax/libm 后端。原资源限制是请求及持久记录，不能据此冒称已观察当时运行中的 cgroup。外部二进制归档引用已核其协议绑定，本审计没有重新执行该二进制，也没有再次读取 live checkpoint。

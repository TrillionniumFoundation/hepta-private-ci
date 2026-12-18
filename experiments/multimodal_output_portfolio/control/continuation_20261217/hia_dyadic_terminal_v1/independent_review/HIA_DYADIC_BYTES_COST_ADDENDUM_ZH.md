# HIA 终值核：新增字节与成本账独立接收补充

## 范围与结论

本补充只覆盖根方后来保存的 object、ELF、五份 SMT 文本、完整成本账和本地派生 canonical Core。与原 22 case 审阅 `e4e8a953d4a8d75bc7420b965ff9c26b93e2b48d` 并存，不覆盖或重写旧结论。
**新增字节身份与成本字段交叉核对通过**。只运行了标准库纯文件 reader，读取 JSON / 字节、SHA、整数账目和自有 JSON 规范化；没有 H、编译、AST、solver、VM、native、模型或原实验重跑。
完整读五份 SMT 文本及其原 receipt 引用；全部 1,575 条 ledger 由 reader 解析并逐项归类求和，未冒领每条无关历史请求的语义审计。

## 新原件身份

| 原件 | 字节数 | SHA256 |
|---|---:|---|
| actual/risk_terminal_numerator.o | 1,088 | `90b29258faa31adb6fc5974a7991fda75fefe18b3bda4df713bbffdc78e6b676` |
| actual/risk_terminal_numerator.so | 13,728 | `bea724b4d5256613a21468899694364336f5f100602de7700588a2d77d36375e` |
| actual/full_cost_ledger.original.json | 349,629 | `82185221c60f14c93ee201d1a26cbae1d355275b1448b36e9532b89fe085a55a` |
| actual/canonical_core.locally_derived.json | 778 | `1f9fff89a22bdd58f12824ce700cb470ecfb6a3edc5985f1fadc76d394b3a50c` |

object / ELF 的完整原字节与 build receipt 中相应 artifact / object SHA 相同；这是本次新增完成的实际文件核对，旧审阅当时仅有 receipt 身份。
五份 SMT 分别为 237、243、3,093、2,146、3,729 B；各完整 SHA 与 native_evidence 的 query 及 artifact 引用一致，详列 bytes_cost_crosscheck.json。
SMT 只作文本与身份接收；没有重新判断 solver 的 sat / unsat，也没有把原模型和 caller 假设升级为无条件机器正确性。

## 成本归属

成本账 context 为 `ctx-b419dabf8247499e9a2ed20ffb486001`，摘要与原 context / build 相同，entries_truncated=false。
1,575 项中，4 项明确归该 context、1,571 项没有 context_id、0 项归其它 context；序号严格递增但有历史空档。1571 completed / 4 rejected 只是该留存前缀的状态计数。
四个本 context 项是 candidate、verify、emit、verify，逐项整数 wall_ns 合计 **3,616,651,802 ns**，等于 context_tool_wall_ns_before_evaluation。
evaluation_wall_ns_through_report 为 **15,822,925,531 ns**；native_child_wall_ns 为 **15,009,998,586 ns**，是评估内部字段，不再加一次。
仅按声明边界，pre-evaluation 与 evaluation 两段相加为 **19,439,577,333 ns**。这不是完整搜索、模型、采用或未来部署的总成本。
无 context 项合计 **130,222,770,387 ns**，与 unattributed_discovery_artifact_read_wall_ns 相同；不能全部分摊给当前 context。
external discovery / model tokens / model wall 均为 null；external_costs_complete=false、full_search_cost_complete=false。未知费用不改成零，账本的“failed attempts retained”也不是本审阅独立证明全部历史已收全。
原 net_optimization_benefit_proved=false、adopted=false 保留。原 baseline / candidate 同一 artifact、目标改善 0，新增账本不产生净收益或性能提升结论。

## Canonical 内容与未知任务必须分开

从已知自有 1,329 B Core JSON，以 sorted keys、compact separators、UTF-8、无末尾换行重新序列化，得到 778 B，与本地派生文件逐字相等，且 SHA 等于服务原返回的 canonical digest。
这建立本地内容身份，未声称实际取回服务 canonical 文件。原 canonical read job `1a2890a0eee-774e-5363` 仍是 unknown / cancel_unknown，termination 未确认。
没有分配替代 read、没有覆盖旧 unknown 回执，也不能由 hash 匹配推断历史管理进程已经结束。

## 纯文件 reader 的实际经过

read_bytes_cost_addendum.py 首次 exit 1：它错误地直接比较整数求和与 ledger 的十进制字符串字段。该失败和源码均保留，不是 HIA 或 kernel 执行失败。
后续只在独立 v2 reader 中对这些字段先严格检查 str / decimal，再用 Python 整数读取；原 JSON 的字符串原字保留，未经 F64。
v2 的原命令为：
`python3 -I -B /workspace/hepta-ndu-research/publication_queue/control_theory/hia_dyadic_return_review/read_bytes_cost_addendum_v2.py /workspace/hepta-ndu-research/publication_queue/control_theory/hia_dyadic_return_review/bytes_cost_crosscheck.json`
实际 exit 0；输出 5,266 B，SHA256 `15eea0f4729cb80e8fd2c74b4b383fb1ff29e9a58c6e1101bf3f4f12d88295da`。原两次 command / tool result 另存 READ_ONLY_COMMANDS_AND_RESULTS.json。
此补充没有重新计算 22 例 terminal 值，也没有导入或执行 object / ELF；旧 case 审阅与全部非收益范围保持。

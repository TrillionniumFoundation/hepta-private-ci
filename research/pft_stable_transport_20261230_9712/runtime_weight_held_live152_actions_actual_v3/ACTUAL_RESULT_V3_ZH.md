# Live held 152：R3 实际结果与完整保存审阅

## 结论和范围

GitHub Actions 唯一 push run **53230001514**、job **164840596169** 在固定提交 f4a17f21f3e15e78a4615f1b7f215337ad687aee 上完成，原实际状态为 completed_passed。原 9 项科学门均为 true；原计数是 **152 个真实模型 forward、2032 个 token positions、88 个真实 native 路由回复、64 个同进程父反事实**。一个持久 helper 对真实逐步到达的 hidden 运行；没有用 saved88 回放替代在线请求。

本轮独立审阅是 stdlib 原字节、JSON、哈希、帧和保存记录检查。最终 **44,236 / 44,236** 条检查通过，同时保留一项真实摘要元数据缺陷，状态为 saved_record_verified_with_summary_alias_defect。它不是“所有 summary 均一致”的结论。未重跑模型、HIA、ELF、量化、控制、权重构造或任何旧 UNKNOWN。执行时 native 内部 Q16 路由本身仍真实发生；“审查器 0 F32 解码”和“候选 0 新 RNE”不能改写成该执行没有 Q16 量化。

## 12 条递归 RPC 摘要污染

HELD152_RESULT.json.rpc_records 的第 **142–153** 条将当次 input_ids 保存为递归 prefix 的同一个可变 list。之后追加实际生成 token，导致这十二份最终 summary request 都包含各自完整最终前缀（含 EOS）。其余 request 字段完全相同；污染范围严格是该 list 的追加后缀。

权威原件 REQUESTS.jsonl 保存每次发送时的独立编码字节。155 份 durable done 的 request_sha256 与对应原 wire request 的 canonical JSON 哈希全部一致；原 RESPONSES.jsonl 与 durable done response 全部相同。每次 forward 及 native 记录另外保存了 list(ids)，其前缀与原 wire 一致。因此四条递归因果链由原 wire + durable done + 当次 forward/native 记录闭合，而不是从已污染的 summary 推定。四个序列分别实际从初始 prefix 按前一步真实 argmax 增长，最后为 EOS，未填充早停调用。

全部十二条旧 summary 与原 wire 的逐字段差异、原 done 引用在 RECURSIVE_SUMMARY_DEFECTS_V1.json；原文件未改。另交最小 SOURCE_ONLY 修复，只把 forward 处 input_ids:ids 改为 input_ids:list(ids)。这不改变提交时的值、算法、阈值或预算，也未执行新实验。

## 保存记录实际闭合

- 152 条 forward 全部绑定固定 typed fixture；12 teacher、64×(parent 后 field)、4 条实际递归共 12 个后续调用，positions 精确为 2032。
- 每次证据绑定一次 body 和完整 [1, prefix_length, 50304] head，保存 512 B hidden、201216 B full-vocabulary logits 与完整双张量 safetensors。审阅比较头结构及 payload 原字节，不重新计算浮点值。
- 64 个 parent/field 的所有 50304 logits 原字节完全相同，hidden 也全相同；各 pair 均选 parent route 0。此直接字节相等支持零差及同 argmax；没有用历史外部 logits 不同而提前退出。
- 12 teacher 保存的 exact-dyadic margin 整数均达到原 >=1 门，目标 argmax 及 route 对应固定 fixture。四条递归输出含 EOS 完全匹配。margin、finite 和 argmax 的数字本身是原 producer 观测；本审阅检查整数阈值/跨记录绑定，不声称独立重算50304维数值 margin。
- 456 套 probe 状态观测 × 76 字段 = 34656 个字段身份比较：before/restored 均为固定父状态；selected 状态仅 lm_head.weight 使用该 route 的整 head 身份，其他75字段保持父身份。13个full-head身份来自原load阶段的固定字节替换哈希记录，未重新构造权重。
- 88 个完整 u64 的高32位均0，低32位匹配 route 0..12；两 readbuf 的 bytes/SHA 对应当次真实 hidden 与固定6272B generation-2 body。保留完整90输入帧（bootstrap+88 query+finish）、90输出帧（ready+88 reply+final）和空stderr，逐帧canonical/完整消费已核。
- 所有逐query回复仍是 reply_observed_provisional，没有把ACK冒充进程终态。一个helper的已知wait4 exit0、两流EOF、完整raw、152 probe的durable outcome后，原seal.done才使generation成为 locally_committed_by_durable_done。外部Rust/跨主机权威lease与production activation仍为false。
- 原source/input before-after相同；7资产、339件Hepta闭包、软件与官方类来源均在原证据内绑定。12teacher与64父counterfactual的hidden/logits SHA也分别等于既有固定历史参照。

## 完整字节与失败历史

两份原GitHub artifact已完整下载，各只一次，没有下载/科学自动重试：

1. launcher ZIP：123643 B，SHA256 6a9aa3c9b45f0c8df873b646fac450ac698c424979a41bd26027d72c52a2bf3e。
2. 主 ZIP：44836213 B，SHA256 e7f32a64f0c5ae26c7abb120f69c81efbdcad959d30a81f9eb3dc430911a7c36。

内层科学ZIP为43317354 B / 776d7ed1eb1ad4eb106769de9d862748e1b39d0cac34f0041268a4d6ab15045c。2534科学成员共42164241 B；加原490211 B manifest共2535成员/42654452 B。全部CRC、长度、SHA、完整清单及原字节复制回读一致。完整job log为148128 UTF-8 B。原元数据、两ZIP、展开原件、审核源/各次原结果与源码补丁均在完整Library包；Git的编码重构清单完整保留同一原ZIP，不把其称为canonical binary GET。

首轮ZIP读取器把producer通过ZipFile.writestr写入的exact manifest（Unix mode0600、type bits0）误要求为S_IFREG，已在所有2534科学文件完成后失败。更正仅允许这个精确名称/内容/属性的manifest；完整重核无缺失。首轮saved reviewer还误用了fixture键名和9门数；第二版完成44211条后因原phase log实际位于artifacts/logs而非logs路径退出。两版完整失败结果和源码保留；第三版才完成44236条。它们都是接收/审查代码的错误，不是补跑科学，也没有删除真实12条摘要缺陷。

本地接收环境发生替换，旧home消失；当前重新创建独立home后保存原artifact。该事件只影响接收端，不改变Actions的已知终态。临时签名下载URL/凭据不进入公开交付。

## 成本口径

| 范围 | 原 wait4 CPU | 原峰值 RSS |
| --- | ---: | ---: |
| 七个直属 Actions 阶段合计 | 88.193375 s | 各进程高水位，不作同时总量 |
| 其中 held_model 阶段 | 72.274754 s | 677356 KiB |
| 其中唯一模型worker（包含其等待的helper） | 69.423670 s | 677356 KiB |
| 其中唯一持久helper | 约0.369531 s | 669836 KiB |

这些层级互相包含，不能相加。原helper的ctypes elapsed 88项合计3720666ns，不等于whole-helper CPU或端到端模型成本。每query的独立CPU/RSS仍null。原owner prefix CPU2.783300022s、wall91.08033735900005s；原Actions main wall prefix116.834649044s。Actions RUSAGE_SELF user8.827364+system6.83467=15.662034s是累计自身CPU，包含imports；原字段excludes_imports不适用于该累计CPU。此处只纠正解释，原receipt不改。setup-python action的独立CPU/RSS/下载成本未由该owner测量，不补造。

结果是这个固定fixture与本地Runtime持久会话的实际闭合。它不自动成为多运营商网络、全局权威generation租约、泛化、新鲜holdout或训练效率结论。

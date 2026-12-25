# 外部已闭合 baseline origin 桥：v1 独立静态审阅

## 结论与范围

**本版不可派发。F1 是确定的正常输入运行阻断：诊断 manifest 的完整 wrapper 被误当作扁平成员表。** 已同步 Root 与作者，作者确认保留 origin_review_v1，另做最小修订。本报告没有执行该错误路径。

在本次完整阅读的其余邻接源码中，未发现第二个确定的正常路径实现 blocker。这个限定结论不等于新协议、父端重折叠、资格或科学已经执行通过；被审包自身声明 execution_ready=false。

本轮共 41 件唯一文件、每遍 789,633 B，首末完整内容、长度、SHA256、工具 version 全部相同。包含：

- origin_review_v1 的 7 payload 与 SOURCE_MANIFEST。
- 22 项旧固定确定性依赖；旧 baseline_reuse、baseline_io、SOURCE_FREEZE、run_once，以及两个真实来源 MANIFEST，共 28 件。
- core_review_v1 清单及 robust_decision。
- 新诊断完整 RESULT，400,860 B。
- caller_review_v1 清单及 robust_backtrack_prototype，仅把审查结论扩到 History 构造失败与其局部保存接线。

全文身份详见同目录 READ_IDENTITIES.json。没有读取或解压原 NPZ/gzip，没有重新计算科学标量或运行候选 import、AST、模型、AD、LP、exp/log、H、Git；没有读取控制侧件或凭据。只做文件/JSON 元数据、静态调用链与有界工作计数审查。

## F1：完整诊断清单与成员表的层级不一致

固定新输入 HISTORY_INPUTS.json 为 69,979 B，SHA256 010640cb891682fab82b7c83c0d342d8c49df40e679c72d481eda11a477ab8be。其 diagnostic_files 是：

```json
{"schema":"hepta.e96.saved-error.outputs.v1","files":{"RESULT.json":{"bytes":400860,"sha256":"a5ade7b0ecc1ccd778deb11414daa8fc28f5cb3a2a6e4ebc9d509cda4a898483"},"...":"..."}}
```

这里省略号只用于报告示意；原清单全文完整读取、保存及逐项比较，没有被改写。

closed_history.History.__init__ 的整 MANIFEST 比较是正确的：真实诊断 MANIFEST 3,085 B / d263010c82fb44955233068791122cbd05b814f1a111528498059faa3fe3614d，解析后等于此完整 wrapper。旧科学清单为扁平 483 成员表，其比较也成立。

随后初始化调用 self.saved("diagnostic", "RESULT.json")。saved 直接检查 name in self.plan[which + "_files"]，再直接索引该层[name]。诊断 wrapper 顶层只有 schema/files，故必在 fixed_history_member_only 拒绝。admit 中后续的诊断 pin 直接索引也有同一问题。

最小修复应保留整原 manifest 的字节与 wrapper 相等门，明确校验诊断 schema 后，以其 files 作为单独成员表；所有诊断 RESULT、逐槽 DIAGNOSTIC 与 item/source pin 均使用该成员表。不能把原 manifest 扁平化后称原字节相等。原 v1 不覆盖，后继仍需首末身份及调用点窄复核。

实际诊断 RESULT 已全文首末读取：schema=hepta.e96.saved-error.result.v1、complete=true、status=saved_diagnostics_complete、first_failure=null、cleanup_failures=[]、runtime_first_last_files_equal=true、source_before=source_after。diagnosis 的 complete/analysis_admitted 为 true，old_selection_or_five_gates_changed 为 false。其十槽顺序与 HISTORY_INPUTS 一致。因此 F1 不是实际来源未完成或不存在，而是源码层级误用。

## 旧身份、状态与 RNG 的保留

OriginAudit 重新构造原完整 key_fields 并核其摘要；ClosedOrigin 直接保留旧 key_fields/cache_key，不把新 freeze 或新 RNG 散列塞入旧记录。新 freeze、桥摘要及当前前后状态另列。

准确层级是：旧 key 有 9 个顶层字段，其中每个 seed 的 semantic_state 有 14 个字段。RNG 文稿所说“旧 key 14 字段”应理解并澄清为此嵌套状态范围；生产代码没有丢失这些字段。

CrossRunState 只在跨运行比较时投影 python_rng、numpy_rng、torch_cpu_rng 三项，其余 11 个状态字段严格相同。它仍保存旧/新完整记录，每次 hit 前后通过原 FixedState.check 检查当前全部 14 字段。没有重建旧 RNG 原字节、reseed、draw-and-restore 或把旧状态冒充当前状态。

原 FixedState 完整核模型身份、无梯度、eval、模块/全局 hooks 为空、固定方法及无实例覆盖。新增门要求 named_parameters=18、buffers=3、state_dict=21，键集合完全相等；全部 CPU/float64/有限，state_dict 原字节等于对应参数和 buffer。全部 21 个原角色和 STEP600 仍由原输入/模型准入与旧 key 绑定。

## 22 源非干扰的适用域

HISTORY_INPUTS 的 22 个固定依赖 pin 与原 SOURCE_FREEZE 及本轮读取的实际旧文件逐项相等。源码要求未来新 freeze 与两侧实际完整文件也相等，并检查 sys.modules 路径和关键导入别名。新运行源码尚未物化于本审范围，不能将未来那一侧写成实际通过。

完整调用链中，JointLowCost 从给定数组构造参数，不调用随机初始化；实际 baseline 端点使用固定 draft/mlp/linear/context/features、完整叶枚举和固定 token/history。row_ops、Ledger、positive_midpoint、exact_law、BiasEdit 及 witness 路径中没有从 RNG 读取数值结果的数据边。Ledger 时间只作账本输出，不影响概率或图像。模型读取的 18 参数/3 buffer 均被覆盖。

故跨运行允许 RNG 三项不同的结论具有明确条件：这些固定源码、全部输入/状态和同一登记 CPU 算子语义成立。它不是任意 Python 或任意硬件的自动纯性证明。新旧十条实际路径见证仍执行并与完整端点对应，它们也不被当作全图非干扰证明的替代。

History 的跨运行 runtime 比较只移除 registered_gate_IO 这一实际费用字段；其余 runtime 字段、extra.files、startup_sys_path、directions 必须同一。原 worker 要求单线程/interop 单线程、CPU NumPy/Torch 版本及 fegetround=0；新状态还要求入点 grad enabled、非 inference，实际 forward 内部仍使用原 inference_mode。

## 48 卷、1,536 行和 26 数组的闭合

三个固定 k0 origin 各 34 成员：TRIAL_RESULT、MODEL_ROLES、16 NPZ 和 16 gzip。代码先逐件完整 SHA 核对，再处理全部 48 卷、每卷 32 行；只有 1,536 行和全部 EOF/关闭均完成才 ready。

每行检查 seed/index/ID、完整 baseline endpoint、原旧 key、原前后 state pin、原 physical_record 与 semantic_forward、141 个 returned 节点，以及完整 public/target/label row_key。每个 NPZ 要求全部 64 个库存成员；选择 28 个 NPY，即 index/id 加 26 个 baseline 物理数组。它并未声称在此独立解压所有 candidate 或 derived 成员。

26 数组对应 171,952 B/行。每个所选 NPY 经过原严格 dtype/shape/header/EOF/finite 检查，逐行 payload 再同原 trace 的 physical_arrays 摘要相等。ready 后每次 hit 仍重读该卷、重核行与数组，copy 出独立 NumPy 数组，按旧 compiled 权重恢复 ReferenceNode；没有新 node compiler 或 baseline forward fallback。

新评分、整数 law、必要 CE 和新增鲁棒门仍在当前试验中实际计算。旧 trace 中 metrics 的摘要只作来源证据，不作为候选新评分。

以上是源码对未来运行的要求。本审没有解压这些 48 个旧 origin 卷，不能写成 1,536 行已由本审实际通过。

## 费用与严格读取帽

所有 history/admission/hit 共享一个原 Reads。super().__init__ 只创建空 Reads，不做读取，后续替换为 history.reads 不丢弃已经发生的读取。

成功最长路径的 whole-read 分解可静态完整重建：

| 部分 | 次数 |
|---|---:|
| 初始历史/冻结/输入与十对旧诊断、proposal | 29 |
| 两侧 22 源的首末读取 | 88 |
| 三 origin 的完整 34 成员首读 | 102 |
| 48 卷预审，NPZ 与 gzip 各一次 | 96 |
| 14 hit，合计 224 卷各两文件 | 448 |
| 130 个唯一 seen 来源末读 | 130 |
| HISTORY_INPUTS 末读 | 1 |
| 合计 | 894 |

原 900 次 whole-read、8 GiB 返回字节、336 次 NPZ、9,408 个 NPY、3 GiB NPY 返回字节帽不变。成功最多 272 次 NPZ、7,616 个 NPY。仅用通用 2,048 B header 门而不解包旧 NPZ，也可给出保守 NPY 上界 1,512,498,432 B，仍低于原 3 GiB；文稿所列 1,497,784,320 B 是更细的固定布局计量，本审不冒称重新解包确认它。

用完整已读 manifest 的文件大小计数，除当前 freeze 的两次读取外，最长 whole-read 返回字节为 2,783,895,597 B。即便对尚未物化的两次 freeze 各使用原 FILE_LIMIT=128 MiB 保守界，总计 3,052,331,053 B，仍低于原 8 GiB。

gzip 继续使用每行 16 MiB、每卷 128 MiB 和独立最多 1 B sentinel 的原 trace_line/trace_eof；返回字节及 sentinel 均计入，close 失败保持主错。文稿 7,836,372,158 B 总 gzip 量依赖已保存 raw_trace_bytes，本审未重读大 child RESULT 或解压后独立重算此精确量，只确认运行时逐卷强制等于原 extent。

Reads 在返回字节前预约，保留实际 returned、未用预约释放、拒绝和 cleanup；NPY 与普通文件都受同一真实计数约束。配额拒绝、异常和关闭失败不被写成零工作或 all-rejected。

ClosedOrigin 仅有 hit；本轮 current_physical_origins=0，旧 actual_work/H 和旧 five-gate search 放在 history 独立字段，历史 forward 不进入本轮合计。每个新候选的十条真实路径见证、candidate 端点、重评分/CE 与两块参数复制仍由原 run_trial 计费。本文不宣称尚未执行的新任务有速度提升或具体实际费用。

## 构造失败与收尾的限定接线检查

额外全文读取 caller 的 robust_backtrack_prototype.py，12,801 B / 009dc1f08b2b6af0fd402cbb214ecec63af369e813d7f1c02d28a638926ee15b。

它先 History.__new__ 保存对象，再显式 __init__；history_loaded=false 时 history_report 使用已存在的 Reads.report，故本次 F1 的已发生读取和首错不会因构造赋值失败而丢失。History 构造完成但 admit/ClosedOrigin 准入失败时，仍持有共享 Reads；baseline_cache.abort 不替换原 primary。

HISTORY_RESULT 保存先于 SEARCH_RESULT；保存失败进入 first/search.failed。success 还要求 cache.finish、完整来源复读、Read reservations 关闭、输入/模型恢复和 output 无错误。未来父独立折叠及完整 owner/H 收尾不在本轮两个 caller 文件的有限审查中；未把该局部接线扩大为整套执行闭包已通过。

## 后继验收边界

后继最小修订应只纠正诊断 wrapper/member table 与相关说明；不得改旧实际结果、RNG 记录、五门、候选顺序或读取帽。Root 审阅并闭合新父/子、装配、资格及真实 H 后，才能评价新运行。原 v1 必须继续记录为静态 blocker，而非已运行失败或已 qualified。

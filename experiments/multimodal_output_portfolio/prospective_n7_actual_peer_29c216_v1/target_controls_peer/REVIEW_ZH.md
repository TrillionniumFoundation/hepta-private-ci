# 新七行 T/S 现成控制链：公开源码与元数据独立续审

## 结论与实际状态

本轮在外部 workspace 新发现并完整阅读了 `public_target_controls_review_v3` 的四份控制源码/协议、两份构建与入口资格脚本及公开审查文件。它已经提供完整的目标运输薄层，不需要再实现第二套 T/S。其 MANIFEST 明确 `formal_release_plan_frozen=false`、`T_target_reads=0`；STATUS 明确尚未执行35次私有源读取、装配、原 T 或 S。本次限定文件名观察没有找到这些阶段的新实际 job、REQUEST/START/终态或 RESULT，不能据此排除尚未公开、远端正在进行或随后发生的工作。

本轮结论为 **源码逻辑审阅通过，正式释放计划、实际 gate、T 和新 S 仍待原件**。不将源码认可写成目标已放行或评分成功；上一包 `repo_audit_new7_existing_s_peer_v1` 的 `SOURCE_CONDITIONAL_T_CHRONOLOGY_PENDING` 原文保持不变。

新 G、独立 R 和完整再准入已有真实成功原件，均与此前同一次运行一致：

| 阶段 | 实际 job | 完整 stdout/stderr | 范围 |
|---|---|---:|---|
| 新 G | `1a2b8e286e9-49c7-b3d` | 319 / 0 B | 7行，joint24 + Direct16，280 bundles / 1120 payload |
| 新 R | `1a2b8ee0147-49c7-c0c` | 317 / 0 B | 完整已保存 typed 图与1120 payload；无新的生成或目标调用 |
| 新 G/R 完整准入 | `1a2b8f4d300-49c7-c64` | 665 / 0 B | R 的原输入指向同一个 G；`T_access_permitted=false` |
| S V2 源冻结 | `1a2b9011ad6-49c7-d50` | 2507 / 0 B | 源码安装/AST，不是 S 科学运行 |
| S V2 入口与保全资格 | `1a2b90201c2-49c7-d5b` | 54 / 0 B | 5组源资格及14份已有 R 元数据往返，0新科学/目标 |

上述原正常请求、START、终态与完整两流由本轮独立 stdlib 元数据脚本再次核对。各阶段的 START 与下一阶段之前已观察的终态有序，详见 `ACTUAL_CHRONOLOGY.json`。`at_unix_ms` 在此是状态观察时刻，不冒充精确结束时刻，更不单靠跨主机时钟证明目标读取的因果顺序。

## 新控制源码及身份

公开控制包 MANIFEST：1170 B，SHA256 `6ed74c3ec5f28a476e99c4cfe6dcfb7724fd8572ee65b9ed536ff4a5b95e5be9`。这与未来包含真实 `RELEASE_PLAN.json` 的 operator `SOURCE_MANIFEST.json` 是两个不同对象，不能把前者或463 B的 review manifest 填入运行时 `--source-sha`。

| 文件 | 字节 | SHA256 |
|---|---:|---|
| target_operator.py | 14462 | `428e9e0ec1f9d577206fa1953c621d9599d8e301f0ef1f8df1230a3bea08e59a` |
| read_target_originals.js | 4634 | `344a9871c76350e806873d23b49566a239e8ba138e9e5ac9fed02016d00446e2` |
| prepare_original_n7_stage.py | 7422 | `2347d00acb4f7843fbcedfd0eb4a25e3e4632d8128dbc70f266ec6a7a3ea9ed1` |
| PROTOCOL_ZH.md | 3421 | `1532a4fc1d67b5d8cb66cefb3f8d950609f6effea9642a3a814c4aae5f0b7b2c` |
| FREEZE_OPERATOR.py | 7128 | `304af779d46813a0f7c83423fe7f6ab694f3efb8893447893bedf4a27af79d2b` |
| QUALIFY_TWO_ENTRIES.py | 3068 | `147c102696ee19cb5ee6757ee31fccf7ec69429157dcbca0e86e3de56aa25b92` |

四个 Python 只进行了 AST；JS 只静读。公开 V3 独立 review 的四文件 pins 与该源码逐字一致。其审阅只补充公开 normal 字段的变化，不替代正式 release plan 或真实 gate。

## 实际因果门如何成立

### 1. 先冻结真实计划与完整评分源

`FREEZE_OPERATOR.py` 先核固定四文件 review manifest，再完整读取已成功的新 G/R 最终准入、S V2 全源 manifest、独立 S review、真实零科学资格及固定登记。它将七行公开 descriptor 承诺、window/source 身份、现有窗口路径与这些 pins 一并写入 `RELEASE_PLAN.json`，然后与四文件一起生成新的完整 source manifest。它不选择新视频或窗口，也不读取任何目标正文。

它要求旧原 T 输出目录尚不存在。这个检查只能证明该固定目录在该执行点缺席；不能证明整个项目历史没有标签暴露。协议保留预处理者、collector 和 annotation CSV 的历史访问，`global_never_exposed_claim=false`。

构建器把 operator 独立 review 按完整 pin 读入，但没有自行解析它的 `passed/files`；root 应使用本轮已核四文件完全匹配的真实审查原件，不能把任意文件作为该字段。S 独立 review 与源资格的字段则在构建器内明确检查。

### 2. 实际 gate 不靠一个 passed 位

`target_operator.admit_barriers` 完整执行既有 original G/R 和新 G/R 准入，包含正常原件、科学/控制双 ZIP、源身份以及 R 的原 INPUT 与同一个 G 的相等关系。它还核对1120 payload完整读回、登记身份、S 全源目录与 review，并将七行固定公开承诺逐项对齐。

gate 保存 `BARRIER_ADMISSIONS.json` 与 `RESULT.json`，后置保存源清单和 PROCESS，只有无失败和无后置错误才退出0。RESULT 给出这一次源 manifest、真实 release-plan identity 与35个固定请求。gate 本身没有目标字节输入，也不访问目标正文。

`read_target_originals.js` 在第一个请求前核同一 gate 的 request/start/job ID、精确 `-I -B ... target_operator.py --mode gate --source-sha ...`、正常退出0、完整持久两流和 stdout 所返回的 RESULT pin；随后核该文件完整读回及35请求完全一致。因果依据是这条实际执行链，而非“某个报告曾写 passed”或跨主机时间戳。

### 3. 35个原始运输请求与装配

固定顺序是7个 descriptor 请求先全部完成，再28个 payload 请求；每个请求为 desktop、offset0、limit65536。带内并行但登记 ID 固定，不按结果或质量改变顺序。任一错误或未知停止该链，不自动重取；没有换样本、codec、模型、encoder 或评分。

assembler 先保存完整私有输入，再将每份原 MCP 返回保存为独立原件，检查原路径、offset、EOF、size、next_offset、完整 SHA、非空 version、descriptor 的生成前公开承诺、episode/participant/window/source 以及28个 payload 的原 descriptor 成员长度/SHA。只在全部35原件匹配后输出旧 `n7_install` 需要的 history/packet。它没有重新构造目标或解码目标。

必须保留两个范围限定：

- JS 的 attempted/progress 标记和逐请求原返回在 `functions.store` 中即时保存，并非源代码内的持久文件事务。会话丢失不能被当成“从未尝试”；应保留 UNKNOWN 并禁止自动重新取得。成功 assembler 才将全部原件固化到私有目录。本审查没有把该缓存说成 durable disk journal。
- gate/assembler 的 `pp_io.save` 是 create-only、file fsync 与完整读回；它不调用 parent-directory fsync。冻结构建器自己的 write 明确同步目录。normal 的 `output_durable` 证明正常两流持久，不能单独扩张成所有输出路径的崩溃持久性证明。

另一个具体输入边界是 assembler 的完整 stdin 上限1 MiB。35个各不超过65536 B 的原返回并不从数学上保证总包装小于1 MiB；最终实际装配必须仍满足该原上限，不能在读取后默默扩大。当前没有读取目标正文，故本审查不宣称实际包装大小已通过。来源 link count 没有在该 operator 中独测，原协议也明确披露。

### 4. V3 只公开 normal pins，原私有请求仍完整

`prepare_original_n7_stage.py --stage T` 对 assembler 的真实四份 normal、精确入口/源 SHA、stdout 实际 RESULT pin、全部计数、PROCESS 无错误以及 SOURCE_AFTER 全清单作合取；之后将 packet/history 的 pins 交给原 T。

V3 的公开 publication 仅保存 `job_id`、四份原件的 bytes/SHA/pins 和私有保留标记，不再嵌入包含35份私有返回的完整 request。`pp_io.normal` 返回的 `originals` 确为哈希/长度字典，完整 `request` 是另一字段；本修订没有把二者混淆。完整 assembler request 仍在 `OPERATOR_NORMAL` 私有目录保存并被 normal 门全读。

### 5. 原 T 与新 S 是两个接口

原 T 继续使用既有 N7 runtime V3：

- source MF `d9c3b7c7071398c870b1cf8c90916287e7274c9b516f395dd1562194d285956c`；
- executor MF `0bb652ac5107e0861a02fabd4489a50c4b50daba78b11c6b7e56a4a4a9ac56ed`；
- output `first_target_install_r3`，key `ndu-prospective-n7-target-install-runtime-io-recovery-93254713-v3`；
- 原 T work180 / child wait360 / normal480 s，CPU240/300、child AS2 GiB、normal memory4 GiB、science ZIP16 MiB、control64 MiB。

`prepare_original_n7_stage.py --stage S` 生成的是旧四臂 S，不是本轮新 joint/Direct S。它可以为旧链生成自己的 controls，但不能拿它替代新280 bundles/1120 payload评分。

新 S 继续使用已经冻结并独立审过的 `ndu-new7-candidate-scoring-...-v2/frozen_source/run_new7_score.py`、MF `b5d505caa296524028fa8638a149f7960a04a0fc87645b6d59f892cad98d0395`、key `ndu-new7-joint-direct-scoring-93254713-v2`。输入含新 G、新 R、同 cohort 的原 T binding；publication 另绑定真实40位 Git commit、同 manifest、独立 review、实际资格和 root T barrier。不能填未知 T job、模板 passed 或旧四臂S结果。

新 S 保持2673 named / 16 phases / 28 LINEARIZE / 0 VJP / 1148总decode，work3600/normal4200 s及原始存储界限；本轮不变动任何预算，也不重复上一包的全8源科学审查。

## Root 可继续的最小引用与剩余门

`SOURCE_REFERENCES.json` 是本轮机器可读来源表。新 G/R 最终报告52756 B / `7671580f…`、S manifest1048 B / `b5d505…`、S独审6079 B / `ce1065e3…`、实际源资格17569 B / `8860e1f9…`的完整路径与SHA均已列出。

尚未由本公开快照给出的项目保持 null，不补造：正式 operator source manifest / release-plan identity、gate job与完整 normal、35次原始取得记录、assembler job、原 T job及双档、新 S实际请求和job。既有 collect 的 RESULT 在 desktop 原收据中有62069 B / `6883a6ba…`的完整 member pin；本轮只读收据，没有重新读取该 RESULT 的完整正文，也没有确认供 freeze constructor 使用的 ROG mirror 路径。root 可复用已经核过的同字副本，若没有则仅补这份公开元数据的原字传输，不重做窗口。

在开始任何下一阶段前，应先协调外部当前同 key 的实际状态，避免两位 root 同时继续同一阶段。这个建议不授权本审阅者发 H 或发任何外部用户消息。

## 本轮核验与非声明范围

本轮100项 stdlib 元数据检查通过，4 Python AST通过；19份新公开原件逐字存档。完整阅读 T 的4源码/协议、2构建脚本、V3独审与S新增审查；依赖 `pp_io` 和原 T 合同重新全文读取，其他同字依赖沿用上一包的明确范围。S现有9个源成员与上一封存快照逐字一致。

没有候选导入、没有调用被审函数，没有重新运行源资格、G/R/T/S、模型、codec、native或数学实验；没有H或Git调用，没有读取 descriptor、target payload、private packet、媒体、F32/NPZ或权重正文；没有下载2.09 GB科学原档。本轮的100项是元数据比较，不是100次实验。一次交互式元数据探查曾因普通 normal 外层还有 status/value 包装而抛 `KeyError('stdout')`；它没有读取私有内容或运行候选，后续独立脚本显式解包并保留此事实。

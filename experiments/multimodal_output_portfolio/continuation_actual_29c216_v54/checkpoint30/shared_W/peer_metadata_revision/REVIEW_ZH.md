# W v1r1 精确报告摘要修订：独立增量审阅

**结论：`ADMIT_CONDITIONAL_SOURCE_ONLY_REVISION`。本次最小修订的完整差分、来源字节和运行 normal 接线中，未发现确定必改项。** 这不是新 producer、saved reader 或 root 审批的实际通过；它也不重置旧失败的状态。

被审对象为 `runtime_hia/ordinary_hard_J_shared_W_v1r1/source_package`，MF 为 **49,557 B / `dfdb53714a206f93e84348c69477121fc391cac0307e269d95e5e2a8baae4ae0`**。其父本 MF 是 **47,523 B / `3e094393092f333ec6449897cf3ba979f36269c00cfc6471a2b538ce5956beb5`**。新完整源码 ZIP 为 **2,796,912 B / `6f6e4f3b4d5f83f10866a122b56b0eb3db5d86ffea661dfac0cb00d193682bf0`**。

本审阅没有调用 H、项目 helper、模型、native、codec、producer、reader 或任何科学求解，没有修改候选源码或 Git refs。实际运行的仅是本报告附带、只使用标准库的 `verify_revision_metadata.py`：读取本地已保存字节、解析 JSON/AST、计算文件摘要和检验 ZIP/运输/normal 关系。它完成 **1,333 项显式元数据检查**；完整原件定位和检查项目保存在 `STATIC_VERIFICATION.json`。

## 1. 旧失败的准确性质及来源

旧 `producer-draft` job `1a2c3dfcd0e-49c7-1a929` 实际以 exit 1 终止，完整 stdout 2,183 B、stderr 0，状态为 failed，日志完整且耐久。命令入口是 `controls/MAKE_METADATA.py --mode producer-draft`，失败位于读取 `B_archive_report` 后的精确 bytes/SHA 比较。原 stdout 明确 `new_scientific_calls=0`、`passed=false`、`preservation_errors=[]`。

原 6 成员失败归档的 `passed=true` 只指失败前缀封存成功，不能解释为 metadata draft 或科学成功。新 provenance 保留完整 normal/start/status/logs、精确 stdout、旧 source MF 及失败归档 locator。本次独立将这些内容与 `root_shared_W_v1_execution` 的原封套逐字核对，未把原失败重新归类。

错误摘要是正确 64 位十六进制 SHA256 后误加 `43`，形成 66 位字符串。正确值为：

`a4535b883de266e76044ae56840775b45befa9deac1401d0b4fb4207614a9a6a`

本次独立核对了三种已保存来源：

| 来源 | 实际核验范围 |
|---|---|
| `runtime_hia/hard_quality_sidecar_producer_actual_readback_v1r1/actual_originals/ARCHIVE_REPORT.json` | 完整 2,791,885 B 原字重新散列，得到上述 SHA |
| `root_hard_quality_saved_v1r1_execution/metadata/INPUT.json` | 完整 3,335 B，SHA `f32c58120223b12303eb02662fc9e7cbd584d23609534da2274b796ce10a4fc0`；其 report descriptor 与新 binding 相等 |
| `root_shared_W_v1_execution/B_ORIGINAL_FILEINFO_CURRENT.json` | 根保存的实际 H file_info 原封套；report version 为 `2050:9437253:2791885:1798574493690117882:1798574493690117882` |

原 report 仍指向同一个 **93,625,984 B / `4b4ffb6698430e515803b85446cb914610513ecfaed13e55485e78689b4446c1`** 的 B archive，成员数仍为 15,624。报告路径、归档路径和字节数均未改变。本次没有重读 93 MB B archive 或重跑旧完整 B reader；旧 B 的科学准入仍由原实际 reader/root 来源承担。

## 2. 完整源差分，而非只核四行

父 MF 的 271 个 payload 全部仍在。新包有 282 个 payload / 283 个 ZIP 成员；其中 **258 个父文件逐字相同，13 个改变，11 个新增，无删除**。

13 个改变中，12 个完整文件都恰好等于父字节施加两个限定字符串替换后的结果：旧任务 key/root 改为 `…-v1r1`；错误报告摘要移除额外末尾 `43`。第 13 个为 `metadata/AST_DRAFT.json`，只随对应源码摘要和行数重新生成。独立生成的全部 12 文件 unified diff 与 `V1_TO_V1R1_EXACT.patch` 逐字相同。

四个摘要修正位置为：

- `source/ow_baseline.py` 的 `REPORT` 常量；
- `saved/ow_saved_baseline.py` 的 `REPORT` 常量；
- `templates/BINDING.template.json` 的 `B_archive_report.sha256`；
- `templates/EXTERNAL_INPUT_DESCRIPTORS.json` 的同角色 descriptor。

全部 active `source/saved/controls/templates` 中不再含错误的 66 位摘要，也不存在指向旧 W 运行命名空间的遗留 own-key 字面量。历史 provenance 中保留旧错误与旧 key 是明确的失败证据，不是活跃 fallback。

新增 11 件仅是修订说明、差分、元数据对照和失败来源，没有新增可执行 Python。全部 **141 个 Python 文件**均作 AST 解析；父子 **1,070 个函数/类声明 AST 节点（含嵌套声明）**相同。此数量是语法声明节点数量，不是科学操作计数或独立数学证明数量。

## 3. producer 和 consumer 均接回同一真实 B 来源

本轮全文重读了两个 `ow_baseline.load`，并核对 `ow_sources`、`ow_saved_sources`、两个 contract 和 metadata 入口。两份 baseline 函数体原字不变，均继续要求：

1. 原 B 独立 reader/root 的完整固定原件、原 producer/reader job 和 `c6aa` 源身份；
2. 完整 B binding 与原保存 binding 字节相同；
3. 新 binding 中的完整 report 原字严格匹配修正后的 REPORT，archive descriptor 严格匹配原 ARCHIVE；
4. 完整 ZIP 的 namespace、SHA/CRC/EOF、RESULT/BINDING，以及选定 inert 图和原 ACK；
5. 同一实际 after head、同一原 W、18 个节点、72 个 payload 和五个起点词。

因此修复是使正确原件能通过既有精确检查，没有删除字段、截短比较、用前缀匹配或降低完整归档门。producer 与 saved consumer 分别读原字；修正没有把 producer 的摘要自述当成 consumer 的独立依据。

新 own-source MF 由正式 argv 及 binding/root review 传入。`ow_saved_sources` 仍完整核 producer source ZIP、当前安装源、旧 B/58b6/08d/A/replay 来源与前后 source 快照。原数值 PROFILE/schema 保持 v1，独立运行 key/root 改为 v1r1，二者角色清楚。

## 4. 数学、步长、费用、质量门与预算没有变化

本审是相对已存在 `repo_audit/ordinary_hard_J_shared_W_source_peer_v1` 的增量复核。已完整阅读该旧 peer，并用全文件字节相同与声明 AST 对照确认继承范围；没有将本次工作冒作重新证明整个旧数值系统。

下列机制及检查函数保持原字：同一 768×512 F32 W 起点；current 的新 N2 和 J bar；同 origin 两步长 1/512、1/8192；八个 768 维输入共 6,144 词的 1/1024 漂移门；固定已接受 94 类 head；真实 hard codec 的端点评价；完整 paid J 原费用；只按实际 J 词严格改善选择，平局保持既定规则；全部 H 报告，未引入或移除 H floor。失败槽不能删除后冒作完整比较，外部采用仍另列。

科学资源仍为 work/close/absolute/normal = 3600/900/4500/4800 秒，CPU soft/hard 4200/4500，AS 3 GiB、normal memory 4 GiB、单 CPU、nice15、原离线线程环境、64 GiB free-space 门；native session/command/context/VJP 及 3 N2 / 24 Linear / 24 pool / 1 shared-W VJP 上限未变。该修订没有把 desktop 任务改称 Colab/Kaggle 任务，也没有借来源修订扩大资源。

## 5. 全包运输和十份 normal 独立核同

新源码 ZIP 的 283 成员均完整 CRC/EOF、逐成员字节与 MF 核同。运输 gzip **703,184 B**由两片 **614,400 B**和 **88,784 B**拼成，严格 gzip EOF 后逐字恢复原 ZIP。分片符合该原安装器每片 600 KiB 的合同，正式 stdin 与完整 normal 均低于 1 MiB：

| 阶段 | 完整 stdin | 完整 normal |
|---|---:|---:|
| stage0 | 820,098 B | 829,988 B |
| stage1 | 119,278 B | 129,168 B |
| install | 865 B | 10,747 B |

三份 normal 的 `-I -B -u -c` 源码均与新完整 9,283 B installer 原字相同，`stdin` 与对应完整 packet 原字相同；各 packet 绑定同一个新 MF、ZIP、transport 与 root。安装器依旧先核全部字节再创建 source，O_EXCL、只读 mode、完整 readback、stage0 父目录同步和固定关闭时钟都保留。

十份 normal/template 的 operation keys 互异。除三份载荷运输 normal 外，其余七份与旧版严格仅有 key/root 与 MF 替换；原 executable、host、资源、参数结构和所有未来必填 null 未变。完整 32 成员 delivery ZIP 也逐成员核同。45 个已固定 external descriptor 的 SHA 均为 64 位小写十六进制，剩余两个未来角色为 current environment 与 root review，未擅自填充。

## 6. 新 observer、root flags 和实际结果边界

`MAKE_METADATA.producer_draft` 仍从新 root 的 `current_observer_v1` 读取完整环境与成功 receipt，不借用旧 W observer 填新实际。final metadata 仍要求单独 root 审阅、所有精确 flags、输入身份、future actual=null，并保存原 review 字节。九项 producer flags、五项 reader flags 和各自 passed 模板均为 false。

本修订无需增加一个泛化的全局 inventory 强门；既有 source、环境、输入、normal、真实 science 和完整 saved-reader 门仍分别成立。未来某个远端依赖是否存在且保持原字，不由本地来源核验推断。新 current 回归、两个候选的真实结果、reader 完整终态、外部采用均不在本次源码准入中预填。

## 7. 审阅范围与完整交付

全文重新阅读：完整修订 diff、修订说明、原 peer、两个 baseline、两个 contract、source/provider 接线、INSTALL_SOURCE、meta_io、MAKE_METADATA、全部 normals/templates 及失败原封套。全部其余 source/dependency 字节通过完整 MF/ZIP/父子继承检查，但不声称逐个重新数学证明。

`STATIC_VERIFICATION.json` 保存全部 1,333 项元数据关系、所有读取文件 pins、原 report version、正常/失败范围及零项目执行记录。`verify_revision_metadata.py` 可复核这些静态结论；它不是项目 helper 或科学 reader。所有候选源文件保持原字。本报告所有新 producer/reader/runtime/root 批准字段均未写为通过。

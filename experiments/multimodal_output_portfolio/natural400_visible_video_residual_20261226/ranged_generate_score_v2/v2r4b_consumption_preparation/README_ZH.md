# Generation V2 消费 V2r4b 成功结果

## 结论与状态

冻结的 53 个 generation V2 源文件可按现有 ABI 消费未来 V2r4b 的完整成功结果。本包仅准备输入、证据清单与正常执行请求；没有修改这 53 个文件，没有运行模型、生成、解码、评分或打开 private target。V2r4b 的成功只读前缀集成不等于其 103 个新编码阶段已经成功。根已告知 stage441 commit `201f25288362cef2a6ec49e26c77b6c68ea84289` 与唯一实际 job `1a2b4e3cb43-d253-36c8a` 启动，二者已填模板；本次准备尚未独立读取其终态。26 个结果控制文件、完整两流与成功归档仍待实际成功及根验收。

Generation 为 stage440 commit `8fc6244e763113d21e8841114b7e8a694e8d6f90`，子树 `3beb735598892431aa94a64c1d86d8bc93e39985`。源码 MF 为 8,187 B / `b85b417b91cc11a8bf75e0357229fc1d86feb4bb88bee0f94d866872bb908d20`。全部 53 个本地冻结文件已重新核对。V2r4b 的源码 MF 为 8,535 B / `b4891e5ab4fb5e17437c80b4da0097908f69a894b4511614999b72b08fcbd3f1`；模板已填其完整 52 个源成员身份，保留未来成功字段的占位符。SOURCE_PINS.json 给出关键消费源码的完整身份。

## 启动前的实际证据

| 门 | 根必须实际接受的内容 | 冻结消费位置 |
|---|---|---|
| 执行身份 | 真实发布 commit、源码 MF、输入/授权 SHA、同一个 job 在 admission/result/receipt/后验中一致 | range_recovered_encoder.encoder |
| normal | succeeded、整数 exit0；无 timeout/cancel/retry；complete/durable/terminal confirmed | range_stage_common.normal |
| 原两流 | 同 job，offset0/eof；hex、text、next_offset、size、seen/stored 字节数全等；synced，无截断/日志错误 | range_stage_common.normal |
| 归档 | 完整新 ZIP 的实际 bytes/SHA 与 receipt/authority 一致；全成员 SHA/CRC/EOF 对齐；无失败或未封口尾部 | encoder；原 producer/根的完整读回 |
| 源闭包 | 精确 52 名；SOURCE_AFTER 原字相等；vendor30、共享存储5、嵌套清单 ABI 与冻结合同一致 | encoder |
| 当前阶段 | PROCESS/RESULT/RECEIPT 成功且无 pending/finalization error；新34processor/34forward/35pooling全部 returned/recorded/durable | range_recovered_returns.check_returns |
| 旧失败 | 原 FAILED 保持；303帧/212capture/29F32对；第30个 forward 用保存值，只新增 pooling90 | range_recovered_prior；check_returns |
| 完整返回 | 118旧+139新命名返回=257；全部名、帧、序号、producer/job 对齐，另核8个新辅助 capture | check_returns |
| 新耐久边界 | 250captures/105events/355frames；最终 GROUP_CLOSE 完整 ACK；全部连续组覆盖，completed=durable，无 pending/open/poisoned/failed tail | durable_close |
| 存储资格 | 实际 pure10 V2 源/输入/normal/两归档/十报告及五个预期失败严格绑定；normal 两流也校验 | encoder；原 erp_storage_gate |
| 环境/模型 | 固定解释器、39包、10transformers源；15模型资产真实 pre/post 哈希与固定修订一致 | encoder；range_stage_inputs.environment |
| 原64输入 | 固定16行顺序/group/public split/commitment；64公开payload与64F32对按原 bytes/SHA 实际消费 | encoder |
| 原 owner | 原17块825327个F64词与manifest/seal链，使用保存值，不按编辑码重建 | range_stage_inputs.owner |

ACTUAL_CONTROL_PATHS.json 列出当前恢复输出内 26 个必要控制文件的完整绝对路径。每件必须填写完整 bytes/SHA，不能填摘要、片段或重新格式化 JSON 的身份。normal 状态与两流同样绑定原文件。八个 root_success_authority 标志必须依据真实检查置真，不能因 normal exit0 自动满足。

消费范围要保持准确：generation 自行计算旧/新两个整 ZIP 的字节 SHA，检查完整控制/清单/ACK，并校验实际消费的 128 个公开文件；它**不重新展开全部 typed 图、不重新执行全归档成员 CRC**。这些完整读回证据来自实际 producer 与根的独立接受，不得把当前摘要检查记为新完成的全 typed 解码。

## 原输入与返回身份

SELECTED_METADATA 为 8351 B / `7ac4267dbccc592657a3f93e8b77fca90a30f05eae28b03c2713921a160ad76b`；原完整输入为 46136 B / `458e51568187e21431a80aa85bac5b2d2e7e0b10502fabb5754b9bf84b00c374`。

行序为 P25_05、P30_113、P18_08、P31_06、P29_02、P05_08、P35_103、P27_101、P10_03、P19_06、P21_01、P01_103、P20_04、P23_02、P13_05、P24_01。每行四个 `observed/%02d/%d.raw`；对应 `embeddings/%02d_%d.f32` 长6144B，raw/unit 各768个F32词、3072B并各有SHA。实际编码 input SHA 与公开 payload 必须逐项相等。

前29对须等于已保存失败前缀；第30对使用旧 logical call89 的隐藏状态，仅新增 pooling90；随后34个新 forward。当前103阶段只计34processor、34forward、35pooling，旧阶段不加进本次计数；合并后各64。旧第30个 forward 的 hook delta 仍 null；原直接保存 hook 为 vision14/audio7/language29，新实际应为 vision17/audio9/language34。`whole_dataset_hook_counts_fully_observed` 必须保持 false，不能按预期总数补造旧缺口。

原 encoder、V2r3、V2r4 只读失败及 V2r4b 只读成功各自保留，不替代未来新科学成功，也不追改旧失败的 null 计数。

已只读并完整核对根此前接受的 owner 文件：`/home/qian-qi/HeptaRuntimeTasks/ndu-original-d891-owner-export-20261226-v1/OWNER_INPUT_BINDING.desktop.proposed.json`，668B / `e024ccf6436b3a21973fc71860f4302029c27cea085f204053933e40cc4786ad`。本包保存原字并将解析值原样放入 owner 项。其 export manifest 为15475B / `6c4cf0f48331af06daede25104db2a2724051fd6f73ec219b635e15912cf86f1`，owner 为 d891bc…，来源为 e7106124 的 `snapshot_001114_selected_complete_owner_after_cohort_gate`。此次没有重读/重导出参数。

## 目标开放的真实时点

根授权的是一个冻结 `generate_all_then_score` 角色；授权不替代内部条件开门。

1. 公共准入只读 source/normal/public manifests/成员清单/公开编码归档/owner，以及目标文件的身份承诺；不打开 TARGET_RETURN 或目标 payload 正文。
2. 固定三臂先完整生成16×3=48 bundles、192个硬payload；不能得到目标后再补生成或改选择。
3. generation meter 完成，Store.close 完成；完整帧读回核对最终 cohort、调用索引和全部192bytes。实时返回、保全图、导出文件逐字相等后才写 GENERATION_CLOSED.json；此前 target opens=0。
4. 独立 scoring phase 再核 ready 与关闭证明，PrivateOpenGate 才开放固定16个 TARGET_RETURN 与64个目标 payload，共80个路径；每次完整原字先保全，再校验/解析/评分。
5. 开门后不再生成、更新 owner、改臂或选样本。任何失败保留原前缀；H/Hepta兼容路线及同策略廉价直接路线仍仅解析，不声称实际执行 QVI/actor/C0。

对应 range_target_release.prepare_public/release_targets、range_generation_gate.close_readback、run_range_generate_score.main。冻结内部条件通过后即可继续评分，不另造阶段间人工批准或第二个作业；生成封口失败则保持目标关闭。

## 实际请求与剩余风险

外层仍用 `/usr/bin/python3.12 -I -S -B .../execute_range_generate_score.py`，不能换成模型venv；外层按冻结代码派生固定V4环境子进程。原唯一key/output、100%CPU、nice15、normal3GiB/450s保持。child work/CPU300s、outer child wait330s；child AS2GiB，outer 派生后降512MiB。

只填真实成功字段后，完整序列化 INPUT_BINDING.root.json，计算原字SHA，同填实际授权和请求；保存并逐字读回三件，再由根启动唯一请求。去除 tool 请求中的两个模板键 `source_only_template`、`do_not_launch_before_root_publication`。当前 null/占位符/false 是待完成项，不是可运行授权。

不改300/330/450s。已有两个具体工程风险：

* 冻结 generation 的旧 FrameLog.finish 仍每帧 fsync 加完整 frame pread/SHA，没有换为 group-commit。成功路径 generation `1782+54r` 帧、scoring681帧，总 `2463+54r`，0≤r≤16。即便其它成本全为零，300s所允许的平均帧持久化时间也仅121.8–90.2ms；真实准入、生成、导出还会占同预算。这是有条件风险，不是已发生的本次超时；其它作业 group-commit 的成功不能证明此处时限足够。
* 准入的整 ZIP 哈希也在300s内：旧87379299B，未来恢复ZIP上限3GiB；另有全部控制、128个公开文件与原owner读取。新ZIP实际大小及本次I/O延迟尚待成功结果，不能只按生成算术估时。公共控制/输入累计64MiB、单控制最大32MiB等源码限制不放宽。

固定 output192MiB，generation return384MiB，scoring return128MiB；含原单帧跨界及事件reserve后的basis为192+449+193=834MiB；prefix896MiB、archive1GiB、free4GiB。这些是工程上限，不保证时间或体积一定足够。失败按实际计数保留，不自动换key重试。

成功路径 wrapper generation `560+18r`、scoring176、总`736+18r≤1024`；caller captures总`1723+36r`。它们与codec primitive、文件写入、墙时分列。0新foundationforward/物理tick/actor/kernel/C0/参数更新保持。

ABI_CHECKS.json 只证明静态成员、模板字段、源身份与owner元数据兼容，不代替真实producer成功、typed读回、normal完整性、性能或target开门。

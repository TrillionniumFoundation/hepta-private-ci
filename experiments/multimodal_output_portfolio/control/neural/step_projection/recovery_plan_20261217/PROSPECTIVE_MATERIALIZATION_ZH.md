# 原18格投影实验的可恢复制品方案（前瞻审查稿）

状态：PROSPECTIVE_NOT_EXECUTED，v2接口审查修订。本文不提交新实验、不分配资源、不改变任何 Git ref，也不为旧请求伪造 COLLECTED、released 或 missing 状态。配套 expected_inventory.json 给出完整原始文件名单和源码身份。本稿只设计传输、收集和准入；实施源码及工程故障门槛仍须单独冻结。

## 1. 现有事实与结论边界

原科学请求为 ndu-generator-step-projection-20261215-v1；原传输请求为 ndu-generator-step-projection-20261216-attempt2。原 adapter job 为 b41fd542-fcf8-4e60-9016-5abd8bfecb11，provider key 为 hc-5b425d9f20ec0bd2f159f70d0159a5b0345504ea。旧 wrapper 的 16,229 字节和 SHA256 6b09ad437608897f05be1b18be7b21bfbcdaf951285deea862603ee66cab7866 保持历史身份。[S1][S4]

父任务已实际观察独立缓存核验 job 1a284c9b509-774e-2882：只有 stdout 444 字节和空 stderr，19 个科学载体均缺失，integrity_complete=false。原 provider manifest、terminal、execute 三锚已留存；这与“科学文件已在本地验证”不同。此处引用父任务提供的原收据事实，不制造新的原件哈希。[S4]

正常 manager reconcile 的原 job 1a284cf8ba4-774e-28be 返回 FIXED_RUNTIME_NOT_FOUND。当前安装源码的 _assignment 在 endpoint 匹配数不等于1时统一抛该错误，因此尚不能仅凭这一个错误区分“0个”与“重复匹配”。准确状态是：原 runtime 目前不能被该接口唯一定位，原科学数据未回收；不能推论原训练失败、原云端字节从未生成或已经确定销毁。[S5]

新的受控执行只能被记为同一预声明队列的“替代制品生成尝试”。旧尝试的计算、失败收集、未释放资源和原件仍留在总账。相同3个seed再运行不会变成额外3个独立重复；不得把两个尝试拼为6个seed。

## 2. 不变的科学对象

固定 commit 0258ddd19087b9b55c33b6df80abd253eb3ccf2c，8个 execution roles 及 source_manifest 的 SHA/bytes 原样保留。base input 仍是原始 result、manifest 和6个 checkpoint；禁止改用后来的 generator-repair 权重。配套 inventory 精确列出8个角色及 base manifest/result 身份。原 c.contract() 的源码推导 canonical JSON 为1565字节，SHA256 8ba3afe92ffc63742d0d143ebf374af19f4a49a49aab13cffe08eccdc7937c9f；保留 Python 的1.0和1e-08表示，另附 derivation，正式准入须由固定纯contract模块再次核对。[S1][S2]

- 队列固定为 seed 11/23/37 × hepta/ordinary × native/factor/factor_projected，共18格。
- 每格20 epochs、每epoch16个256样本batch；计划320次实际更新、640次影子 AdamW 更新。
- 选择候选仍为 epoch 0/5/10/15/20，按 select native U 最大、完全相等时最早epoch；所有18格训练与选择完成并冻结后，才构造/评价 IID 和已声明的 known-support OOD。
- 所有训练、select、IID、OOD、辅助头、shuffle 的 seed、数据量、损失、AdamW/clip/投影参数、有限步诊断位置均保持原协议。
- selected-epoch 是原主结果。不能改成统一epoch20；只有原输出实际含epoch20 heldout时才有该敏感性结果，缺少额外最终epoch评价不推翻原协议。
- 同源 T4/F32/TF32-off、deterministic、1线程及 preflight 保留；科学 source cap 480秒、provider执行上限600秒保持。
- 仍报告全部18格、3个配对seed和原始对照，不删不利格，不选择新的最佳seed或指标。[S2][S3]

记录实际 Python/Torch/CUDA/cuDNN、设备及精度配置。冻结协议未锁所有软件版本；旧完整result未取得时，不能宣称新环境与旧执行逐位一致，也不能因同seed便宣称结果必然相同。

新传输 wrapper 必须有自己的源码SHA及 parent lineage；绝不能继续声称它是旧6b09…字节。科学 REQUEST 常量保持原值；新的传输请求仅在旧生命周期合法结案、provider准入和新plan复核后确定，本文不预分配新ID。

## 3. 529MB 的已知构成与未知部分

旧外层 manifest 确认21个provider文件合计529,038,644字节，其中17个ZIP合528,430,302字节、transport index 603,206字节、delivery 4,692字节，余下是444字节stdout和空stderr。19个数据载体合529,038,200字节。旧ZIP用 ZIP_STORED，内部NPZ本身已压缩。[S1][S4]

实际 transport index 尚未取回，所以逐内部文件、JSON/NPZ/PT的实际压缩字节分配未知。不能凭“有checkpoint”就把529MB大部分归到权重。下面仅是根据冻结writer的shape/dtype推导的数值载荷，不含NPY头、ZIP头、压缩、JSON或PT；不是已回收的测量。

| 数值数组类别 | 文件数 | 源码推导的未压缩字节 |
| --- | ---: | ---: |
| 所有选择候选 | 18 | 201,093,120 |
| selected IID/OOD | 36 | 80,437,248 |
| 原始baseline IID/OOD | 12 | 25,829,376 |
| train/select/test/OOD数据 | 4 | 12,099,584 |
| shuffle | 1 | 1,966,080 |
| templates | 1 | 56,832 |
| paired deltas | 1 | 6,488,064 |
| 有限步raw | 18 | 90,316,800 |
| 有限步decoded | 18 | 114,831,360 |

前73个primary NPZ共327,970,304字节；全部109个NPZ共533,118,464字节。故“只拿JSON和NPZ”依然是大制品任务。保留semantic_scores等冗余数组；传输优化不能静默删掉原协议证据。[S2][S3]

## 4. 四层验收，不能互相冒充

| 层次 | 原科学文件数 | 可声称的完成范围 | 仍不能声称 |
| --- | ---: | --- | --- |
| core | 4 | 收到原result、manifest、selection freeze、preflight；可读reported numbers | 独立复算质量/机制 |
| primary | 95 | 4 core +6共享NPZ +67选择/heldout/baseline/paired NPZ +18训练JSON；可独立重算选择、输出指标和账本 | 原完整证据、优化器向量重放 |
| finite | 131 | 再加36 finite raw/decoded；可重算这些前后输出/回退统计 | 缺36 PT时不能重放AdamW候选/实际参数步 |
| full science | 167 | 原167科学文件均按原manifest验收；连同14源码/日志/来源文件期望重构181文件 | 收到PT不等于已经安全加载并独立向量重放 |

原 science inner manifest 应有166条（不含自身）；所有计数均是完整writer的期望值，不是当前收到数量。result.complete 保持其原字节和原科学语义；下载状态必须在独立 receipt 中表达。primary_arrays_received、independent_metrics_verified、finite_diagnostics_verified、full_scientific_evidence_received、router_collection_verified、runtime_release_verified 分别记录。[S2][S3][S4]

现有 NumPy 审计器可重用其固定选择/指标/NPY安全检查；它按全量目录运行的入口不能被95个文件伪装满足。若新增分层入口，应固定新版本、报告缺失项并保留旧完整入口。PT只哈希阶段不反序列化pickle，也不把JSON中的projection描述视为实际向量恒等式验证。

## 5. 推荐的传输改造候选

采用“4个原字节小文件先收 + 原全部文件仍在lossless分块包中”的冗余方案。保留旧 multipart index 的每file/chunk/offset/SHA结构，避免用删文件或重新编码科学数组换体积。4个小文件重复一次只为在大文件失败前保存可审读记录；它们收到不等于完整科学通过。

| 字典序优先名 | 精确复制的原文件 |
| --- | --- |
| 00_result.json | outputs/step_projection/result.json |
| 01_science_manifest.json | outputs/step_projection/artifact-manifest.json |
| 02_selection_freeze.json | outputs/step_projection/selection_freeze.json |
| 03_engineering_preflight.json | outputs/step_projection/engineering_preflight.json |

随后是04_transport_index.json、05_delivery.json和10_part_00.zip…10_part_23.zip。共30个声明数据文件；Kaggle若需完整provider output manifest，则另加artifact-manifest.json，共31，仍在已审router最多32个声明文件以内。实际安装router ABI必须重新核对，不能把公开版本当成当前安装版本。[S6][S7]

前瞻运输预算：24个固定ZIP，256KiB chunks、ZIP_STORED；每ZIP严格小于22MiB，payload上限22MiB−64KiB。4个direct core合计最多4MiB，index最多1MiB，delivery最多64KiB，额外Kaggle provider manifest最多64KiB，wrapper stdout/stderr各最多256KiB。全部provider输出（包括重复字节及logs）合计仍不超过512MiB；到限明确失败并保留已存在部分，不自动加预算或丢原文件。

总cap必须在装包前落实：先计已冻结core alias及已关闭logs的实际字节，对尚未发布的index、delivery、可选Kaggle manifest和外层stdout/stderr预留上述上限，并给ZIP local/central-directory结构预留预算，剩余才可分配给chunk payload。每个part写前检查剩余额度，最终再按所有实际输出重算总额。24×22MiB只是容器容量，绝不是获准总量；不能先把所有parts装满再发现metadata无空间。原总量离512MiB仅余7,832,268字节，不承诺新字节必定相同。

24份容量允许在原512MiB总预算下更小的单文件；它不保证下载变快，也不解决auth/配额/生命周期问题。不得通过“数据实际太大”在运行后重新选文件。空余parts可为有效空ZIP，不假装其中含科学结果。

内部顺序固定为metadata/provenance和primary95，再finite36，最后weights/witness36；同层按固定文件名排序，不依据结果质量。4个alias须与原文件逐字节一致，并在delivery和原inner manifest链上核验。原文件不存在时须以独立transport缺失记录表达；不伪造原result或把缺失JSON改成科学complete。实现时应明确provider如何收取失败的部分输出，先用stub验证。

wrapper在科学准备前就初始化固定全部声明路径：可用空ZIP与明确schema的transport-missing JSON，不写伪造科学result。原adapter在source exit0且缺任一声明artifact时，会在ledger reconcile/cache之前拒绝successful_manifest_incomplete；所以“只留下4个文件”本身不足以保证正常缓存。runner结束后立即用存在的原字节替换4个core，再做完整archive；任何缺科学原件、partial、archive失败或预算失败都保留typed missing/partial并以非0结束，所有可用原件不改写。空ZIP/缺失标记的存在不构成科学成功。[S6]固定stdout摘要可复制所有18格的selected epoch、候选utility、两个heldout的所有预声明指标、更新数与成本，而不再NN forward、不改选模、不选择性输出。摘要仅是冗余reported evidence，不能替代原数组。

新source、完整artifact合同、分层reader、full reader及mock故障tests必须一起冻结；旧6b09 wrapper及v3/provider-cache审计器保持不动。新reader重用已审纯chunk核，但用新source pin、part名单及alias绑定；不接受伪造router receipt。

## 6. 收集应是同一受控工作的一部分

### Colab：连续收集，不等待另一次聊天再启动

已精确匹配原安装身份的adapter在status刷新后逐artifact缓存；提交ledger和manifest采用排序，所以真实顺序是文件名字典序。改变命令行 --artifact 排列不足以改变收集优先级。当前run/status/fetch都可能先 eager refresh 全部缺失文件；fetch并不是便宜的单文件绕行入口。[S6]

原公开router observe默认90秒，execute外层和collect外层更长并不会改变这个内部调用。新正常收集协调器必须使用已支持的原账户、原provision key、原job的直接status路径和明确收集deadline（前瞻上限1800秒）。CAS填充后先做下述独立验收，再调用正常router collect。确认当前安装帮助及合法资源字段后才冻结具体命令；不能只把外层sleep改长。[S6][S7]

监督者唯一一次execute后立即接管同一job的terminal/outputs，整个收集不靠用户再次发消息，不建每小时定时任务。只允许一个cache writer；长调用是durable/native job，聊天只做≤60秒的状态观察。中断后仅恢复同一job/status/collect，不能重新execute或另建ID。

严格顺序是：唯一正常status回收CAS → 保存真实execute/terminal/provider-manifest三锚 → 用新source pin的provider-cache reader完整重构及分层验收 → 完成科学审阅或明确缺失/失败记录 → 再调用正常router collect。已审public router的collect在外层SHA验证后会自行manage release再finish_collection，没有等待独立科学审计的hook；绝不能把它当成download-only入口。若更改接口，应先正式版本化两阶段collect，不能绕过现dispatcher。[S7]

先收core/index并逐项验证，再读完整manifest并持续收其余文件。只有全部要求的原始字节已持久保存、实际SHA和目录完整性已独立验收，且科学审阅的正负或失败结论已明确记账后，才允许自动release型collect；这不要求质量结果必须变好。若科学本身partial，须先保存其全部可用原件和准确partial receipt，再按已批准失败收尾合同释放，不能伪造full167状态。scientific process停止、provider terminal和runtime释放是不同事实。不得用虚构忙循环/keepalive维持runtime，也不能承诺provider一定不回收空闲VM。

收集前必须重新确认正常同账户认证、TMPDIR、原CAS目录所在文件系统、当前quota/写上限。历史32MiB成功probe只证明当时临时路径能写32MiB。建议声明至少3GiB可用空间，并核实际用户/项目quota；CAS、router outputs和解包副本可能共占约3倍原载体。若系统不能报告quota，单个小写测不能被写成“已保证500MB可收”；需合法、任务专属的容量准入或选择更可靠的正常输出存储。

### Kaggle：优先评估固定版本输出，但不假设现成可执行

已审公共Kaggle适配器在 COMPLETE 后以原notebook ID/ref/version验证source/private identity并取provider输出；固定版本对象不要求继续通过原VM的Jupyter去取文件。这是优于纯临时runtime目录的结构，但不是保存期限/SLA保证，且当前Kaggle账户、GPU配额、实际T4、安装版本和输入准入均未验证。[S8]

public artifacts()先下载完整manifest，核每个HTTP长度与SHA，全部完成后原子发布；任何下载失败在finally删除临时stage。因此现实现没有逐文件partial续收，resume也只恢复原提交身份。失败后只能对同一个固定版本做正常重新下载，不能为了下载失败另跑训练。已发布receipt可正常重用并复核。[S8]

当前所审public router的Kaggle submit不带 --internet，旧wrapper又以GitHub URL取输入；用户仓库为private，不能假设匿名raw URL能取得这些字节，也不能把仓库token写进payload。新notebook/source始终private，先核当前受支持的私有input/version挂载，将17个准备输入固定为原始bytes/SHA；需要网络的路径也只能走正常受支持准入。600秒预算不能偷换为不确定依赖下载。这里不读取凭证、不分配资源、不下载新模型。

若采用Kaggle，完成准入先确认同一private source/notebook/version及provider完整输出manifest确实持久化了全部167科学文件对应字节，再依声明时间/容量下载并运行科学reader；未证明provider完整保存时不称可恢复成功。输出目录只放冻结的30个exports与一个完整provider manifest，input、科学raw scratch留在非输出目录，避免自动上传raw+archives双份。provider manifest须用新的provider request ID且覆盖全部固定版本输出；旧科学REQUEST另存来源。实际GPU仍须通过原T4 preflight。双T4套餐即使只用一块，也分别报告分配资源和实际使用，不能冒充原单卡成本。

两provider都优先使用HeptaRuntime正常入口。最终provider选择在前置准入证据齐全后记录一次；一个provider结果未知时不能转另一个provider重复跑同一科学任务。

## 7. 旧请求生命周期的真实缺口

当前安装manager（64,212字节/SHA02d144…）的普通bound reconcile先调_assignment；release在release_submit_attempts=0时也先调_assignment。只有原phase已经是release_unknown/released，才按endpoint缺席收敛为released。直接盲release不能修复当前不能唯一定位的问题。[S5]

reconcile-unstarted-absent首先限定stale_bound.KEYS并验证原unstarted合同。原attempt2已有kernel_submit=1，绝不能调用这条特殊通道，不能改allowlist、journal、phase、数据库lease或伪造“没有执行”。

根任务下一步正常inventory须分清0/1/多匹配，并保留完整受支持的原身份/终态/资源观察。若1个且身份一致，继续同job正常收集/释放；若多匹配，保持ambiguous；若权威缺席但当前manager没有已执行任务的终态结案入口，则明确是runtime lifecycle实现缺口，而不是用新ID绕过。

可能的正常产品修复是独立、通用、版本化的terminal-absent reconciliation：须核原owned record、原source/profile/jobs ledger、原终态、没有活跃或未知dispatch、完整且fresh的同账户absence、固定锁和同一不可重放身份；结案应表达“provider已不再提供原runtime/字节未收”，不能称“我们已发送release”或COLLECTED。本文没有实现或部署此能力，原收据不改写。根任务须先取得合法结案路径或明确可审的资源解决状态，再决定任何新的科学尝试。

## 8. Priority writer 的接口边界

建议新模块仅处理本地字节，不包含Torch import、下载、provider submit或科学runner重试。函数接口及错误条件如下；这是设计接口，不是已实现或已执行代码。

- prepare_exports(export_dir, frozen_transport_contract)：create-only专属目录，在科学准备前初始化固定30个数据路径；缺原JSON的占位必须使用明确transport-missing schema，不能伪造原科学JSON。有效空ZIP只表示没有数据，任何partial或缺失导致非0结束并记complete=false。
- publish_core(task_root, export_dir, frozen_science_identity)：按上述4个映射复制存在的原字节，核原inner manifest和source/contract身份；不存在者保留独立missing记录。无pickling、数组转换、统计选择。
- pack_priority(task_root, export_dir, frozen_science_identity, monotonic_deadline)：只读普通文件，拒绝越界路径/symlink/重复路径；按固定分层和chunk尺寸写包。每个完整part做SHA和create-only发布；以同一次读入字节计算hash和解析metadata，最后复核原文件身份。超时/超限时留下已完成部分与真实缺失清单，不能把不完整chunk称为完整文件。
- finalize_delivery(export_dir, context)：记录新wrapper SHA、原科学/request/base身份、parent attempt/receipt引用、完整或partial、实际每file/part/总bytes及分阶段时间；装包前先预留全部metadata/log/Kagglemanifest和ZIP结构预算，完成后重核所有输出总cap，包括alias和logs。原result.complete从不重写。
- verify_tier(provider_anchor, export_dir, target_tier, output_dir)：先验证真实原始provider receipt/manifest锚，再检查alias、index、每chunk和完整文件覆盖，输出独立层次状态；缺文件不制造router COLLECTED。full分支仍要求全部原科学/来源文件。

当前reader中已审的路径安全、NPY header、同次hash/parse、末尾复hash和无pickle机制可复用；传输格式变化和partial允许范围必须在新版本中显式审核。工程fixture只造有限小字节和伪造的测试manifest，不调用科学模型，并明确不是真provider证据。

## 9. 一次执行前的可审验收清单

1. 原18格source/base/selection合同保持精确身份；新的传输scope单列，未读取旧heldout质量而改变设计。
2. 原请求生命周期合法解决；所有unknown仍留档；不给未解决ownership换ID。
3. 新wrapper/reader/manifest已独立静审。工程stub覆盖缺core、partial ZIP、最后chunk错、alias错、超限、metadata TOCTOU、杀掉收集器后同identity恢复、未全收不release；不在这些工程tests中执行science。
4. provider readiness及真实T4输入路径受支持，安装依赖/网络准备不偷占或改写原科学预算。
5. 实际所有输出按原raw manifest核验；partial状态及每层验收分别持久化，失败也保存原始log/receipt。
6. 唯一execute由durable监督者衔接收集和正常release；不重复提交、不因队列或下载慢换provider。
7. 报告全18格和3seed配对、全部预声明质量/成本；同cohort重做不被当成新独立科学重复。

此项只闭合合成四输出机制实验的证据交付，不证明自然文字/音频/图片/视频生成质量、真实全模态backbone训练或总体NDU最优性。自然MUNI任务和旧18格采用各自冻结协议，不能互相代替。

## 来源身份

- [S1] [原冻结wrapper](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/ed4c9449d72a32ff900ccb6124f01306461329f0)，source_manifest blob 748f3f661c36263132bfc49b665820759b04ae54。
- [S2] [原科学protocol](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/a5a71fe604d19680fdabeb1573f50e167a059ec0)；runner blob9002f5e822f51b359392649a680084c98b699365；train blob9ace4ae38b3af878c8a728b0f091cae82ac38d41；contract blob8345fc1ca53f24d7ab82bef4c4d2b79130e7dfc1。
- [S3] [原helper](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/aed1e8c4103917bb2fa70508e1c74ba8096cd305)；原独立source-only inventory blob39eae41709e6e283a2ff4f976325ba3707d7cd16。
- [S4] [实际provider manifest](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/d4b1802818d984bf5ee2b46fbc8a1affebb7fef8)；terminal blob1ecc21f892958f10da293e6e1b94dbbb9a1f0329；原独立negative cache report blob3b702809ef71041aaf00c519a8f6fcab8aead24a。最新两个native job观察由父任务提供，原件待父任务归档，不杜撰其SHA。
- [S5] [当前安装manager完整源码](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/2e489ecbdd56f766428ce19568033b1697b5406a)；64,212B，SHA25602d1441298864825d8cba9250393e8be90242a70667fbe334b66cddbc72640a6；help blob16a31229548a4a7b8e672079efa99ebc84576f6e。
- [S6] [匹配原安装的Colab adapter](https://api.github.com/repos/TrillionniumFoundation/hepta-runtime/git/blobs/cecd2673c5976f816f334afce68f6f603a80bd19)；48,719B，SHA256df65c50a3e34100c4b24225c2687c656a953ff2752da5a1cf4de3508e93d2a2e。当前public remote_runner与原安装的hash不同，不混称同版本。
- [S7] [公共router](https://api.github.com/repos/TrillionniumFoundation/hepta-runtime/git/blobs/1a24cf0895ec7a6efec9d68618af33ca0f9d88b2)，来自8d2cb6168d03ab03a3a0fc525342efef29c478e8；其安装身份尚未核，具体ABI须以当前受支持入口为准。
- [S8] [公共Kaggle jobs](https://api.github.com/repos/TrillionniumFoundation/hepta-runtime/git/blobs/f72ccdd21fc6d64acfbb59b1f81fab775f38dfcf)，57,631B，SHA25644405daa976f741639ca9596ced1e131263e17e90b71b81010b4947c60a4a337；README4e6860df2a5a45ddb0462d1def8b0ef2c9137e3f；transport4679a262937dd59dc66e5da646101a9c0a65f868；同public commit，未声称已安装或当前可用。

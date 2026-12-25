# Pure-interior 实际 stdlib 字值来源到物理端点：限定接线独审

## 当前结论

旧 endpoint_admission_review_v1 尚不能直接消费已完成的 stdlib 字值结果。发现两组确定的来源接线不兼容，均已同步 Root 与作者：准入核本身仍绑定旧 word 身份；外层 prerequisites 仍绑定更早的 robust-word 实际阶段并与旧资格共用 manifest 表。
这些是新结果接入前需要显式修订的门，不是把任何已运行失败改成成功的依据。旧候选明确 execution_ready=false，原件保持不动。本审没有运行其任何代码。
原 96 参数字应用、精确 p/4、原五门、24 槽 k-major/首过、失败停止及父端完整复核在已读继承源码中保持；没有发现这部分另一个确定数学或调度阻断。新的物理 runtime epoch 和最终装配尚未冻结，本报告不宣布整套可执行。

## 实际读取与复用证据

候选根 /home/qian-qi/.cache/ndu-e96-pure-interior-source-282018167c22-v1/endpoint_admission_review_v1。
SOURCE_MANIFEST.json：1,059 B / 24700747d29ce93469b77f22732e5f02837dc5b36efb24f55d0fe827aad5359f；七件 41,645 B。
e96_endpoint_inputs.py：21,733 B / e3dd1341ffd3c02ecaabbd62587c73da63e1862ab8b9079452e7fccc481c8856；ADMISSION_DELTA.patch 的 10 hunks、62 增/28 删从固定父源精确重构整文件。
父冻结根 /home/qian-qi/.cache/ndu-e96-robust-endpoint-runtime-282018167c22-v2/frozen_v1；SOURCE_FREEZE.json 为 21,551 B / f9baab2837d3ae193e2c28f5116bc35c54bf7f056c1f2d736114a4843c6776ed。
本轮全文取得七件候选及 22 件相邻源码/清单，共 29 件 250,701 B。首末完整文本、版本、长度、SHA256、EOF 全同；全部已读父模块的 pin 与父 SOURCE_FREEZE 相符，完整清单在 READ_IDENTITIES.json。
新实际结果复用前轮已封独审：/home/qian-qi/.cache/ndu-e96-pure-interior-independent-review-282018167c22-v1/stdlib_word_actual_v1/REVIEW_ZH.md，11,539 B / c4114652edf86e5af17bb052a7703d99de734992ad034e13102d0546b6c46eac。该轮实际读取范围为 40/66 输出，加三 ORIGINAL_WORDS 与字段源；没有独立重读 24 大 form 或两个 gzip。Root 另负责完整 66 件归档。
本轮不重复大 form/数组，也不以本轮静审冒称新执行。没有 H、安装、模型、AD、LP、NPZ、exp/log、import、AST、parser、SMT、Git 或作者文件修改。

## 必修接线一：准入核的显式 stdlib 身份

下表都是实际保存值；后继应精确替换来源身份，不能允许新旧任意二选一，也不能把未知值置零。

| 门 | 旧候选固定值 | 已完成实际值 |
|---|---|---|
| WORD_ROOT | ndu-e96-pure-interior-word-result-282018167c22-v1 | ndu-e96-pure-interior-stdlib-word-result-282018167c22-v1 |
| WORD_SOURCE | 2,975 B / dbe6a4ab…a30bf | 2,207 B / a369067f7f610db0bb1b61c3d5d9f1e93fb459beb5554cbc61b6ade2a92984ee |
| MANIFEST schema | hepta.e96.pure-interior.word-files.v1 | hepta.e96.pure-interior.stdlib-word-files.v1 |
| RESULT schema | hepta.e96.pure-interior.word-direct-result.v1 | hepta.e96.pure-interior.stdlib-word-direct-result.v1 |
| AUTH schema | hepta.e96.pure-interior.word-authorization.v1 | hepta.e96.pure-interior.stdlib-word-authorization.v1 |
| AUTH key | ndu-e96-pure-interior-word-actual-282018167c22-v1 | ndu-e96-pure-interior-stdlib-word-actual-282018167c22-v1 |
| AUTH entry publication | 新结果不可沿用旧 entry | 5ce481e112538616f902918f9b67fbc2bdc95f70，manifest SHA 为 a369067f…84ee |

实际结果根为 /home/qian-qi/.cache/ndu-e96-pure-interior-stdlib-word-result-282018167c22-v1。
RESULT.json：883,879 B / c05a5a07d44b3a359b715b3e67e9d1a6d2df27b2cc28d95ce463157f0ec99d22。
MANIFEST.json：7,513 B / 917f072ee9535c90b90438bdaf08c4abc7a3e3b9f6197eef37dc9ebf8abea0f7，列 65 成员，加自身共 66。
Root 给出的实际 H 为 1a2a9ce605a-d253-20178，digest d6b59ac160ba2333af52f7194dfe1f2ff87839714f15e3784634ff355d85574d，exit0、complete/durable/terminal_confirmed 与双 EOF 均真。本审没有重新轮询该 job。
PURE_SOURCE 709 B / 4183c5ed…88d8、WORD_STAGE_INPUTS 8,917 B / c567899f…4c77、E96_MANIFEST 3,332 B / 604c3212…42ab 保持原来源；不得为了接新 runtime 改原 I、STEP600、目标或 512 输入顺序。
实际 SOURCE_BEFORE/AFTER 完整相同；RUNTIME_BEFORE/AFTER 文件也完整相同。stdlib audit 的实际导入模块集合与 maps 观察是另列状态，不应把其前后模块集合强行说成完全相同或删掉记录。
新 stdlib runtime profile 是 27,507 B / 990268d3a715d13303127cdc29367a21e3afb6831ece3e76ae5635d16defd50e，明确不声称旧 venv/NumPy 身份；它不能充当物理 Torch runtime 恢复证明。

## 必修接线二：科学前的 prerequisites

execution/gate.py 的 snapshot 在真实模型前调用 e96_prerequisites.check。原 e96_prerequisites.py 为 11,231 B / 77add6ea6b8b5babd1870c6f4d3a8adfd728ad55292adeef42ca49199c033a6f。
其 actual_words 分支仍要求 hepta.robust-vertex.word-direct-result.v1、hepta.robust-vertex.word-files.v1、62 个 manifest 成员和 54 API，并返回 full_63_file 的描述。新阶段实际是 pure-interior.stdlib schemas、65 成员和 57 API。只修 source/e96_endpoint_inputs.py 会继续在该外门误拒。
PREREQUISITE_POLICY.json：9,441 B / b834856f5e1a09a62ab7d47318ed73a2e963dd2b01948524af8548079d6d7888。它的 word_program_manifests 含旧 source_manifest=2,153 B / 5419f67b…7809，且同一表被 word12 资格与 actual_words 共用。
因此必须把实际 stdlib 阶段的 manifests/来源表与旧 word12 资格的 manifests 分开消费；不能直接把共享 source_manifest 改成 a369067f，否则旧真实资格会被误拒。旧资格 schema、12 outcomes/19 APIs、原 H 和结果保持原范围。
新 actual_words 部分应绑定 Root 提供的实际 H、RESULT、MANIFEST、entry publication、三份新 alpha0 check 与完整 57 API；不得把原 word12 资格或三点正参考直接改称端点通过。
旧 actual_words policy 仍指向 robust-word 原 H1a2a91aa0ef 与旧结果；这些是历史来源，不能仅换外层 label 后当新阶段。新 ACTUAL_PREREQUISITES、PREREQUISITE_POLICY 和数据计划须由作者按实际新 pin 固定。

## 完整 witness、form/check 和原模型字节

准入核保留 66 个完整新字值输出与七个原 STEP600/21-role 来源，共 73 件。两 gzip 只完整 byte/SHA 核验，不在这里解压或重算 API。
api() 对每个固定 label 要求唯一 role、attempted/returned/saved、输出文件名与完整 identity、保存 observation 与 RESULT 中完整 observation 相同；不是只消费 compact passed。
57 APIs 的完整结构为 3 次独立 pure-interior check、6 次矩阵准备、24 form、24 check。三新 witness 要求 alpha=0、单次全 2,048 行检查、未用 primary、未复制旧 mixed gap、无最优性宣称，并逐字对回原 I pin。
每个 slot 的完整 96 维 direction 对应本 seed witness.point；form/check 的来源 identity、seed/k、状态、完整 1,536 hard+512 root bounds、actual_steps 与原 64+32 words 全部保留。拒绝和未决状态仍是合法保存结果，未默认全部参考合格。
两原参数角色依次为 image_refiner__2__bias64 和 image_refiner__0__bias32；从三个 ORIGINAL_WORDS 到 E96_RESERVATION 的 STEP600/21 roles，再到实际 loaded model 的相同 bytes 与十个训练输入闭合。全部 512 IDs 在 child 对回真实训练数组，父端另核完整 ID 字节 SHA。
E96BiasEdit 核有限 canonical binary64 candidate、两块 SHA、原字完全相同与全部其余 19 roles 固定；每次实际 copy、最后恢复、observer 与无梯度状态都保留。复制失败会 poison 后续 candidate，不声称原子事务。
本轮复用了前轮三大 check 和 24 小 check的实际独审结论，不声称重新计算 96 字形成或 2,048 行，也不把未读的大 form 伪列成本轮全读。

## 精确 p/4、五门与首过顺序

child e96_staged_decision.assess 与 parent e96_saved_reference.slope 均读取完整 root_reference_prediction，要求 p>0，以 Fraction 精确计算 p/4，并和保存 armijo_reference_threshold 相等。
read_record(...,32768) 和其 Work 原 32,768 位帽连通；不是先放大 parser 帽再落到旧 16,384 位门。没有转换成 float 或用理想方向替代实际保存字值的 prediction。
原五门仍为 root_net_CE_strict_increase、mean_quality_nondecrease、mean_pixel_error_nonincrease、actual_reference_Armijo_quarter、mean_path_MAC_nonincrease。父端以保存 gain 下端/2^160 与精确 p/4 对照。
三 cheap 门必须覆盖完整 512 行；cheap 拒绝时 CE/Armijo 是 None/not_evaluated，不能算 false 的已评 CE，更不能接受。全五门接受只在完整 CE、恢复与证据关闭后成立。
Search 固定 k=0…7 外层、seed 顺序内层，24 槽全部预列；参考拒绝/未决保留各自状态。每 seed 首个五门通过才 selected，后继 not_run_after_first_accept；异常使 search incomplete，已有选择仍 provisional，禁止恢复继续。
parent e96_saved_control 独立重建同一顺序、origin/hit、reservation、全部 SEARCH_EVENTS、槽状态及选点，并拒绝任何首过后的额外 trial。
父端逐行核全部 cheap 值/负项、完整数组及物理 role、CE payload join、原 outward root 聚合和 five-gate conjunction；没有沿用旧候选收益或删去负项。
固定 epsilon=1/512 出现在参考问题与 slot 来源，仍不能把 2,048 行正参考或均匀实际五门通过等同于实际 epsilon 鲁棒通过；相应保存值后处理和真实边界必须继续独立报告。

## 来源读取预算与运行库后继

从已保存 MF 求和：66 字值原件 15,976,958 B，七旧来源 27,815 B，73 件单遍 16,004,773 B，两遍 32,009,546 B。此处仅对清单整数求和，没有新的科学计算或原件解压。
两份冻结 plan 各首末再读，正常 73×2+4=150 次；即按 ROBUST_WORD_INPUTS 的 131,072 B 帽和 WORD_STAGE_INPUTS 实际 8,917 B 计，两遍数据加两 plan不超过 32,289,524 B，仍低于当前 42 MiB。20 MiB 单遍、256 calls、8 MiB 单文档帽无需因此放宽。
上述计划尚待作者写成新实际 73-pin data plan；本审没有伪造未来 SOURCE_FREEZE、publication 或 metadata/端点 H。
旧 prepare_identity.py 通过 gate.runtime_check 直接进入 recovered_runtime.py；该 gate 精确绑定旧 venv 路径、14 项原 runtime、旧 libc10 恢复 inode/metadata/H。新离线安装不能只改启动解释器或伪装旧恢复 inode。
运行库后继必须显式绑定其实际安装/恢复结果、新路径/文件身份/epoch，并让 metadata→prelaunch→child→parent 使用同一新门；旧 runtime、旧 libc10 证据和旧失败保持。未审新冻结实现之前，不将其写为通过。
原 state_check 还要求新资格结果 source_files 与最终 SOURCE_FREEZE 完整相同。旧十项资格不能冒新 freeze 通过；同样，metadata 的最终文件数 110 是旧树硬门，后继若实际新增文件应按真实清单准确更新，不能为凑数删文件。
原科学资源值由父冻结给出：3,000 s/2 GiB/CPU200/4 GiB 输出、start_free 6 GiB/keep_free 256 MiB；本审没有授权改变它们或派发模型。
下一步仅审作者冻结的新离线安装与 epoch 接线；当前源/旧结果不动，不另写并行实现。

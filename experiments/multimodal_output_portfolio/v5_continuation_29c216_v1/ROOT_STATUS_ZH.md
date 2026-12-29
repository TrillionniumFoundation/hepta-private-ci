# V39：V5 真实前向、完整归档准入及同点 NDU 启动

本次在 V38 `c4c8e7729b88250896df007eee3fa6f25fec9c32` 上追加已完成工作和实际执行原件。研究主线仍是 encoder 初始状态 → 同一多输出生成图 → 全局 NDU J 与四个模态质量列 → 共享参数更新 → 新生成图上的真实端点检验。这里记录本阶段事实，后续同点、十 R 和参数更新结果另外追加。

## 已完成的实际进展

| 环节 | 实际结果 | 原件位置 |
|---|---|---|
| V5 F02 | `1a2bcf07dfa-49c7-928a`，exit0/full/durable，373.73659485401004 s | `actual/F_pair/` |
| V5 F03 | `1a2bcf091c1-49c7-9290`，exit0/full/durable，368.95458001599764 s | `actual/F_pair/` |
| F02 完整外档准入 | `1a2bd026ff7-49c7-961e`，69 成员全 CRC/SHA/EOF，0.3995743319974281 s，0 新科学调用 | `actual/F_pair/02/ADMIT_RESULT.original.json` |
| F03 完整外档准入 | `1a2bd02917a-49c7-9620`，69 成员全 CRC/SHA/EOF，0.8383035339938942 s，0 新科学调用 | `actual/F_pair/03/ADMIT_RESULT.original.json` |
| ten-R 源物化 | `1a2bd036e14-49c7-965e`，39 文件/16 AST，前后字节相同，0.804513704002602 s，0 候选调用 | `actual/replay_source_install/` |
| 新环境/资源观察 | `1a2bd0556e1-49c7-96c2`，exit0/full/durable，5.5304602649994195 s，0 模型/native/梯度调用 | `actual/observer/` |
| point 元数据实际绑定 | `1a2bd09bcb4-49c7-978c`，1.1497026509896386 s，完整读 1,683,484 B 原件，0 科学调用 | `actual/point_metadata/` |
| 同点 NDU 真正启动 | `1a2bd0a8d65-49c7-97b0`，固定原 key，START `reused=false`；本截点仍运行 | `actual/point/START_ORIGINAL.json` |
| J-priority 词运算实际资格 | AI395 `1a2bce48033-49c7-9068`，7 组/11 请求/7 返回/4 预设拒绝/18 检查/46 记录，20.223023622995242 s | `actual/Jpriority_words/` |

每次新 F 实际返回 4 foundation forwards、12 named boundary calls、42 typed captures 和 44 frames；target_reads、model_updates、projection_replays 和 shared_vjps 均为 0。两份实际原档分别为 22,984,436 B / `a1e18e9f9a72a95aa48c270e833a3b85c9230721ae27708df97d6254503f4e3d` 和 22,953,540 B / `5c7ecfd248141c874a707015a1bfc89e87093c6a424d14de8e392459dc3dfb34`，仍保存在原 Desktop 路径。这里的完整外档检查由新独立 CONTROL reader 在原主机执行，根保存其完整返回与正常日志；不声称已把这两个 23 MB 档下载到当前工作区，或额外重跑了一次 typed reader。

## V5 修复的确定问题

旧 V4 两 F 均真实失败于 `seal_forward → complete_readback` 的 portable preparation before/after relation。直接捕获和 `Calls.keep` 的元数据容器分别保留 list 与 tuple，造成同一准备环境的表示比较失败。V5 在捕获边界使用限定纯元数据的确定性容器规范化，叶子数值原词、字节、实际科学运算及 19 个继承算法/reader pin 均不改。V4 的失败原件保留，不能追认为成功。

新 F 的 stderr 完整保留 389/379 B，各为 5 帧固定权重加载显示。分类器仅在正常作业已经成功、exit0、full/durable 后接受限定完整文法；不以进度条推断成功，warning/exception 仍拒绝，replay 仍要求空 stderr。新源码 MF 为 `08d556f631d689cfe848875113219d45bd98290c4d4d29dea8ea05c7f3c4607a`。

旧 V4 preparation `1a2bcb607c7-49c7-8869` 和原 Python 环境按各自原身份复用；没有虚构一次 V5 prepare，也没有新下载或复制大模型。V5 原作者完整包、独立源码 peer、point 元数据 d34c 与 ten-R 元数据 90c92 均随本次保全。

## 同点求解使用的真实输入

新 point 绑定为 6,304 B / `e2a202e2876770b67ebc4c5474d4d2adbd48a1665c02bb716114072a74684615`，input identity 为 `c9c0418864dd1fe946913c7be6c7b79416959dba212b913873b72c730d2a73e8`。科学源保持原 `58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353`；504 个 payload 身份与 19 个当前 provider 继承关系另做完整字节核对。

源审、两次实际 F、当前 provider/environment、资源、native worker、旧三份 exports 的授权范围和已知同 key 尝试对账，均引用具体已发生原件。当前任务保全的 87 份正常 START 中该 point key 为 0 次，随后本次真正 START 获得独立 job；这不是全局历史不存在的证明。全 host inventory 的 30 秒源读超时保留为 UNKNOWN，不用作 absence，`global_first_run_assertion` 始终为 null。

新资源样本显示可用内存 52,003,479,552 B、可用磁盘 214,559,191,040 B、memory full PSI avg10 为 0。样本不是资源预留。point 的单 CPU、AS 3 GiB、CPU4200/4500、work3600/closing900/normal4800 及 free-disk 门保持原约束；这不是将任务包装成 20 小时无人研究实验。

## 方法比较与仍需实际证明的部分

J-priority 的词核资格只覆盖已固定的纯词运算例。高维真实梯度上的方向生成、F32 实际步长以及更新后完整 NDU 端点尚需接续执行。等权、J 优先约束和预登记 NDU-only 三组规则独立保留，后者以 J 的严格实际提升接受并完整报告四 H 的取舍；规则在看到这些候选端点前冻结。三组均不能把当前 hard-terminal-held-fixed 条件伴随声称为 hard codec 的全导数或有限步收益保证。

本截点同点结果、10 个真实 R、三组共享 W 候选及新图 J/H 端点没有成功结论。原两行是已曝光开发数据，不能充当新自然 holdout。foundation 全参数训练、全模态质量收益、全仓生产集成、fresh required CI 和完整 HIA 原生后端仍须实际证据。本次没有声称 44 个原 blocker 全闭合，也没有创建定时续研任务。

44 ID 追加包保持原 ID、顺序和 exit 条件；其封存时的历史观察独立保留，较新的实际 F/准入/observer/point 启动事实以本页和原件追加，不回写旧观察。工作区重连丢失了易失内存目录，远端科学原件与不可变 Git 原件仍在；新工作使用持久挂载并按阶段推送，未因此重跑科学作业。

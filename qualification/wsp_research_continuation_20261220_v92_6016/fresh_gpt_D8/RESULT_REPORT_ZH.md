# E3 唯一 GPT 候选的八组合诊断：实际 Colab 结果与独立审计

## 结论与证据范围

**全部 `000` 至 `111` 八组已在原先冻结的 Colab T4 数值环境完成。完整 `111` 在 Train、Q/A、Word-answer 的作者分数分别达到 102、67、90 / 114；所有一片或两片组合都没有重现这些提升，`110` 还出现负项。Arrow 从父模型的 4 / 114 降到 2 / 114。完整生成严格匹配只有 Q/A 的 12 / 114，其余格式仍为 0。** WikiText PPL 从 17.342557907 增到 17.399915695，约上升 0.330734%。这些结果支持“这个固定候选的主要收益依赖三片共同修改”，同时保留了格式退化与语言模型副作用，没有把原 B 的整体失败改写成通过。[原始结果](actual_colab_retained/artifacts/RESULT.json)、[独立结果](actual_colab_retained/independent_audit_v1/RESULT.json)、[精简完整表](public_actual_v92/COMPACT_ACTUAL_RESULT.json)

本次只有一个目标模型运行：1,248 次前向，0 次反向、优化器步、GPT 调用或 DAG 重执行。正常控制状态为 `COLLECTED`，release 为 `released / confirmed`；全部 32 个科学工件和 2 个完整日志已回收。独立审计只读保存字节，一次执行通过 478 项检查。这里的完成表示实验及证据闭合，不表示候选获得新的部署批准。[控制投影](public_actual_v92/ACTUAL_CONTROL_PROVENANCE.json)、[审计终态](public_actual_v92/AUDIT_TERMINAL_PUBLIC.json)

![全八组、三评分规则及 PPL](actual_colab_retained/figures/D8_ALL_EIGHT_AUDITED.png)

图包含所有八组原值，三张热图均固定为 0–114，不排序选优。PPL 面板包含八组和父模型参考线；下面给出完整数值，避免视觉夸大小差异。[SVG](actual_colab_retained/figures/D8_ALL_EIGHT_AUDITED.svg)、[作图输入](actual_colab_retained/figures/FIGURE_INPUTS.json)、[作图代码](offline_audit_cloud/plot_all_eight_audited.py)

## 1. 干预对象、顺序和时间关系

父模型为 Qwen/Qwen2.5-0.5B，固定 revision `060db6499f32faf8b98477b0a26969ef7d8b9987`。下载权重为 988,097,824 B，SHA256 为 `88c142557820ccad55bb59756bfcfcf891de9cc6202816bd346445188a0ed342`；加载后的唯一 F32 参数共 494,032,768 个、1,976,131,072 B。六份 worker、模型/数据版本、提示词、评分函数与原始 E3 候选均在执行前固定。[配置](CONFIG_D8_FROZEN.json)、[源清单](SOURCE_FREEZE.json)、[模型测量](actual_colab_retained/artifacts/MODEL_IDENTITIES.jsonl)

支持位置是已有研究提供的先验：第 14 层、单元 4234 的 gate 行、up 行和 down 列，各 896 个 F32 字，共 2,688 个。三位 mask 按 **gate / up / down** 排列，位为 1 取原 E3 候选的整片原字，位为 0 取父支持原字。`000` 是父支持，`111` 是此前实际 B 评估的同一个完整候选。没有插值、投影、重新求解、训练或按质量修改候选字。[候选、支持、来源及许可证归档](actual_colab_retained/artifacts/SOURCE_EVIDENCE.zip)、[逐臂编辑记录](actual_colab_retained/artifacts/EDIT.jsonl)

唯一候选 SHA256 为 `7f03680a8a0df0ee91f5879b36d06cbc2c784bf6905e9e29b3093ff0ffbd817c`；生成它的 E3 程序为 `f3958eaf0aa5bfa3d5ae54afc6871fa24fdff07b9cb09438ca001d9321addd2c`。该程序的 F64 DAG 中间计算和显式 F32 输出发生在先前阶段，本次只消费保留的 F32 结果。此前编辑器交付失败、实际一次候选产生及其未知 token/费用不会因本次零调用而变成零成本。

D8 协议是在原 B 质量已知之后制定、在任何 D8 目标调用之前冻结的诊断协议。114 个国家和四种格式均已曝光；它不是新的盲测，也不是原 B 之前预注册的成功检验。顺序固定为 `000,001,010,011,100,101,110,111`；每臂都在同一个已加载模型上修改、评价、恢复。原冻结源中 `SOURCE_FROZEN_NOT_EXECUTED` 等准备时状态保留为历史原件，当前实际终态由原 RESULT、控制投影和本报告说明。[事前协议](PROTOCOL_FROZEN.json)、[解释边界](DIAGNOSTIC_INTERPRETATION_ZH.md)

## 2. 全八组分数与评分差异

每个单元格的分母都是同一组 114 个已曝光国家。`train` 只是 `Input: … / Output:` 提示模板名，本次没有训练。其余为 `Q: … / A:`、`country ->`、`word: … / answer:`；均零样本提示、贪心生成，最多 8 个新 token。[评分源](source/scoring.py)、[生成分片索引](actual_colab_retained/artifacts/OUTPUT_INDEX.json)

### 冻结作者主指标

| g/u/d | Train 模板 | Q/A | Arrow | Word-answer |
| --- | --- | --- | --- | --- |
| 000 | 3 | 1 | 4 | 1 |
| 001 | 3 | 1 | 4 | 1 |
| 010 | 3 | 1 | 4 | 1 |
| 011 | 3 | 1 | 3 | 1 |
| 100 | 3 | 1 | 4 | 1 |
| 101 | 3 | 1 | 3 | 1 |
| 110 | 2 | 0 | 4 | 0 |
| 111 | 102 | 67 | 2 | 90 |

作者规则先做 NFKD、去组合重音、小写、首行截取及固定尾标点处理；只要结果等于一个接受的别名，或以该别名加空格/逗号开头，就判对。它允许答案后继续生成文本。没有临时新增别名，也没有按完整补丁的输出修改评分。

### 两项固定严格指标

| g/u/d | Train 首行 / 完整 | Q/A 首行 / 完整 | Arrow 首行 / 完整 | Word-answer 首行 / 完整 |
| --- | --- | --- | --- | --- |
| 000 | 2 / 0 | 0 / 0 | 2 / 0 | 1 / 0 |
| 001 | 2 / 0 | 0 / 0 | 2 / 0 | 1 / 0 |
| 010 | 2 / 0 | 0 / 0 | 2 / 0 | 1 / 0 |
| 011 | 2 / 0 | 0 / 0 | 1 / 0 | 1 / 0 |
| 100 | 2 / 0 | 0 / 0 | 2 / 0 | 1 / 0 |
| 101 | 2 / 0 | 0 / 0 | 1 / 0 | 1 / 0 |
| 110 | 0 / 0 | 0 / 0 | 2 / 0 | 0 / 0 |
| 111 | 100 / 0 | 26 / 12 | 0 / 0 | 90 / 0 |

“首行”要求规范化首行与一个接受别名**全字符串相等**；“完整”使用同类规范化但不截掉换行，要求整个生成字符串相等。Q/A 在完整 `111` 上从作者规则的 67 降到严格首行的 26，再降到严格完整生成的 12；Train 从 102 到 100，再到 0。该差异说明答案前缀、后续文本和换行对任务契约影响很大，不能自动解释为“推理能力”改善或退化。三规则都在本轮科学执行前冻结；严格规则沿用更早 A/editor 之前的固定规则，没有替换作者主指标。[全部逐行独立复算](actual_colab_retained/independent_audit_v1/RECOMPUTED_ROWS.jsonl)、[原严格分数](actual_colab_retained/artifacts/SECONDARY_SCORES.json)

## 3. 三路联合的精确有限差分

令集合 T 表示选中的整片，f(T) 为某格式的正确数，其余片固定为父支持。对每个非空 T 定义

\[
c(T)=\sum_{U\subseteq T}(-1)^{|T|-|U|}f(U),\qquad
f(111)-f(000)=\sum_{\varnothing\ne T\subseteq\{g,u,d\}}c(T).
\]

这是八个保存观测值上的精确集合反演。所有七项都报告，不增加前向，不把某个子集选作替代候选。作者主指标的全部系数为：

| 非空项 | Train | Q/A | Arrow | Word-answer |
| --- | --- | --- | --- | --- |
| 001 | 0 | 0 | 0 | 0 |
| 010 | 0 | 0 | 0 | 0 |
| 011 | 0 | 0 | -1 | 0 |
| 100 | 0 | 0 | 0 | 0 |
| 101 | 0 | 0 | -1 | 0 |
| 110 | -1 | -1 | 0 | -1 |
| 111 | 100 | 67 | 0 | 90 |

Train 的总增益 99 被精确分成 `110 = -1` 与 `111 = +100`；Q/A 的 66 分成 `-1 + 67`；Word-answer 的 89 分成 `-1 + 90`。Arrow 的总变化 -2 来自 `011 = -1` 和 `101 = -1`，三路项为 0。**因此必须同时报告正的三路项和负的二路项；直接把 111 的正项当作总增益会少计负贡献。**

严格首行中，Train 为 `110 = -2,111 = +100`；Q/A 只有 `111 = +26`；Word-answer 为 `-1,+90`；Arrow 仍是 `011 = -1,101 = -1`。严格完整生成只有 Q/A 的 `111 = +12` 非零。独立结果保存了全部 456 个“国家×格式”配对的三套逐样本系数，以及每项和总量的重构检查。[全部交互原件](actual_colab_retained/independent_audit_v1/INDEPENDENT_INTERACTIONS.json)

这是整片、有限幅度、自由生成的干预，不是固定隐藏状态下的局部导数。生成路径、注意力上下文、后续 token 和非线性阈值均可能参与差异，不能据此推出全网络电路已被自动定位或理解。本实验能回答的是：**在这一个父模型、这三片原字和这个评价任务上，去掉任一片都未保留完整补丁的主要得分提升。**

## 4. 范数与语言模型副作用

| g/u/d | 改动 F32 字数 | 实际 L2 范数 | 24 窗 PPL |
| --- | --- | --- | --- |
| 000 | 0 | 0.000000000 | 17.342557907 |
| 001 | 896 | 1.100584816 | 17.348516464 |
| 010 | 896 | 0.229082999 | 17.342285156 |
| 011 | 1792 | 1.124173455 | 17.355371475 |
| 100 | 896 | 0.501601647 | 17.341661453 |
| 101 | 1792 | 1.209500372 | 17.351293564 |
| 110 | 1792 | 0.551437424 | 17.344543457 |
| 111 | 2688 | 1.231003724 | 17.399915695 |

三个支持互不重叠，所以任一整片子集的平方 L2 恰是所选片平方 L2 之和。全部候选通过了对实际 F32 表示值做的整数/有理数预算核验；完整候选 L2 约 1.231003724，最大坐标变化为 `16106127/67108864`，小于 1/4，整体 L2 预算为 2。[精确范数证明](actual_colab_retained/independent_audit_v1/RESULT.json)

各子集的改动支持和范数都不同。这是“拿掉整片”的消融，不是同范数或同参数数量的比较，更不是与 BP 的等总发现成本比较。原完整候选的质量结论不能通过挑一个 PPL 较低的子集替换；本报告没有这样选择。

PPL 使用同一固定 WikiText 版本的 24 个不重叠 512-token 窗口，每窗 511 个因果目标 token。未显式传 attention mask，mask 槽计数不代表所有注意力计算，也不是 FLOP。保存窗口损失按原算法求均值，转换默认 F32 后 `torch.exp`。审计核对原损失、保存均值/PPL 的 F32 字及精确有理表示，**没有声称另一个 exp 实现逐字重现 GPU PPL**。[全部窗口](actual_colab_retained/artifacts/WIKITEXT.jsonl)

保存均值损失的三路系数恰为 `37269/16777216 ≈ 0.002221405506`；保存 F32 PPL 的三路系数为 `5061/131072 ≈ 0.038612365723`。它们是不同非线性输出尺度的集合差分，不能互相替代成权重梯度。

## 5. 回滚和 478 项独立审计覆盖了什么

每臂修改前确认来源、精确预算及支持，修改后确认支持外值未变；每臂普通 `finally` 都直接赋回保存的父原字，不靠减去 delta 恢复。八次恢复均完成。全流程保留 18 次完整参数摘要测量、24 个支持快照、34 次支持读取；最后再生成 Train 的 114 行，逐 token ID、原字符串和评分均与本轮 `000/train` 完全一致。恢复后的支持摘要与父支持相同，全模型身份对象也相同。[逐臂恢复](actual_colab_retained/artifacts/RESTORATIONS.jsonl)、[完整参数身份](actual_colab_retained/artifacts/MODEL_IDENTITIES.jsonl)、[支持原字](actual_colab_retained/artifacts/EDIT_SLICES.bin)

478 项独立检查核实了配置和六源、八个输入、正常回收的 32 件产物、实际支持与预算、全部 3,762 行生成、1,248 次前向账、192 个 PPL 窗口、配对差分与末次行为恢复。审计没有重新加载模型、调用 tokenizer/目标网络、编辑器、DAG 或网络；它核对保留的完整模型/runtime 测量链，**没有重新持有并重新测量全部模型张量**。[审计源码](offline_audit_cloud/audit_saved_d8_cloud.py)、[执行前协议](offline_audit_cloud/AUDIT_PROTOCOL_PRE_CLOUD_RESULT_ZH.md)、[完整结果](actual_colab_retained/independent_audit_v1/RESULT.json)

本轮审计器只把此前纯逻辑切换回原 Colab 产物合同，12 个核心纯函数与旧版 AST 相同；旧四项单元资格不冒充云端完整集成资格。当前 478 项通过来自实际完整产物上的唯一审计。科学源另有执行前 12 项有限正常输入资格，没有重新运行。[纯逻辑来源证明](offline_audit_cloud/UNCHANGED_PURE_LOGIC_AST_PROOF.json)、[科学源有限资格](qualification_v1/RESULT.json)

恢复证据覆盖普通 Python 清理及这次完成路径。进程被强杀、设备丢失、共享在线服务并发写入时的原子恢复没有由本实验验证；原生 HeptaRuntime 模型接管与事务资格需独立成立。

## 6. 环境、实际资源与全部成本口径

实际设备为 Tesla T4，15,637,086,208 B 显存、compute capability 7.5；Python 3.13.18、Torch 2.14.1+cu130、CUDA 13.0、cuDNN 92400、NumPy 2.4.6、F32、SDPA、确定性算法、线程 1/1、TF32 关闭。下载前数值门符合原冻结合同，没有现场替换 Torch/NumPy。私有 target 一次安装五个精确版本：huggingface-hub 0.36.0、pyarrow 22.0.0、safetensors 0.7.0、tokenizers 0.22.1、transformers 4.57.3；实际官方 wheel 的 URL 和 SHA 均保留。[运行时](actual_colab_retained/artifacts/RUNTIME.json)、[安装原记录](actual_colab_retained/artifacts/INSTALL.json)、[pip 原报告](actual_colab_retained/artifacts/PIP_REPORT.json)

| 实际量 | 数值与范围 |
| --- | --- |
| 模型 / tokenizer 加载 | 各 1 次 |
| 根前向 | 1,248 started / returned，0 未返回 |
| 前向序列行 | 30,288 |
| 实际输入槽 / mask 槽 | 150,604 / 313,064；上界 245,022 / 1,068,408 |
| generate 调用 / 保存行 | 132 / 3,762（含末次恢复 114 行） |
| PPL 窗口 | 192 |
| 反向 / optimizer / teacher / 重试 | 全部 0 |
| 完整参数哈希 | 18 次，35,570,359,296 B |
| 支持外复原副本哈希 | 418,381,824 B |
| runtime image 哈希 | 两次，共 8,519,097,484 B |
| worker wall / 自身 CPU | 312.474755 s / 256.342109 s |
| 外层 wrapper wall | 314.402015 s，截止最终工件写入前 |
| 外层自身 CPU / waited-child CPU | 0.121806 s / 272.049276 s；后者含 worker 与已回收 pip 后代 |
| 峰值 host RSS | 3,870,620 KiB |
| GPU peak allocated / reserved | 2,647,164,416 / 2,833,252,352 B |
| 十个固定公开对象 GET | 10 尝试、10 完成，1,000,340,605 B |
| 五包安装 | 13.872496 s wall，pip 26.2.2，一次、零自动/续传重试 |
| 唯一独立审计 | 0.718485 s 自计 wall，0.707733 s CPU，47,336 KiB RSS，478 项通过 |

worker 内已记录阶段分别包括：运行时/来源预检 11.598265 s，依赖与下载 26.143604 s，模型/tokenizer 加载 40.253619 s，八臂赋值和支持验证 59.456354 s，33 个格式条件生成 64.530733 s，八组 PPL 32.160692 s，八次恢复全参数检查 53.949795 s，末次全身份检查 23.987168 s。它们是 worker 总时间的组成部分，不再相加到总时间。主 hook 计时反映宿主异步调用，未测量 GPU 内核秒。[原 COSTS](actual_colab_retained/artifacts/COSTS.json)、[分层成本](public_actual_v92/ACTUAL_COSTS_SCOPED.json)

安装 supervisor CPU 已在 worker 自身 CPU 中；pip 子进程 CPU 不在 worker 自身 CPU 中，但包含在外层 waited-child CPU，不能再加一次。pip HTTP 次数、实际 wheel 下载字节、重定向/线路重传、编辑器 token/费用、提供商账单和全项目总成本均未知，不能记为零。公共对象的 1,000,340,605 B 明确不含这些项。

原资源合同始终为 `public-ml-600s-work1g-art32m-v1`，云预算 600 s，worker 585 s 与固定清理边界、最多 1,248 前向、32 科学工件没有扩大。profile 的 1 GiB 是单工作文件上限；每工件 profile 为 32 MiB，科学 worker 自限更严为 4 MiB，收集总限 32 MiB。内存和流大小是合作式观察界，不宣称瞬时 cgroup/OOM 保证。外层控制器 1,500 s 只包含分配/控制等待，不延长科学预算。[原协议](PROTOCOL_FROZEN.json)、[外层实际记录](actual_colab_retained/artifacts/CLOUD_PROCESS.json)

### 先前失败没有被成功运行抵消

原 Colab/Kaggle 资源不可用后曾准备 desktop RTX4060 私有环境。V1 下载失败、V2 恢复失败、V3 有界续传仍失败；三阶段没有成功建立可用环境、加载模型或运行任何 D8 臂。V3 的成功同对象后缀与全部 partial、失败和累计开销均保留。后来正常 Colab T4 又变为 ready，才回到原先冻结且未执行过的 T4 producer，经过正式来源/plan 核对执行这一次 D8；没有把 desktop 当作 T4，也没有新的 desktop 第四次模型尝试。

包含依赖元数据的失败准备已知合计为 **136 次逻辑 HTTP、1,171,328,672 B 应用层载荷、3,777.170735 s 已记录阶段 wall 之和、至少 52.197119 s parent CPU**。这不是端到端 elapsed、GPU 时间或全任务总费用。加上本轮十个公开对象，已知应用层载荷至少 2,171,669,277 B、逻辑 HTTP 至少 146，仍排除本轮 pip、控制、编辑器、重定向和线路开销。[历史成本原投影](historical_preparation/COSTS_SCOPED.json)；V3 完整失败报告由同次 V92 的 [D8_environment_recovery_v3](../D8_environment_recovery_v3/ACTUAL_V3_FAILURE_ZH.md) 保留。

## 7. 正常收集、完整运输与交付身份

正常 collect 确认 release 后，一次只读 export 从已收集目录生成 1,259,450 B ZIP，SHA256 为 `dc8454b031dcf26eb87caa75ef6ce7d4236e09139d193b09b263e6a2ad5050db`。20 个同 immutable version 的有界读取片段均核 offset/块 SHA，整包再核 SHA/CRC；36 个成员中的 34 个科学/日志原件共 7,378,549 B，与正式收集摘要全部相同。另两件是运输清单和原控制记录，完整控制记录只留私包。[运输公开投影](public_actual_v92/ACTUAL_CONTROL_PROVENANCE.json)

工作区离线期间，原 RPC 和字节先保存在缓存，恢复后落盘。一次 0 B 本地状态保存失败保留为失败文件和单独说明；原终态从已取得的缓存恢复，没有重复目标作业。科学、export、完整审计都只执行一次。作图读取保存数值，没有增加目标调用。

独立 RESULT 为 46,038 B / `3e24aa0c0bcbce9612233f121d122d41649bd9e689f1771dffe69e65c2e96aad`；审计源码为 42,418 B / `a584cd47d48683681d118631245218062f280045c572d59255ace04216c4645f`。公开清单映射原 source 至 repository path 并列全 SHA；完整原控制、运输回执与失败准备留在唯一私有归档。[出版索引](public_actual_v92/PUBLICATION_INDEX.json)

## 8. 对原目标的贡献与开放问题

本轮补齐了“新 GPT 候选依赖哪些已指定权重片”的完整八组合证据，以及完整保存和普通恢复的审计链。结果要求后续把提示表示、答案契约、参数支持和全局副作用一起纳入目标，不能仅凭一组前缀得分批准编辑。固定三片的联合收益支持继续研究结构化联合修正，但没有给出全局最优权重或 Hepta Neuron 各模块的修复解。

开放问题仍包括：真正未见国家及未暴露格式的外部有效性；同环境、同支持/范数且明确编辑器发现成本的 BP 对照；从已知层/单元扩展到自主定位；把补丁实际绑定到 Pocket4 训练 Checkpoint、First-Passage/Reset、Call/Put、Belief、Continuation Q 与 NDU 收益；以及服务失效条件下的原子回滚和完整原生接管。D8 的国家—首都问答诊断不替代这些工作。本报告没有新增模型请求、挑选更好 mask、改变旧 B 门或声称所有 blocker 已闭合。

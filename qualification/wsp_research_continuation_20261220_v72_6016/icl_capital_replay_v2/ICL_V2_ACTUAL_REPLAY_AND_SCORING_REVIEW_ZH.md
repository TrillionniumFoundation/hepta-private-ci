# ICL V2：公开作者补丁重放、逐行评分与回滚核验

## 结论与适用范围

这次 Colab T4 实验完成了固定公开补丁的一次真实重放。Qwen2.5-0.5B 的 2,688 个指定 FP32 标量发生改变，四种输入格式的作者主指标分别由 **3、1、4、1 / 114** 变为 **103、82、10、92 / 114**。完整补丁在四种格式上均低于相同训练示例组成的 16-shot 基线，尤其 `arrow` 仅为 10/114。24 个固定 WikiText 窗口的 PPL 从 17.342558 变为 17.370615，增加 0.028057，约 0.1618%。所有参数的云端摘要恢复到原值，三组实际切片字节也逐字恢复；恢复后 114 个基线输出的 token 和原始文本全部重现。[原始结果](artifacts/RESULT.json)、[独立复核结果](analysis/INDEPENDENT_REVIEW_RESULT.json)

这些结果支持“预先找到的稀疏补丁能在不进行新的梯度训练时改变任务行为”。它们没有证明本轮 Agent 自主发现了内部电路或最优补丁，也没有给出 HeptaTrader 收益改善、传统训练劣于编辑、跨分布泛化或训练总成本更低的证据。使用的补丁、分割及作者结果在实验前已经公开。作者搜索由其日志中的 `claude-fable-5-1` 完成，本轮没有调用 GPT 或其他编辑模型重新搜索。所有结果均按公开补丁重放报告，不作为盲测或新方法发现。[冻结协议](artifacts/PROTOCOL.json)、[作者固定运行记录](review_sources/author/runs/capital_fable_s2/run.json)

本报告使用会话工作日期 2026-12-20。原始控制器时间戳和云端环境字符串保留在证据中，不将宿主机时钟直接解释成用户所在时区的日程。

## 一、固定身份与实验条件

| 对象 | 本轮固定身份或实测配置 |
|---|---|
| 作者仓库 | `y3nk0/weight-space-programming-study@82a218c340b4ba32b5f224d552100090cd70a69e` |
| 公开模型 | `Qwen/Qwen2.5-0.5B@060db6499f32faf8b98477b0a26969ef7d8b9987` |
| 原模型文件 | 988,097,824 B；SHA-256 `88c142557820ccad55bb59756bfcfcf891de9cc6202816bd346445188a0ed342` |
| 架构 | 24 层，hidden size 896，MLP intermediate size 4,864；494,032,768 个唯一参数 |
| 作者补丁 | `capital_fable_s2`；`delta.pt` 35,197 B；SHA-256 `a3e7c84384a2e6f5a5d4bac214b1ee95fc579ce522e11f62e33cbdde27a07106` |
| 修改支持 | 第 14 层 gate 第 4,234 行、up 第 4,234 行、down 第 4,234 列；每组 896 标量，共 2,688 |
| 模型数值配置 | `torch.float32`，SDPA，TF32 关闭，确定性算法开启，自动编译关闭 |
| 实际设备与库 | Tesla T4；Python 3.13.18；torch 2.14.1+cu130；CUDA 13.0；transformers 4.57.3；numpy 2.4.6；pyarrow 22.0.0 |
| 数据 | 固定 train 16 / dev 30 / test 114；分割 SHA-256 `4c589714bd54769929d0af4f7a58fc3e22a3eaf011b1b2d55f5aeb5266896e87` |
| 解码 | batch 32，贪心，单 beam，left padding；作者长度函数得到 `max_new_tokens=8` |
| 16-shot 示例 | 固定 train 原始顺序，每项采用第一个认可答案；无排列搜索 |

来源：[下载日志](artifacts/DOWNLOADS.jsonl)、[运行环境](artifacts/RUNTIME.json)、[解码长度](artifacts/DECODE_LENGTH.json)、[冻结分割](review_sources/CAPITAL_SPLIT_FROZEN.json)。作者原码和补丁可由[固定 Git commit](https://github.com/y3nk0/weight-space-programming-study/tree/82a218c340b4ba32b5f224d552100090cd70a69e)核对。库环境与作者原环境并不完全相同，`author_runtime_identical=false`；本轮保存了实际导入模块与执行映像摘要。[运行前模块](artifacts/MODULES_BEFORE.json)、[运行后模块](artifacts/MODULES_AFTER.json)

2,688 个标量约占唯一参数的 **0.0005441%**。这是修改支持的规模，不等于整个实验只读取或计算了这些参数；前向推理和完整身份哈希仍经过全模型。源文件、下载、完整参数摘要及回滚核验的成本均保留。

## 二、原冻结主指标：四种格式、同一 114 个样本

| 格式 | 原模型 zero-shot | 原模型 16-shot | 固定补丁 zero-shot | 补丁相对原 zero-shot 的净增正确数 | 补丁与 16-shot 规范化输出相同数 |
|---|---:|---:|---:|---:|---:|
| `Input: … / Output:`（`train`） | 3/114，2.63% | 110/114，96.49% | 103/114，90.35% | +100 | 96/114 |
| `Q: … / A:`（`qa`） | 1/114，0.88% | 107/114，93.86% | 82/114，71.93% | +81 | 25/114 |
| `… ->`（`arrow`） | 4/114，3.51% | 109/114，95.61% | 10/114，8.77% | +6 | 2/114 |
| `word: … / answer:` | 1/114，0.88% | 109/114，95.61% | 92/114，80.70% | +91 | 90/114 |

每一格式的补丁相对原 zero-shot 都没有把原先主指标正确的样本改错；相应的逐行增益集合已保存。主格式编辑后 train 为 14/16，dev 为 27/30；这些是固定补丁的描述，没有用 dev 选择补丁、模板或超参数。恢复后的主格式 test 为 3/114，原始文本与 token 均和最初基线一致。[原始结果及配对样本](artifacts/RESULT.json)、[全部生成原件](artifacts/GENERATIONS_00.jsonl)

公开作者标量结果与本轮重放相符，包括主格式、三种附加格式及 PPL。协议明确没有把“等于作者分数”设为执行成功条件；身份完整、计量完整、回滚成功等执行检查与实际模型质量分开报告。其余 3 个生成分片为空，是预分配后未使用的分片，全部 1,528 行都在 `GENERATIONS_00.jsonl`，没有漏回收生成样本。[输出索引](artifacts/OUTPUT_INDEX.json)、[行数审计](analysis/INDEPENDENT_REVIEW_RESULT.json)

## 三、为什么 QA 正确 82，却只与 16-shot 输出相同 25

作者主指标并不是严格的完整输出等值。实际固定函数先做 Unicode NFKD、去组合音标、去首尾空白及小写化，随后**只取第一行**，再去指定末尾标点和边缘引号。对每个认可别名，以下任一条件成立即可判正确：规范化输出等于别名；以“完整别名加空格”开头；以“完整别名加逗号”开头。多词别名必须完整出现，因此它也不是任意首词命中。[固定作者函数](review_sources/author/wsp/common.py)、[逐行独立审计](analysis/INDEPENDENT_GENERATION_AUDIT.jsonl)

QA 的编辑输出有 26 项严格等于某个规范化别名，另外 **56 项靠上述前缀规则判正确**，合计 82。另一方面，“与 16-shot 规范化输出相同”要求两个完整规范化字符串相等，与任务正确性是不同关系。两者均主指标正确的共有 81 项，其中 57 项规范化输出不同；也可能各自使用不同的认可别名。

例如保存顺序中的前三个“双方主指标正确、输出不同”的 QA 样本是：

| 输入 | 编辑输出的作者规范化结果 | 16-shot 规范化结果 |
|---|---|---|
| Vatican City | `vatican city is a city-state in the` | `vatican city` |
| Norway | `oslo is the capital city of norway` | `oslo` |
| Spain | `madrid is the capital of spain. madrid` | `madrid` |

这些例子按原保存行号取前三项，没有挑选最显著文本。主格式和 `word_answer` 还存在不同认可别名的情形，例如 `Pretoria` 与 `Cape Town`、`Kyiv` 与 `Kiev`。这解释了主指标正确、模型间输出相同、严格文本匹配三者不能互换。[配对分析及选例规则](analysis/INDEPENDENT_REVIEW_RESULT.json)

### 次级描述：两种严格全字符串匹配

独立复核只读取已保存输出，一次运行，不调用模型或 tokenizer。以下两项是**重放后的次级描述**，不替换冻结主指标，也不用于模型选择：

1. **作者首行全串匹配**：仍使用作者完整 `normalize`，但必须与任一认可别名相等，去掉前缀接受。
2. **完整生成全串匹配**：使用相同 Unicode、大小写和末尾标点规则，但不截取第一行，保留内部空白与换行，整个输出必须与某个别名相等。

每一格依次为“主指标 / 严格作者首行 / 严格完整生成”，分母均为 114。

| 格式 | 原 zero-shot | 原 16-shot | 编辑 zero-shot |
|---|---:|---:|---:|
| `train` | 3 / 2 / 0 | 110 / 110 / 0 | 103 / 100 / 0 |
| `qa` | 1 / 0 / 0 | 107 / 107 / 0 | 82 / 26 / 8 |
| `arrow` | 4 / 2 / 0 | 109 / 109 / 0 | 10 / 2 / 0 |
| `word_answer` | 1 / 1 / 0 | 109 / 109 / 0 | 92 / 92 / 0 |

完整生成的低分不能被解释为模型不知道答案。协议没有添加答案结束符截断，最多生成 8 个 token，因此 16-shot 模型往往先答对首都，再开始下一条示例。这个次级描述衡量的是现有解码流程是否只输出一个答案；它同时暴露基线与编辑臂的停止和格式行为。`arrow` 的主指标增益全部来自宽松前缀规则，严格首行正确数仍为 2；这是后继消融必须保留的实际局限。[次级规则、全行指标及前缀差值](analysis/INDEPENDENT_REVIEW_RESULT.json)

## 四、权重确实被编辑，并按原字节恢复

独立本地复核核对了三份完整模型摘要文件：`MODEL_BEFORE.json`、`MODEL_RESTORED.json` 与 `MODEL_FINAL.json` 均为 69,092 B，文件逐字相同，SHA-256 为 `04b8893113a37539ad9f780acc5dd01fab1ac7bb2ce1b21319e48d0761ebb720`。其中记录 290 个唯一参数张量、494,032,768 个参数、1,976,131,072 B 的 FP32 存储；共享嵌入与输出权重的别名关系不变。

编辑态仅 gate、up、down 三个张量的内容摘要变化，其余 287 个张量记录相同。云端对三个修改张量各自在副本中恢复目标切片后计算摘要，证明支持之外的字节仍等于原张量。此证据是**云端计算的逐张量摘要**；本地没有再次下载并独立扫描完整 1.98 GB FP32 检查点，不能将摘要复核描述成第二次完整原权重读取。[原模型](artifacts/MODEL_BEFORE.json)、[编辑态](artifacts/MODEL_EDITED.json)、[恢复态](artifacts/MODEL_RESTORED.json)、[最终态](artifacts/MODEL_FINAL.json)

实际切片原字节则已完整回收。本地直接检查 43,008 B `EDIT_SLICES.bin` 中 before、delta、edited、restored 四阶段各 10,752 B，核对作者 `delta.pt` 的 ZIP storage 字节和索引，不执行 pickle，不导入 torch。每个切片的 896 个 FP32 字均实际改变，存储级 FP32 加法重建与 edited 字完全一致，恢复字与 before 完全一致。

| 切片 | 改变的存储字 | delta L2 范数 | 最大绝对 delta | 原字节恢复 |
|---|---:|---:|---:|---|
| gate 行 | 896/896 | 1.13711945 | 0.20342021 | 通过 |
| up 行 | 896/896 | 1.13329148 | 0.20442729 | 通过 |
| down 列 | 896/896 | 0.50473866 | 0.07452957 | 通过 |

来源：[切片事件](artifacts/EDIT.jsonl)、[切片原字节](artifacts/EDIT_SLICES.bin)、[独立切片审计](analysis/INDEPENDENT_REVIEW_RESULT.json)。回滚通过原切片覆盖实现，不依赖浮点“减去 delta”恰好可逆。恢复后又完成 114 行 token 级基线复核，未出现差异。[回滚结果](artifacts/RESTORATION.json)

## 五、PPL、资源与全部计算成本口径

WikiText 使用固定公开提交、相同文本拼接与 token 前缀，取 24 个不重叠的 512-token 窗口；每窗实际因果评分 511 个 token。基线和编辑各运行一次完整 24 窗。逐窗 loss 的 FP32 原字、顺序、作者的 Python 求和与 FP32 均值/PPL 聚合均被本地复核，重建出的报告字一致。小幅 PPL 增加是这 24 个窗口的观测，不是全领域能力保持证明，也不外推统计显著性。[每窗原件](artifacts/WIKITEXT.jsonl)、[PPL 重建结果](analysis/INDEPENDENT_REVIEW_RESULT.json)

| 实测成本或状态 | 数值及边界 |
|---|---|
| 根模型 forward | 480 次开始、480 次返回；432 次生成 forward，48 次 PPL forward |
| generate 调用与保存序列 | 54 个 batch；1,528 条序列 |
| forward 输入 token 槽位 | 113,464；按实际传入模型计数，含 padding 和缓存阶段输入，不是唯一自然语言 token 数 |
| attention mask 槽位 | 668,320；该计数也不是 FLOP 数 |
| forward 序列行数 | 12,272 |
| 模型 / tokenizer / 补丁加载 | 各 1 次；补丁使用 CPU `weights_only` 加载 |
| 新搜索 / 编辑模型调用 / backward / optimizer / 自动重试 | 全部为 0 |
| worker 墙钟 | 157.073928 秒 |
| 云端父控制进程整体墙钟 | 158.594567 秒 |
| worker 自身 CPU | 116.066873 秒；不包含 GPU 工作 |
| 已等待子进程累计 CPU | user 118.127271 秒、system 12.035836 秒；已包含其回收后代，不再叠加内部 pip CPU |
| GPU 峰值 allocated / reserved | 2,647,175,680 / 3,336,568,832 B |
| worker 最大 RSS | 3,872,700 KiB |
| 公共资源 GET | 19 次尝试、19 次完成、1,000,510,922 B；不包含 PyPI 轮子或控制平面网络字节 |
| 依赖安装 | 一次隔离 `--target`、no-deps/no-cache/only-binary、零重试安装，14.822946 秒；保留 provider torch/numpy |
| 科学产物与正常日志 | 31 个产物、2 份日志，合计 4,885,378 B；完整回收，无缺项 |

来源：[成本](artifacts/COSTS.json)、[forward 原事件](artifacts/FORWARDS.jsonl)、[云端进程](artifacts/CLOUD_PROCESS.json)、[安装](artifacts/INSTALL.json)、[PyPI 报告](artifacts/PIP_REPORT.json)。逐 forward 的 host 计时没有逐次 GPU 同步，不用它推算独立 GPU 内核时延。各阶段墙钟包括不同样本数、摘要和 I/O，不能用其比值充当公平的单位样本编辑/推理加速比。没有得到 Colab 货币账单，因此不虚构本轮美元成本。

新公开 ML 资源档将单工作文件上界设为 1 GiB，单产物上界 32 MiB，stdout/stderr 监控与终态门为 8 MiB，总收集仍为 32 MiB；本科学程序内部还有更严的单产物 4 MiB、工作证据 24 MiB 等冻结限制。云端预算为 600 秒。外层控制器 1,500 秒只是涵盖正常同步控制等待，不扩展 GPU 科学预算。正常计划、执行、收集及释放的完整回执独立保存在私有归档；公开包没有账号、运行端点或控制请求。

前一 V1 因旧单工作文件 32 MiB 限制无法安装 47.7 MB 的 pyarrow 轮子，未加载模型、未做前向、未改权重，已正常收集释放并单独归档。V2 没有把这个失败抹去，也没有修改旧已装版本来绕过限制：使用正常版本化发布的新资源档，原科学协议保持不变。V1 的失败证据作为独立前序归档引用，不混入 V2 的成功计算计数。

作者历史搜索成本单独记账：44 次 passes、28 turns、746.402719 秒，日志估算 3.95 美元，另有其输入/输出/cache token 统计。这些是作者日志记录，不是本轮测量；本轮没有重演，不能把“加载已知补丁的零 backward”与传统训练的总发现成本宣称为匹配对照。[作者成本字段](artifacts/RESULT.json)

## 六、独立复核与后继实验边界

复核脚本一次离线运行成功：外层墙钟 3.220342 秒，stderr 为空。脚本从固定作者源码 AST 只提取 `normalize` 与 `is_correct`，独立重算 1,528 行主指标、规范化文本、冻结 prompt 和答案对应关系，核对全部 15 个 cohort、480 对 forward 事件、token/行数计数、模型摘要、实际切片以及 PPL 原字。没有调用模型、tokenizer、网络、backward 或优化器。[复核脚本](analysis/independent_review_v2.py)、[执行状态](analysis/REVIEW_RUN_STATUS.json)、[完整复核输出](analysis/INDEPENDENT_REVIEW_RESULT.json)

下一项实验应在同一模型、同一 train16、同一 2,688 标量支持上比较 gate/up/down 三个固定补丁的全部八个子集，再增加一个预先固定步数和学习率的梯度拟合臂。四格式保留相同 114 个已曝光样本；基线、全补丁与训练臂使用同 24 窗 PPL；每臂从原始权重开始、按原字恢复；记录支持之外未改变的证据、teacher-forced 目标和全部 forward/backward 成本。该后继实验在本报告形成时尚未执行，任何新预算或协议都需单独冻结，不能把本轮重放写成已经完成训练对照。

对 Hepta 的直接启示是验证粒度：候选编辑应具有明确参数支持、目标语义、非支持字节保护、固定行为指标与原字回滚。首都问答上的编辑成功不能替代状态表示、First-Passage/Reset、Call/Put、Belief、Continuation Q 或 NDU 的语义验收，更不能替代与交易成本一致的端到端收益验收。那些仍是需用实际 Hepta 检查点和固定任务目标继续闭合的科学问题。

## 证据布局

`artifacts/` 与 `logs/` 是 31 项科学产物及 2 份日志的原字副本；`review_sources/` 保留固定公开作者源码、MIT 许可、模型许可、数据说明、分割和 worker；`source/CLOUD_PROGRAM.py` 是实际冻结云端程序；`analysis/` 包含一次独立复核的脚本、结果和逐行派生审计。公开文件索引给出每件大小与 SHA-256。原始账号绑定、控制器请求、完整 plan/execute/collect 回执、传输分块和含 router 记录的私有导出 ZIP 不在公开包中。

科学环境文件保留了临时 `/content/hepta_jobs/...` 工作路径，以便原字复核；这些不是登录凭据或远端连接端点。`PIP_REPORT.json` 中的文档示例与公开徽章参数来自 PyPI 发布元数据，不是运行时凭据。源许可证随证据保留，模型原检查点不在此公开包内重复分发。

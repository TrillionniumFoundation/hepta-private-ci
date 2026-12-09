# WeightCode SCAN：本轮唯一原版复现成功

## 实际得到的能力变化

在固定的 803,975 参数 Transformer 上，官方无 BP 编辑程序一次执行成功。它实际修改 257 个权重（约 0.03197%），恢复了大部分 jump 组合能力，并保持本次旧任务读出不变。

| 固定公开测试 | 编辑前 | 编辑后 | 实际变化 |
|---|---:|---:|---|
| 2,568 个新组合指令 | 0 / 2,568 | 2,563 / 2,568（99.80529595015575%） | 修正 2,563 条，仍错 5 条 |
| 1,000 个旧指令 | 996 / 1,000 | 996 / 1,000（99.6%） | fixed=0、broken=0 |

实际 child 参数身份为 `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`，与作者发布 child 完全一致；返回的 `deltas.npz` 为 25,418 bytes，SHA256 `8057047b4015f31fd76ebc03411d0e5f8e0bac37ed747bdfe63354329fc3c005`，也与作者保留的 delta 文件摘要一致。全部 257 项非零 delta 已从本次实际 NPZ 中只读导出到 `official/ORIGINAL_257_NONZERO_DELTAS.json`，含 float64 数值与十六进制表示；这次导出没有调用模型或重新执行编辑。

这是一个实质的神经网络能力修复正例，超过“数值内核能跑”的证据层级。但它是作者公开测试的复现，不是新抽样的 Hepta 留出集，不证明在线多用户训练、共享表征、去中心化结算或 foundation model 已经形成。

## 固定源码、输入和执行身份

- 官方源码 commit：`297c24db4b63c09a78d3552ac5f90865eaf95c9a`；完整 tree：`554c809685c73b0fad6467cc3ec28968e4b3ca67`。执行前后均从实际文件独立重建并匹配完整 Git tree。
- HF 数据：`Boom5426/WeightCode@4c27541829737b8a4c438634d12792043409706d`，12 个文件合计 3,411,357 bytes；索引自身 SHA 及各文件 SHA 均核对。
- SCAN 原始仓库 commit：`c4b756cbc010d75c912f16c42c8f15dc6b7e6c8f`，7 文件合计 **12,000,393 bytes**。全部 19 个输入在执行前后重新核对，未变化。
- 原编辑程序 SHA：`b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320`；forward SHA：`ea46799a4674ee314adccd652eb8417604347d4ec8fd4f4ca55ba70113a897f0`。
- 固定测试内容 SHA：`32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a`；不改变原测试样本、阈值、expected child 或 300 秒程序预算。
- 唯一原版科学 job：`1a25a6bc835-e37d-22783`，authoritative succeeded / exit 0，输出完整无截断，0 自动重试、0 新 LLM 调用、未提供或使用模型 API key。

外部 launcher 只包装 `weightcode.examples.replay.run_update` 一处，恰好调用原函数一次，保存原始 `Update.record`，然后返回同一个 Update 对象。它不改源码、模型、程序、runner 或参数算术。launcher SHA `591f4a3ff6aef29bd91524c72034fed4695dc38e9d979b6bbdfd5864a71bc09e`，outer runner SHA `3ee5f180be4969517a8c7291267d617941f4fecd6b6d68861e8d0e78ea647a60`。

独立审查在执行期间发现 launcher 的失败记录分支误用了 `ProgramProblem.record`，实际应为 `.run`。冻结文件未在运行中修改，本次成功路径使用 `Update.record` 正确、未进入该异常分支，完整原始记录已保留。该观测缺陷仍记录在 `OFFICIAL_LAUNCHER_KNOWN_ISSUE.json`，不能把这个 launcher 说成已经通过失败分支资格。

## 实测资源与完整成本口径

物理主机为 Linux x86_64 / Intel Xeon E5-2673 v3 @ 2.40GHz，48 个逻辑 CPU。实验实际 cgroup 为 CPUQuota 400%、8 GiB 内存、nice 10；NumPy 2.3.5、Python 3.12.3、bubblewrap 0.9.0，四个 BLAS 线程。实际隔离 doctor 先通过，科学执行采用 bubblewrap。

| 观测量 | 本次实际值 | 解释 |
|---|---:|---|
| driver `update_s` | 128.0504143126309 秒 | driver 预先保存的真实 monotonic；不是虚拟时间 |
| 原程序外层 wall | 128.288 秒 | 包含 sandbox/driver 启动与程序返回 |
| 全官方 CLI wall | 179.368075830 秒 | 含输入核验、测试重建、编辑、应用、完整原测试读出 |
| outer wall | 179.689515712 秒 | 另包含外部核验/记录包装 |
| 实验 cgroup CPU 增量 | 489.443779 CPU 秒 | user 447.761809 + system 41.681969，涵盖该 cgroup 中实际运行 |
| 父进程 `RUSAGE_CHILDREN` CPU | 148.981902 CPU 秒 | 本次明显没有覆盖全部 cgroup CPU，只保留为独立观测，不能冒充全进程树成本 |
| cgroup memory peak | 642,846,720 bytes | OOM / OOM kill 均为 0 |

两种 CPU 观测不能相加。以 cgroup 前后差为整组进程 CPU 的主要观测；保留 `rusage` 的较小值和范围差异。程序可见时钟为 `virtual-v1`，本次 `clock_reads=0`；driver 自己的 update 计时绑定真实 monotonic，已从固定源码核对。

CLI 与程序 wall 之差约 51.080 秒包含测试重建、参数应用、评估、日志等环节；没有额外分段计时，不将它全称作纯评估时间。

准备费用另计并保留：第一次 partial Git checkout 在 180 秒超时；同一官方 commit 的 codeload 归档下载 204.728038619 秒，之后实际完整 tree 核验一致；7 个原始 SCAN 文件下载 471.520629961 秒；NumPy wheel、HF 资产下载、安装、doctor 和记录也有原始回执。这些费用与科学执行发生在不同阶段，不能把缓存后的约 179 秒当作首次端到端冷启动的总费用，也不能将重叠的准备阶段 wall 简单累加。

## 信息与归纳能力边界

程序把 jump embedding 和 I_JUMP 读出行设置为三个已有 primitive 的均值，以所有 13,203 个无 jump 语法命令的原模型预测来确定 bias floor。旧测试输入在这个无标签语法覆盖中；这不是严格未见输入的留出设置。程序还对 964 条 jump / 替换参照和经验标签计算诊断，但这些诊断不进入最终 `b` 或 delta，仅影响运行成本。没有发现程序读取 sealed target labels。

现有程序依赖已经预训练好的网络和作者 LLM 形成的编辑策略。作者 run 元数据记录 Claude Opus 5.5、max effort、实际 3 次 patch checks / 预算 8；150 Python cells 和 7,200 秒是 session 配置预算，不是已知实际耗费。当前必要下载集合不包含完整原 session 的实际 token、账单与总搜索 CPU，因此不能把原程序合成费用写成 0。

这轮没有 BP 基线。即使后续删除纯诊断计算能保持同一 child 并更快，也只能验证该程序的等价优化。要回答“同信息、同质量下是否比 BP 更快”，仍须另冻结并执行公平的 BP 对照，记录同机完整 CPU / wall、信息来源、保留能力与失败成本。

## 完整保留证据

本地关键原件位于 `official/originals/`，包括实际 result、完整 Update.record、driver out/result、程序 stdout/stderr、执行计划和资源回执。远端完整归档已冻结为 `WEIGHTCODE_OFFICIAL_COMPLETE.tar.gz`，11,073,307 bytes，SHA256 `c11c0c826335042e9c246a26bec8ef373fe93f16eda33ee55a2c14c9c8a38fa8`：646 个成员、645 个索引文件，包含全部 19 个原始输入、全部固定源码文件和全部保留的运行原件。官方 run_update 在 finally 中删除的临时 `in/` 未虚报为保留；它的精确 inputs_sha256、公开输入与 surviving student 文件均在归档中。

完整归档现已按固定版本读取全部 169 块并回收至 `official/WEIGHTCODE_OFFICIAL_COMPLETE.tar.gz`，整包 SHA256 与 11,073,307 bytes 长度均精确匹配。安全解压位于 `official/full_originals/`；646 个成员、645 个索引文件的全部实际字节、长度和 SHA 已核对，总计 30,390,042 bytes 索引原件。另将归档内全部 558 个固定源码文件逐个重算 Git blob SHA，与上述固定 commit 的完整 tree 对照一致。回执为 `official/OFFICIAL_ARCHIVE_READBACK.json` 与 `official/SOURCE_GIT_BLOB_READBACK.json`。

归档排除可重装 venv、16 MB NumPy wheel 和冗余下载包，保留其版本、官方来源、SHA 与安装回执；完整原输入和保留的运行原件均已实际回收，并非只有远端摘要。官方 finally 已删除的 `in/` 仍不宣称已保留。此次归档、回收、Git blob 核验与执行后核验均为零模型前向、零训练。

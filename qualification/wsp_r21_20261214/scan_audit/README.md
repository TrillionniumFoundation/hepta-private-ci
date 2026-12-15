# SCAN：冻结比较、原作业恢复与正式归档

## 当前恢复状态

第6、7片的原样collector导出已完整取回并逐文件核对SHA，两份任务结果均记录CUDA Tesla T4。第6片使用已收集的原R20产物，没有重训；第7片仅运行了本轮的一次新Colab请求。八份参数归档均在ROG正式账本中找到，完整文件摘要与原回执一致。

原冻结验证器已接受**8/8片、64/64候选、16条优化轨迹**，原48候选身份、保护阈值和排序未变。C冻结已作为Git提交 `8bc33a377165789463f9b27851df00e8dfda1d38` 发布，并从GitHub逐字读回验证。选择SHA为 `0428edde92b08778a655dc505c83fea8c1e412ec6a8235af779f84c5aa2997b5`。[完整C冻结](C_FREEZE.md)、[机器核验](audit_64.json)

完整C中，直接编辑为新任务2565/2569、旧任务997/1000；满足旧任务保护条件的最佳梯度候选为2482/2569、997/1000。它们是固定有限候选网格的结果，64检查点不能当64个独立种子；总计算成本和程序发现成本也没有被参数改动数替代。正式final reader仍须在完整参数和公开输入身份复核后运行，其输出另行保存，不能用C当F。

本轮已重新下载固定公共原件，重新执行作者原程序并得到完全相同的child模型，改动257/803975个参数。源码审查确认该程序用无标签old-F语法命令的输出边距设置bias，且可能在诊断中forward部分new-F命令；因此只称“尚未调用新比较的frozen final reader”，不称从未接触F输入或新的独立未见测试。[公开重放与范围](PUBLIC_REPLAY_REVIEW.md)

以下保留初始48候选快照的核验过程，其缺片状态已由上述64候选结果取代。[恢复过程](cloud_recovery_followup.json)保留早期超时、原请求拒绝和后续真实成功的区别。

## 初始48候选快照

基准线是 r20 提交 `400501833932358d7e0cc523370f11fe6945bd86` 的已归档公开实验。结论：**6/8 片、48/64 个验证候选完整；第 6、7 片未形成可核验的正式回执；最终测试 F 继续封存。** 本目录新增的是元数据与续接条件验证，没有新增训练、模型前向、私有 checkpoint 读取或云端作业。

## 已经闭合的核验

[verify_continuation.py](verify_continuation.py) 直接调用 r20 的 `inspect_arms.inspect/freeze`、`budget.analyze`，继续使用 r19 的网格、选择和匹配实现，不另写一套选择器。[continuation_lock.json](continuation_lock.json) 绑定 28 份既有文件，包含八片训练源码、协议、全部已采纳回执、验证摘要以及被调用的检查器；另外逐项绑定已有 48 个候选的完整 JSON 摘要。锁文件本身也固定 SHA-256：

`73252687b808ed0dfc936154cff567adbabc85c7e423b3718e400a4e84ca37d3`

[audit_48.json](audit_48.json) 是本次实际运行结果。原 `c_48.json` 与 `budget_48.json` 均可精确复算；8 份源码实际字节与预注册摘要一致；正式统计是 12 条已归档 Adam 轨迹中的 48 个检查点，完整协议则是 16 条轨迹、64 个检查点。**未归档的四条轨迹不等于应该再训练四条轨迹**：第 6 片已有计算成功的控制面观察，首先需要回收原结果。

| 片 | 数据 / 参数范围 | 当前可核验证据 | 正式候选 |
|---:|---|---|---:|
| 0、1 | 65 条经验 / 全网 | 原两片完整回执 | 16 |
| 2、3 | 65 条经验 / 257 个参数 | r19 完整回执 | 16 |
| 4、5 | 65 条经验 + 1,024 条语法样本 / 全网 | r19 第 4 片及 r20 第 5 片完整回执 | 16 |
| 6 | 同上 / 257 个参数，学习率 0.0001、0.001 | 到达 REMOTE_TERMINAL，收取曾报错；缺可读正式回执与参数归档核验 | 0 |
| 7 | 同上 / 257 个参数，学习率 0.01、0.1 | 先前未登记，后续恢复操作超时，最终登记状态未知 | 0 |

状态依据是 [r20 STATUS_2157.md](../../wsp_r20_20261214/cloud/STATUS_2157.md) 及 [first_observation.json](../../wsp_r20_20261214/cloud/first_observation.json)，是当时观察，不是本次实时远端查询。HeptaRuntime 连接超时未被本地检查消除。

## 作业身份缺口与禁止重复提交

第 6 片的完整源码摘要为 `d174d20fbf22b3d938c403669cdf3ba6c0ba5bdbd61d88f00199850fc5edba5b`；第 7 片为 `f9b56c509145e395a6368f57ffbabc0d1f7530172673197892cfb6f065384423`。观察文件中的 `d174d20f`、`f9b56c50` 与这些源码摘要前缀相同。所检查的归档没有完整 provider request ID、原始 inspect JSON 或账号/运行时绑定，因此不能把这两个短标签当作完整作业身份。

恢复必须在 HeptaRuntime 原请求账本中核对该源码、原 request ID、原运行时及状态，再对**已存在的同一请求**做 inspect/collect。此核验器不提供提交、execute、调度或重训练入口，缺回执不会被翻译为新任务。第 7 片在更早时点的 REQUEST_NOT_FOUND 也不能证明后续超时操作没有创建请求。

CPU 3、5、6、7 是另外四个独立作业。必须通过 r20 的 `collect_cpu.py` 和 `cpu_check.py` 单独归档；不能填入 T4 账本。r20 已观察到 CPU 第 3 片与 T4 同候选命中不同，静态程序等价不足以保证浮点优化轨迹等价。

一个容易误判的细节：第 1、5 片的 `params.npz` 摘要相同并非重复运行证据。它们均只保留原模型，没有需打包的新模型，归档是相同的 22 字节空 ZIP；分片和候选仍须按完整身份分别核验。F 读出器要求八份参数归档，包括这种空归档。

## 当前写入预算结论及其边界

在共同验证集 2,569 条新命令和 1,000 条旧命令上，48 个已归档梯度候选中 20 个满足旧命令至少正确 992 条。完整直接编辑在新正确数、旧正确数、写入数量三项上支配这 48 个候选。受保护的预算优胜者依次为：

| 写入上限 | 最佳已测模型 | 实际写入数 | 新正确 | 旧正确 |
|---:|---|---:|---:|---:|
| 0 | 原模型 | 0 | 0 | 997 |
| 1–128 | 输出偏置 | 1 | 592 | 997 |
| 129–256 | 输入行 + 输出偏置 | 129 | 2,061 | 997 |
| ≥257 | 输入行 + 输出行 + 输出偏置 | 257 | 2,565 | 997 |

这只是已测候选的验证集结论；最有针对性的“语法增强 + 限参”组恰好仍未完整归档。它不包括程序发现时的 LLM 费用、搜索墙钟或隐含的语法先验，不能写成所有训练方法的质量或算力优势。64 个检查点也不是 64 个独立种子，不能按独立重复计算置信区间。

## 可运行入口与 final 条件

在仓库根目录运行，只有 Python 标准库依赖：

```bash
python -B qualification/wsp_r21_20261214/scan_audit/verify_continuation.py
python -B qualification/wsp_r21_20261214/scan_audit/test_continuation.py -v
python -B qualification/wsp_r21_20261214/scan_audit/verify_continuation.py --require-complete
```

前两条成功；第三条在当前快照应退出 2，报告 `Incomplete C, missing shards [6, 7]. No F readout.`。不要把其失败当成重训指令。

原请求恢复后，先用 r20 `collect_colab.py` 从实际 inspect JSON、原训练源码、`result.json.gz` 和 `params.npz` 导出第 6、7 片回执。再把**新增两片**传入本验证器；第 5 片已自动加载，重复传入会拒绝。示意：

```bash
python -B qualification/wsp_r21_20261214/scan_audit/verify_continuation.py \
  /path/to/colab_6.json /path/to/colab_7.json --require-complete
python -B qualification/wsp_r21_20261214/scan_audit/verify_continuation.py \
  /path/to/colab_6.json /path/to/colab_7.json --freeze /path/to/selection.json
```

冻结仍须有全部 64 个不同候选、每组 16 个；旧任务保护阈值及新正确数、旧正确数、较少步数、较低学习率的原排序不变。四组均包含原模型，四个固定对照仍是学习率 0.001、300 步。已存在的冻结文件不能覆盖。

冻结是 C 候选选择，**不证明 F 已可评价**。后续还须独立保存冻结 SHA，核对八份参数归档与选中模型摘要，以及公开复现根目录的原件、直接编辑模型、程序和数据摘要。r20 `read_final.py` 在这些检查后才计算新比较的 F 预测。本轮尚未调用该评价函数。该公开原基准在作者和R18研究中已被评估，C训练还使用F命令身份作排除；恢复固定原始数据或程序不能描述成新的未见测试。摘要相符证明归档一致性，并不取代远端原始回执的真实性核对。

## 测试证据

[test_continuation.py](test_continuation.py) 的 5 项测试全部通过，覆盖真实 48 候选摘要重算、不完整时禁止冻结、源文件及既有候选漂移、重复分片拒绝、REMOTE_TERMINAL 或 CPU 结果拒绝。变异仅发生在系统临时目录中，原归档不变。详见 [verification.json](verification.json)。

初次 `just fmt` 因工具和稀疏checkout helper缺失未能执行。随后补齐同一HEAD的helper后，root执行成功，输出为“No changed files need formatting”；它不是全仓格式检查。本轮新增实现为Python，未修改Rust。完整范围见 [VERIFICATION.json](../VERIFICATION.json)。

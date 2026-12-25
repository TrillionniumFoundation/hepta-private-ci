# 两篇 12 月 17 日 HAR 权重编程论文：原文与官方源码审计

## 结论

两篇论文回答的是不同问题：第一篇研究编程得到的编码器能否作为后续学习的表示，第二篇直接构造完整分类器。它们都不能支持“GPT 只看真实交易 checkpoint，就能定位并修好端到端能力缺口”的一般结论。当前可迁移的内容是实验设计与可追溯性要求，而不是未经验证的 Pocket 参数修改。

本次只读论文、官方代码和公开仓库元数据；没有执行作者模块、重建网络、训练 probe、调用 LLM、读取 Hepta 新标签或启动 GPU。官方代码快照固定为 `IoTUniurb/weight_space_programming@14e79b942f668d49f4bbe9724df6ed26dc71220c`，十个所读文件的 Git blob 与本地字节独立匹配，见 `OFFICIAL_SOURCE_PINS.json`。

## 1. Reusable Representations：无训练只覆盖编码器构造

[论文 v1](https://arxiv.org/html/2612.28354v1) 的七架构、六数据集、五标签预算实验中，编码器构造不使用传感器数据；随后线性/非线性 probe 仍训练，fine-tuning 还更新编码器。只有一个编程 checkpoint/架构，五个 downstream seed 不是五次独立 WSP。

最相关的限定是：iSPLInception 相对 MAE 的十标签 nonlinear-probe 优势，完整验证集时为 4.21 pp，限制验证标签后为 1.28 pp、区间跨零。全局 shuffle 的损伤大于若干局部 shuffle；每种 shuffle 后重新训练 probe，因此这不是“单次改权重后完整模型立即变好”的试验。构造用时不含后续所有 probe/fine-tune 成本。论文说提供构造器与 checkpoint，但本次通过原文、作者主页及限定检索尚未定位可固定 commit 的对应仓库；这是可复现材料定位未闭合，不是断言作者没有发布。

**对 Hepta 的推论：**若改编码器后还需要重新拟合下游读出，能力来源必须分成表示改变与读出训练两部分。应分别记录编码器前向、特征探针、选参反馈与训练开销。当前 Pocket 尾部缓存结果不能替代这一步；六次 full-forward 的新硬件 baseline 仍需实际完成。

## 2. Beyond Training：严格禁拟合，但并非没有反馈或代价

[论文 v1](https://arxiv.org/html/2612.29121v1) 比较四个 HAR 数据集，报告同架构 GD 全部优于其 WSP。其阶段逐渐开放 aggregate feedback 与少量标签。文中 39–62 分钟、17.7–24.34M token 是三种 LLM 的总体均值范围；不是每次运行上下界。能耗为外部单位 token 系数推算，不能当现场计量。

下列结论来自固定官方源码，而非摘要扩写：

| 可核事实 | 官方源码与含义 |
|---|---|
| 禁止 BP、无梯度参数搜索、回归/PCA 等拟合；允许显式公式、forward 与描述性统计 | [`prompts/claude_md.md`](https://github.com/IoTUniurb/weight_space_programming/blob/14e79b942f668d49f4bbe9724df6ed26dc71220c/prompts/claude_md.md)。因此“无需梯度”不能自动升级成“无需数据/无评估”。这是作者给 agent 的合同，源码静审不能证明所有历史轨迹实际遵守。 |
| 每个新版本由确定性 build script 保存，保留父版本和日志 | 同一 standing rules。可迁移到 Hepta 的是显式 patch 分支与不可改写历史，不是把模型生成视作无成本。 |
| 脚本会在版本间把同一路径的评估指标反馈给 LLM | [`prepare_experiment.py`](https://github.com/IoTUniurb/weight_space_programming/blob/14e79b942f668d49f4bbe9724df6ed26dc71220c/prepare_experiment.py) 的 `evaluate`/`run_experiment`。名义版本数不等于固定 LLM 调用数；缺模型时还允许人工额外消息。 |
| 统计脚本保留每个模型版本的评价，但对缺文件或评价异常跳过 | [`collect_models_results.py`](https://github.com/IoTUniurb/weight_space_programming/blob/14e79b942f668d49f4bbe9724df6ed26dc71220c/collect_models_results.py)。要复核完整成功率和成本，需要额外失败账本，不能只读成功 CSV。 |

## 3. 关键可复现缺口：反馈与最终评估的数据身份

论文说明剩余 windows 分成 train/test，train 用作反馈和 GD。公开代码中可直接核到的链是：

1. [`prepare_training_data.py`](https://github.com/IoTUniurb/weight_space_programming/blob/14e79b942f668d49f4bbe9724df6ed26dc71220c/prepare_training_data.py) 先选每类 16 个窗口供渐进 few-shot，**全部余下窗口**写成 `test_data.npy`；该函数没有再做 train/test 划分。
2. `prepare_experiment.py` 的 `--test-data` 是用户提供的任意路径，版本间反馈及最终 `evaluate(total)` 使用这一相同路径。
3. [`test_model.py`](https://github.com/IoTUniurb/weight_space_programming/blob/14e79b942f668d49f4bbe9724df6ed26dc71220c/test_model.py) 接到该文件后做窗口与预测，不再划分。
4. `collect_models_results.py` 默认最终收集路径又是 `<dataset>/seed_<seed>/test_data.npy`。

**条件推论：**若实验把生成的 `test_data.npy` 原样传给 `--test-data`，反馈集与最终收集集会复用。**本次没有历史 argv、数据 split manifest 或预测记录，因此不能断言论文实际运行发生了泄漏。**作者也可能另行准备训练反馈文件。缺口是公开入口尚不能自行复现论文所述隔离，须取得原运行配置与两套样本身份后判断。

另一个独立限制：[GD 的 `split_data`](https://github.com/IoTUniurb/weight_space_programming/blob/14e79b942f668d49f4bbe9724df6ed26dc71220c/train_model_supervised.py) 注释称 stratified，但三次 `train_test_split` 均没有 `stratify=`。实际是随机窗口拆分；不能仅按注释宣称类分层，更不能推断 subject holdout。WSP 与 GD 的最终测试身份是否完全相同也需要原配置，不能凭两者同数据集名认定公平。

## 4. 成本口径与可做的小型核验

[`claude_usage.py`](https://github.com/IoTUniurb/weight_space_programming/blob/14e79b942f668d49f4bbe9724df6ed26dc71220c/claude_usage.py) 的 total input 包含普通输入、cache creation、cache read；同 message ID 用最后 usage 去重。它给出 token 口径，不等价于费用或用电。`wall` 从人工 prompt 到该段最后事件，不能由此恢复全部 provider GPU 时间。

[`collect_claude_usage.py`](https://github.com/IoTUniurb/weight_space_programming/blob/14e79b942f668d49f4bbe9724df6ed26dc71220c/collect_claude_usage.py) 对每个 run 只选**最大的一个 JSONL session**。因此完整多 session/续接/subagent 成本是否覆盖，要看原日志布局；本次不能从脚本推定已漏算，也不能保证完全。

已观察的仓库树有 22 个文件、无 release，没有原运行 CSV、JSONL、模型工件或已读可用许可证。不能开展原统计逐运行重算或权重重建复现；本地源码只用于审阅，不把无许可证的完整源码复制发布。

可立即准备的低成本项目是**已发表 Table II 均值一致性核验**，不是原运行复算或 WSP 生成复现。在每数据集相同三 seed、均值按显示精度四舍五入的假设下，Sonnet 四个 wall 均值的平均为 `(59.6+54.3+87.3+53.5)/4=63.675` 分钟，与所列 overall 61.5 分钟不同。尚不能据此猜改表格、推断缺失 run 或修正论文结论。相邻 proposal 只用精确有理舍入区间核全部 12 个 overall 均值与 15 个 input+output=total 关系，保存兼容及不兼容结果；不拟合、不训练、不调用任何作者代码，执行前仍等根审。

## 5. 对 Hepta 的具体迁移合同

**把表示、读出和评估三层分开。**接下来的实际 Pocket 机制探针必须以原开发 token/mask/marker 和固定 checkpoint 为输入，先建立完整 encoder+scorer 的可重复 baseline。尾部上界已排除的参数域，不再用重复训练代替范围诊断；更大的可行域也不能仅凭未被上界排除就宣布可修。

**将反馈身份写入入口。**每次 agent 可见的样本、评估器返回统计与最终审计样本各自固定 hash。只要反馈已用于选择，它就是开发信息。当前 32/40/480 与旧 177/64 都按已曝光角色报告；WATCH226 继续只作评价，不用于选位置、选层、拟合或阈值。

**shuffle 必须回答明确问题。**在以后另行审批的机制实验中，功能保持的通道置换可检测实现路径，破坏性的局部/全局置换可检测结构依赖；应保留同一输入、数值 epoch 和资源。它们都不能单独证明 GPT 定位了真实缺陷。要定位 marker 位置作用，须明确标签与解码是否同步置换，避免把类别重新命名当改善。

**按全部尝试计成本与失败。**LLM token 拆 cache/non-cache，评估 forward 按返回/设备同步分列，保留失败模型、无效格式、超时与回滚。重新训练 probe 的质量不记作零训练编辑收益。云 keyring 未解锁、Pocket 内存门拒绝以及 552 CPU/NOOP 失败继续保留，不用另一篇论文的成功替代真实 checkpoint 资格。

## 主源定位

- Reusable Representations：arXiv `2612.28354v1`，2026-12-17；重点 §3、§4、验证集消融、shuffle 与附录 E/G。
- Beyond Training：arXiv `2612.29121v1`，2026-12-17；重点 §III、§IV-C/Table II、代码链接。
- 官方仓库、十个源码 blob、完整已观察 tree/release 响应身份：`OFFICIAL_SOURCE_PINS.json`。
- 本报告是只读文献与源码审计；小表格核验是尚未执行的独立提案，真实 HAR 构造/训练/统计复现仍未完成。

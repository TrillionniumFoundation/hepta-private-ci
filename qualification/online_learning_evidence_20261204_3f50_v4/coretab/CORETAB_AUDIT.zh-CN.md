# CoreTab / CoreWSP：固定论文与官方源码审查

## 结论

**这项工作为“由现有 agent 提议并构造小型非线性算子，然后把它安装成独立可执行模型”提供了具体实现依据；它没有证明无 BP 能以更低完整训练成本替代 foundation model 训练。** 当前最适合 Hepta 借鉴的是程序化候选生成、带标签统计到规则网络的构造、明确的表示材料、参考解释器和候选选择边界。其效果应作为一种候选生成器接受 Hepta 原有用途授权、父版本、保持与真实效用门，不能直接继承论文 AUC、推理加速或审查结果。

本轮只读官方论文、代码和发布元数据，核对文件身份与调用顺序；没有导入或执行第三方 Python、下载模型/数据包、调用 LLM、跑基准或 Cargo。下文标为源码问题的推导尚无运行回执，不算新增 PASS。

## 1. 精确来源及覆盖

- 论文：[arXiv:2612.01168v1](https://arxiv.org/abs/2612.01168v1)，2026-12-01，作者 Janis Zenkner、Christian Bartelt、Markus Herre、Mihail Birsan，标题 *Neural Engineering with Weight-Space Programming: Efficient Tabular Predictors Built by LLMs*。摘要使用 CoreTab，正文和仓库使用 CoreWSP。已读官方 HTML 的方法、实验、成本、限制与附录相关部分，不宣称逐字审完全部参考文献。
- 官方仓库：[CORE-COgnitive-softwaRE-Labs/corewsp](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp)，固定 commit `996acb066e45753a0e597afefd0709a8b194ee98`，tree `0cc31e7dfc70c8ae37fdd5de359d47c15671a069`。提交时间 2026-12-04T12:19:43Z；这是本轮代码快照，不冒充论文当时执行的完整私有研究仓库。
- 递归树 142 项，110 blobs、32 子树，`truncated=false`。用原 mode/name/OID 重建全部 33 个含根树对象，根 OID 一致。本轮取得 33 个文本文件、219,875 B，逐项核 Git blob、size 和 SHA256；其中完整读关键执行、约束、网络、ledger、三份真实程序与文档，`reproduce.py` 和导出工具按相关函数范围阅读。其余未读源码不在语义审查覆盖内。
- 代码 MIT，数据/轨迹包 CC BY 4.0；原 LICENSE 与 LICENSE-DATA 同包保留。论文正文未整份复制入本报告。

有一处必须以实际发布元数据更正旧文档：固定 README 和 reproducibility 文档仍留有“release 尚未发布”等文字；真实 [v1.0.0 release](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/releases/tag/v1.0.0) 在 2026-12-01T13:29:29Z 已发布。`corewsp-paper-v1.tar.zst` 为 353,270,127 B，GitHub asset digest 与固定 `bundle.py` 的 `RELEASE_SHA256` 都是 `c88f7d470a47888b3d4f318b7a09fdca36116efccf12e814ddac956fdadb9d67`。**包存在；本轮没有下载或验证其中 120 次实验。** 原 API 回执保留在 RELEASE_METADATA.json，不把文档 TODO 当成发布失败证据。

## 2. “无训练”在实际程序中指什么

绑定合同允许读取 development rows 和标签、计算类别比率/分位数/相关性/残差等统计，然后由 agent 指定确定性构造规则；禁止目标程序调用梯度、迭代拟合、线性求解器、自动数值搜索、已有拟合器或按行记忆。它比 Hepta 可接受的监督 ridge 更新更窄。**不应因为 Hepta 使用 ridge 就否定无 BP 路线，也不能把本工作称为不使用监督信号。** 标签直接决定预处理常数、分组证据与网络权重。[合同](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/docs/contract.md)

三份实际固定程序给出了具体机制：

| 程序 | 实际构造 | 结论范围 |
|---|---|---|
| `examples/churn_rounds/round_02.py` | 用正负类极值之间的间隔得到阈值；把规则 precision 的平滑 log-odds 写到输出层；用 3 个 ReLU 单元表达若干规则 | 不是 autograd 更新，仍依赖标签及 agent 选择的规则 |
| `tests/fixtures/paper_programs/credit-g_split4/program.py` | 类别/分箱内正例计数形成平滑 WoE，再写成加性证据网络 | 统计估计由程序直接完成，“禁止拟合”是本文特定合同，不等于一般意义上没有学习 |
| `tests/fixtures/paper_programs/blood-transfusion-service-center_split4/program.py` | 标签统计形成分组曲线，分段斜率差写成带门控的 ReLU hinges | 是非线性表示构造，不能只用原固定表示的 G/H moments 推出新特征统计 |

以上三个程序已完整读源码，未运行。原程序、许可、逐文件哈希均在 source/ 与 SOURCE_INDEX.json。真实 `network.py` 接受 num、missing、quantile、bins、cat 五类预处理，随后是任意层数/宽度的 ReLU 和一个线性 logit；最终 sigmoid 给二分类概率。`MAX_PARAMS=100_000_000` 是技术上界，237.5 个非零权重是实验中位数，绝非接口保证每个候选都很小。

公开 `docs/contract-changes.md` 声称论文合同逐字保留，只替换路径、提交机制和模块名。代码确允许旧 `harness.mlp` 与新 `corewsp.network` 两个名字；本轮未取原 353 MB 包逐一验证所有历史 instructions，故这部分是作者的迁移声明，不能升级为本轮历史同一性证明。

## 3. 构造、验证与最终推理的真实链路

`workspace.create_workspace` 把四份 development 文件分别复制给 agent 与 ledger；候选 `build(X,y)` 每次只收到调用传入的数据。`rounds.evaluate` 对 5 个 fold 各构造一次并生成 OOF logit，之后用全部 development 数据再构造一次以产生最终网络。一个正常完成的 round 因而调用 build 6 次；20 轮最多有 120 次这样的构造调用，外加 agent 的分析、程序生成和读取反馈，不是“只写一次权重”。发生异常的轮次可能提前结束，不能机械计满。[rounds.py](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/src/corewsp/rounds.py)

`Ledger.submit` 要求顺序编号，失败普通异常仍写 `ok=false` 并占预算；`Ledger.lock` 在成功轮中选择 `cv_auc >= best - 0.001` 的最少非零权重网络，平局选较早轮。`run` 等 agent 结束、处理队列并锁定后，才复制显式 `--test` CSV 到 heldout 并评分；已存在 result.json 会拒绝再次评分。未 sandbox 或无 read-deny 的配置需要显式承认 test exposure，否则拒绝。这些都是本地研究 harness 的具体控制，不是不可伪造的去中心化证明。[ledger.py](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/src/corewsp/ledger.py)；[run.py](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/src/corewsp/run.py)

需要保留两个验证区别：

1. agent 写程序时可见全部 development rows、标签与 fold 划分，随后还接收逐行 OOF 和多轮反馈。`build` 内按 fold 重算统计没有使整段程序设计过程对该 fold 保持未知；development CV 是自适应选择信号，不能直接当作未见用户流的效用证明。
2. 代码中的 round 1 “zero-shot”指没有此前 round 评分反馈，不指没有标签、数据、任务名称或预训练 LLM 先验。真正 heldout 仍要在锁定之后评价。

推理入口 `predict.load` 只读取 network.npz / network.json；`CoreWSPNetwork` 一次构建 `CompiledNet`，随后执行列预处理、矩阵乘加、ReLU 与 sigmoid。代码链没有调用编辑 agent、LLM、训练集检索或外部模型。这支持**已安装模型推理独立**的限定结论，不会消除构造阶段依赖的预训练 LLM。[predict.py](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/src/corewsp/predict.py)

## 4. 238× 的准确含义与完整成本

固定 README 报告 CoreWSP 中位 AUC 0.831、0.76 ms/1000 行，TabPFN-3.5 KV cache 对照 0.854、207 ms/1000 行，paired speed-up 238×。**这是不同质量点的部署推理取舍，不是同质量训练速度。** `stats.speedup` 先对每个 task/split 算时间比，再按 task 内 split 中位数、task 间中位数聚合；不能拿两个列中位数相除重算 238，也不能将有重叠样本的 120 个 split 当成 120 个独立任务。[README](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/README.md)；[stats.py](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/src/corewsp/stats.py)

| 成本项 | 实际资料/代码边界 |
|---|---|
| 编辑 agent 与分析 | 作者公开说明单次构造中位约 40 分钟、11 美元；这没有包含 LLM 原始预训练成本 |
| 标签/教师 | 主实验用现成表格标签。teacher/student 是另外的研究；不能把主实验标签免费化或把教师概率生成从总成本中抹去 |
| 候选构造与选择 | 最多 20 rounds，正常每轮 5 folds + full build；有 OOF、full network 与重选成本 |
| 安装 | artifact 读取、参数准备、`compile_net` 在 warm timing 前发生 |
| 正式时间列 | 已记录的作者机器推理时间，CPU 为 AMD EPYC 9555/8 threads，GPU 对照为 RTX PRO 6000；不是统一硬件训练试验 |
| 公开 retime | `time_unit` 先构造 model、warm-up，再计 5 次 raw DataFrame→概率；不包含载入、编译、CSV 解析/类型转换、构造 agent 或重新训练 |
| 单位归一化 | 原导出按每 task 四 split 的平均 test 行数换算；本地 retime 同时保存各 split 自身长度的值与 task 平均长度的聚合值 |

论文方法与限制部分另报告全部 120 runs 的 80.5 小时 agent 时间、26.1M 输出 tokens、约 1224 美元，以及蒸馏学生约 2.3 秒的梯度训练。二者的工作内容、教师成本和统计口径不同；这些作者报告的数据不足以推出完整端到端无 BP 更快，也不能拿全部 agent 累计时间冒充一次模型延迟。[官方 v1 正文](https://arxiv.org/html/2612.01168v1)

对 Hepta 应使用同一需求下的总成本，而不是只看热推理：令 A 为提议、合法数据准备、构造、验证和安装总成本，c 为相同质量/硬件下的单次推理成本，部署 N 次才比较 A+Nc。若新方案 A 更大而 c 更小，其收支条件取决于 N；更新频率高、候选大量被拒、用户任务异质时，摊销不能由 238× 一项决定。这个式子是成本分解，不是本轮测得的盈亏点。

## 5. 公开复现入口能证明到哪一层

`reproduce.py` 默认读 paper_results.csv、expected_numbers.json 和 runs 的 final.json，重算表格/统计并核记录相符；`--rescore` 才从 OpenML 取 test rows，用已锁定 network.npz 重新前向；`--retime` 才计当前机器热推理。两者仍不重新生成 120 个 agent 构造，也不重新跑所有基线。README 与 reproducibility 明确列出未移植的 teacher/student、匿名列、梯度控制、微调脆弱性和原 timing harness。导出工具 `load_extras` 读取历史文件，部分数据不存在时不产生该条记录，因此不能仅凭函数存在就称所有 secondary studies 在公开代码中可从头复现。

作者公开报告 120 个重新评分中 115 个在 1e-9 内相符，另 4 个 near-tie、1 个 roundoff；`reproduce` 允许这些诊断状态以及 as-reported 非失败。代码还保留 APSFailure 大预激活导致舍入变化的说明。**本轮没有重跑这些成绩；这个结果也不是 bit-exact 跨平台全输入证书。** 不要直接将 Python float64 网络的等式迁移为 Hepta Q24 的相同输出、相同 argmax 或同保持门。[reproducibility](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/docs/reproducibility.md)

## 6. 两个可以从现有源码直接指出的迁用条件

### 6.1 静态检查不是任意程序的语义证明

`contract.static_check` 检查 imports、禁止名称、attributes、while 和顶层 build；没有证明循环内算法不是拟合，也没有通用的数据依赖/行记忆证明。论文还依赖 orchestrator 阅读 selected programs；本轮没有读全 120 个历史程序。因此“这三份实际构造无目标网络 BP”“harness 拒绝特定 API”和“所有被接受程序必无任何拟合”是三种不同强度的命题。

`rounds.run_build` 的 600 秒限制在 build 返回之后按 elapsed 检查，代码块没有抢占超时。不可把该常量当作不可信 worker 的硬运行预算。Hepta 若使用 agent 提议程序，仍需要现有 Host 资源边界或受限 IR 的实际执行约束，不应直接运行这种通用 Python 构造器来授予 PoUW。

### 6.2 快速 categorical 路径有一个全 missing 批次的源码反例

这是静态推导，尚未运行测试：合法 categorical step 可有 `table={'a':[0]}`、`default=[0]`、`missing=[1]`，输入非空但该列全为 None。参考 `network.apply_step` 会把每行映射到 missing 向量。快速 `CompiledNet.preprocess` 在 `pd.factorize(..., use_na_sentinel=True)` 后得到 codes 全为 -1、uniques 为空，随后 u 为空；其 `np.where(codes < 0, nk+1, u[np.maximum(codes,0)])` 先求第三个实参，产生对空 u 的索引。条件选择不能避免已经发生的索引错误。[fast.py](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/src/corewsp/fast.py)

这不说明作者已测 120 个批次发生此问题，也不推翻报告值；它说明移用该 fast backend 前要补全 missing 分支的真实参考一致性对照。当前 test_fast 的随机表与有限 fixture 断言，不是该边界的独立测试证据。本轮没有改官方仓库、没有执行模型来确认异常。

## 7. 对 Hepta 的具体可复用部分

1. **把 agent 的经验转成可审查的候选算子结构。** 类别 WoE、阈值、hinge、门控组合和显式预处理是具体非线性候选。适合先映射到受限 typed operator/参考解释器；不把生成 Python 直接当成 authority。
2. **把表示与参数作为完整 artifact 绑定。** 构造会同时改变 pre、阈值、类别表、网络结构和权重。新表示改变时，旧固定 z 的 moments 不够；要重新取得合法的该表示统计或保留足够原数据，并绑定 actual input/recipe/version、父模型及用途撤回。不能只给旧 batch 改 generation。
3. **保留明确的参考实现与执行等价检查。** 对固定 width/范围制定 Q24 的缩放、舍入、溢出和 missing/categorical 语义，先证明或检验目标 ABI 的 refinement。当前浮点 logits 接近并不保障离散动作相同。
4. **候选预算与保持门各自独立。** 学习 CoreWSP 的有界 round、失败记账和锁定记录；保持原 whole-parent/实际前驱与旧任务回退检查。单任务 AUC 和最少非零权重规则不保证跨 Cell 组合无干扰，也不证明撤回后的旧来源可继续使用。
5. **用未来同质量效用抵扣真实成本。** 实验表证明的是有限任务上的作者报告性能，不能授予链上奖励。原输入来源、教师标签因果关系、独立未来/保留样本、反事实与多候选预算仍须 Hepta 自己闭合。

尚未证明的事项包括：自由文本轨迹到通用表示的增长、不同 foundation model 权重空间的直接合并、去中心化异步候选的全局信用分配、所有旧知识保持、随用户数扩大自然形成高效组织，以及与同质量 BP/蒸馏在完整训练成本上的优势。本工作支持结构化小任务构造的可行性，没有消除这些开放项。

## 8. 证据文件与未执行项

SOURCE_INDEX.json 包含 33 个原文件的路径、固定 Git OID、SHA256、size、阅读范围和主源链接；TREE_MERKLE_READBACK.json 记录完整元数据树重建；RELEASE_METADATA.json 保留实际 release GET。source/ 保留本轮取得的 MIT 原文件与许可。大包、模型、OpenML、论文实验、第三方测试、原生编译、网络运行均 NOT_RUN/NOT_DOWNLOADED，未把作者已有结果计为本轮实验。

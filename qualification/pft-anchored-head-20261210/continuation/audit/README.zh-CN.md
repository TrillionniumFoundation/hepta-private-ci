# 固定读出头的负例和分列拟合

这组复核只处理已归档的 Pythia-70M 前向数据。没有加载模型、重新采样、新增模型前向或启动物理节点。脚本复用上级目录的 Q24、NPZ 和 Cholesky 约定。输入基准为 hepta-papers@8f67964b87d35f58ab2471caf88c5aebac16d7e7。数值主函数在托管 V8 上完成，Node 命令行入口未在该环境执行。

```sh
rootA="$PFT_A/papers/LLM_theory/experiments/decentralized_field"
node audit/negatives.cjs "$rootA"
node audit/ordered-fit.cjs "$rootA"
node audit/coherence.cjs "$rootA"
node audit/causal.cjs "$rootA"
```

工作目录是 hepta-private-ci 的 qualification/pft-anchored-head-20261210/continuation。PFT_A 指向上面固定的 hepta-papers 工作树。四个命令只读输入并把结果送往标准输出。同目录四份 JSON 是本次计算记录。

## 归档与切分

下列路径相对 rootA，read.cjs 和上一级的 cached.cjs、hidden.cjs 绑定输入哈希。hepta-parity 的五个头文件和预处理参数绑定到 hepta-private-ci@488b9e96991a661d3f2294dfb5b4eaf595744873 的字节。

* inverse_observations_61a4/endpoint_margin_20261202/{data,generalization/data}/{cache.npz,acquisition.json} 提供原 85 和重采 207 个前缀。拟合只用旧 85 行，包含 A 模板 16 个首步、45 个后续及 24 个保护。B、C 共 32 条改写仍是训练过的键和答案。
* endpoint_decisions_dacb/peers/field-states.npz 提供另外 40 个位置，包括其他任务的教师路径，作为无关首步使用。它们不是 40 个独立提示。
* boundary_study_6c8f/head_inverse/verification/panel.npz 提供 768 个标准库窗口，见同目录 capture.py、capture.json。
* sampled_2a50/continued_c1ed/head_fiber/70m/hidden.npz 提供同一轨迹 17 个位置及一个探针，见 result.json 和上级 native.py。
* boundary_study_6c8f/natural_probe/regression_panel.npz 的 H 与 measurement.json 的 h_sha256 相同。capture.py 明确给出 2048 个自然窗口、768 个随机词元窗口、768 个重复词元窗口、768 个交替词元窗口和 256 个新自然窗口的次序。此处只依赖精简包中的 H。

这些额外观测的原模型权重 SHA-256 均为 ebfa4e2f18696ebd83716a0d39fe2c025f2ff8483f72a83ca59c475692fc9d15。各归档前向批次与运行环境不同。扩展数据只用于事后压力测试。新增外部数据共 5394 行，按位置计数，未作独立同分布假设。

## 干预和拒绝

按原 cells.cjs 的 projection=true 使用真实量化权重，动作分数由有符号 Q24 整数点积累加后统一向零截断。目标成功要求首步及同题全部教师前缀的后续预测含 EOS 正确。未走错答后的生成分支。外部路由到任一已知首词计一次干预。没有这批负例的所有原始词表分数，不能据此推断改变了多少原生首词。拒绝保留原生输出。计数按调用和位置分开，表内没有新增语言模型调用。

联合批量测试中，A、B、C 的 48 个首步全部通过。另 5458 行为保护和外部位置。原门的 13 次干预集中在 regression_panel 的 4 个团，其中有三个自然三人团，其中一团混合自然候选和自然留出。单独输入留出组时没有干预。详细位置与动作见 negatives.json。该门的结论会随同行输入变化。

* 原规则用训练 A 首步最大两两距离 R 计算半径 2R。首步先经 gate 过滤，合格者只与距离大于零且不超过 2R 的直接邻居一起平均。minimum 含自身。
* lower 仅在批量测试去掉距离不超过 R/5 的边。因果流沿用 stream.cjs 的去重历史，历史未满时仅收与各历史点距离都大于 R/5 的新成员。
* radial 是看过负例后的候选，首步额外要求到训练 A 首步均值的距离不大于原 gate 训练均方根 41.976281676612054。它没有修改后续 token 规则。不能将这次回放当作该门对新样本的前瞻保证。
* 流中保留最多 minimum 个历史成员并固定均值。dual 在已有两条记录时额外要求两个头一致。每个试验 64 个确定性洗牌，第二遍沿用第一遍历史，跨试验清空。预先计算点对距离只供过去已入组的单条记录查询，多成员团仍逐次计算当前输入到已存均值的距离。检测到多团同时匹配时拒绝。

在 5490 行扩展因果流中，三人门首遍 1792/2048 条改写成功。四人门首遍少 128 条。原三人门前后两遍在新增外部位置干预 192 和 576 次，四人门均为零。三人加 radial 在这里仍为 1792 且两遍外部干预为零。双头抢答即使加 radial 仍产生 64 和 128 次外部干预。以上未把同一组的多次排列当作新样本。

## 两个逻辑列所有者

ordered-fit.cjs 为每个所有者保留 256 列。所有点积由左块从 0 开始累加，传输大端 F64 部分和，右块从该值继续按原始列次序累加。原 Cholesky 只读下三角。对称分工下双方各自求解。精简分工传回部分求解系数。两者均逐项对照已冻结的 25088 个主动作权重，含投影首步、gate 和两个续词块，不含备用首步。

两种模拟的数值载荷分别为 113344 和 80736 字节，含显式序列化与读回，逐包摘要见 ordered-fit.json。未计传输头、认证、位置对齐、重试、前向或启动成本。两块仍共享问题次序、标签和求解约定，Gram 会暴露几何信息。没有额外中心求解服务，也没有对恶意节点的防护。仅用代数等价的整型 Gram 再转浮点可能改变末位，故复现同一权重的路径保留了逐列求和顺序。


## 追加的顺序验证

旧负例试验保留原设置，扩展规则与全部排列的有限样本证明见[外部状态和拒绝策略](../EXTENDED.zh-CN.md)。

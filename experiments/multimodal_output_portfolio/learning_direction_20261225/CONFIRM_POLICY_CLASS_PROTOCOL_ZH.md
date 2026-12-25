# 冻结策略类的独立确认协议

修订 1。本协议在首轮共享学习的负结果之后提出，是一项新的确认实验。
原 `shared_learning_study.py`、`SHARED_STUDY_PROTOCOL_ZH.md`、三个训练目标、六套权重、
原始数据和成本定义均保持原样。不得重新训练、调整权重、改变预算或按确认结果修改候选。
协议与 `confirm_policy_class.py` 必须先提交 GitHub；根代理核验发布的完整 commit 与两文件
SHA-256 后，提供 publication receipt，才允许执行 `confirm`。

## 回答的问题和固定候选

首轮比较的动态类必须支付 controller，不能免费包含静态方案；直接把“原随机 actor
不如静态”解释成所有动态控制无价值并不充分。本实验评估一个显式包含静态回退的有限
策略并集，并另行评估去掉 actor 抽样的影响。它不证明训练目标、全局最优控制或自然模态能力。

每一套原冻结权重下都完整评估以下九个候选，固定索引决定最后一级平局规则。

| 索引 | 模式 | 控制规则 |
|---|---|---|
| 0 | 静态 Emit | 直接运行原 decoder |
| 1 | 静态 A | 一次 A refinement 后运行 decoder |
| 2 | 静态 B | 一次 B refinement 后运行 decoder |
| 3 | 静态 AA | 两次 A refinement 后运行 decoder |
| 4 | 静态 AB | A、B 后运行 decoder |
| 5 | 静态 BA | B、A 后运行 decoder |
| 6 | 静态 BB | 两次 B refinement 后运行 decoder |
| 7 | 原随机 actor | 保留原 softmax action law 与 decoder law |
| 8 | argmax actor | 仅对原 actor logits 取 argmax；decoder law 保持随机 |

六套参数为 seed 17、71 各自的 root CE、mean-conditional CE、risk-neutral 训练结果。
每套参数独立选模式；不按本轮表现挑选 seed 或训练目标。冻结来源 `results.json` SHA-256 为
`f0ffe4d29fdaeae75978267e87eab0375812ff8e05a4f1474f56f435c17fbede`；原协议机器记录 SHA-256 为
`8bbb34bcfb09bfdb115070a410154d99371ba1f07f782ba9706698d20752628f`。
脚本核验这两个文件、全部参数文件及参数字节、原源码与三个原数据拆分的哈希。

## argmax 的信息与费用

actor 的可见输入严格为共享 encoder/生成器的当前 8 维 latent、`1-depth/2`、两项
动作计数除以 2；与原 actor 完全一致。按 `[Emit,A,B]` 固定顺序对 logits 取最大，
完全相等时选最小动作索引。这里的 argmax 不是对真实 Q、离线标签或终端评分取最大。
产生 route 的函数不接收 label；route 固定后，label 才进入输出评分。

初始化、每次实际非终端 controller 调用、每次 refinement、终端 decoder 仍分别收费
1、1、5、2 个抽象单位。动态直接 Emit 收费 4，refine 一次后 Emit 收费 10，
refine 两次后强制终止收费 15。第二次 refinement 后无第三次 controller。
静态对应收费为 3、8、13；所有候选统一硬预算不超过 15。
费用系数仍为 0.012，风险参数仍为 4。不给 argmax 免费 controller，也不把静态收费提高。

每个 route 上原 decoder 的两个 Bernoulli 输出保持完整四原子概率律，既不取标签最优输出，
也不对输出 logits 取 argmax。实际路径与输出概率精确枚举，不以风险信用替代抽样概率。
返回值为 joint score 减去实际费用，root CE 为该真实终端净回报的 entropic CE。

## validation 经验选择与独立确认

继续使用原数据 seed 202612251 生成的原 48 个 validation context，逐字节核验哈希。
每套权重完整评估九个候选，以 **validation root CE 最大** 选择一个；数值完全相等时
取期望工作量最小者；仍相等时取固定候选索引最小者。不得按四舍五入值设置平局区间。
六个选择及全部候选 validation 结果先写入 `validation_selection.json` 并记录哈希，
然后才生成新的确认集。

原 48 个 validation 已用于原静态对照选择，新设计也看过首轮结果。因此这里明确是复用
validation 的经验 mode selection，不能把现在冻结文件追认成此前独立 validation 的
采纳保证。包含 baseline 仅保证本次枚举的 validation 点值不低于该 baseline；
它不保证总体值或独立确认值不降低。

确认集独立使用 seed **202612252**，**384** 个 iid context；输入仍为 `[-1,1]^4`
均匀分布，两个标签仍分别取 `x0+0.75*x1*x2`、`x1-0.75*x0*x3` 的非负指标。
该集不同于原 192 个 heldout；源码发布之前禁止生成或评价此确认集。
确认阶段完整评价九个候选，保留全部结果，但不按确认值重选模式、删候选、改控制律或重训。

每套模型的比较基准始终是首轮已经保存的 validation-selected static schedule。
基准属于候选 0–6，必须保留其原索引；新规则不会重写原静态选择。
报告每个候选与该原基准的确认 root CE 差，以及本轮 validation 所选模式的确认差和工作量差。
没有把确认集最佳候选冒称为实际被选中的部署策略。

## 核验、产物和统计解释

`check` 仅访问六套原权重、原前两个 training context 与专门的费用 fixture；不生成确认集，
也不执行新的完整 validation 选择。检查包括：

- 新枚举器与原只读 evaluator 的七静态/随机 actor 律及指标一致。
- 翻转 label 不改变实际 route、输出概率或工作量；argmax 不读取 label。
- 费用 fixture 分别核验动态 4/10/15 单位、1/2/2 次 controller，物理律质量为 1。
- 强制动态直接 Emit 与静态直接 Emit 的输出物理律相同，但前者多付一个 controller；
  root CE、mean-conditional CE、期望净回报差均为 **−0.012**。
- 六个原 baseline 全部存在；选择严格采用 CE、work、固定索引的字典序。

完整运行写出 `frozen_inputs.json`、`validation_selection.json`、`confirmation_data.npz`、
`candidate_laws.jsonl.gz`、`confirmation_results.json`。压缩逐行证据保留每套模型、每个拆分、
每个候选、每个 context 的全部真实终端原子、route、controller 次数、实际费用及条件
`E[exp(-4R)]`。结果报告 root CE、mean-conditional CE、期望净回报、joint score、
both-correct、两通道准确率、期望/最大工作量、controller 次数、最差条件 CE 与平铺核验误差。

本脚本只报告预先固定比较的点估计，不执行 Hoeffding 采纳或据此删除报告。
若另行添加保守诊断，应明确旧 validation 已复用，按全部预定模型/候选/基准比较范围
处理多重性。确认样本的独立单位是 384 个 context，精确展开的终端原子不是额外独立样本。
诊断不得修改已经写出的 mode selection，也不得成为隐藏负结果的门槛。

运行接口：

```bash
python3 confirm_policy_class.py check --weights-dir ORIGINAL_RESULTS_DIR --output-dir CHECK_DIR
python3 confirm_policy_class.py confirm --weights-dir ORIGINAL_RESULTS_DIR --output-dir CONFIRM_DIR --publication-receipt PUBLICATION_RECEIPT.json
```

publication receipt 必须包含 `repository`、完整 40 位 `commit`、布尔 `publication_verified=true`
以及 `files` 映射；映射正好包含本目录下新脚本和本协议的仓库相对路径到 SHA-256。
此 receipt 由根代理实际核验 GitHub 已发布内容后填写；脚本核对字节身份，不自行声称远端核验。
输出目录必须为空，防止覆盖此前结果。此新增实验不更改原冻结训练协议或原首轮结论。

# WeightCode v2：真实无 BP 程序、成本边界与 Hepta 可复用部分

## 1. 结论及证据范围

**WeightCode 为“在已训练网络内，用可执行程序安装特定新计算而不对目标网络运行 BP”提供了值得采用的机制与公开实现。它没有证明一般 foundation model 可以只靠这种方法从零形成，也没有证明多用户的独立权重编辑能直接相加。** 对 Hepta 最有价值的是：让候选更新成为绑定当前父模型、输入语义和保持条件的可审程序；利用现有表示和闲置容量构造局部电路；把重新定位和重新计算更新与盲目复制数值增量分开。

本次只读论文、官方仓库和作者公布的四份实际保留程序；未下载模型、图像数组或评估集，未导入或运行这些程序，未跑 GPU、训练、推理或 benchmark。代码静态分析支持具体实现边界；论文的质量、时间和跨网络数字仍是作者报告，没有被本次独立复现。

| 材料 | 固定身份 | 本次用途 |
|---|---|---|
| 官方论文 | [arXiv:2611.25476v2](https://arxiv.org/abs/2611.25476v2)，2026-11-26 07:50:25 UTC | 官方全文，重点方法、成本、迁移、连续编辑及附录 A.11 的限制 |
| 官方代码 | [Gen-Verse/WeightCode](https://github.com/Gen-Verse/WeightCode/tree/297c24db4b63c09a78d3552ac5f90865eaf95c9a)，commit `297c24db4b63c09a78d3552ac5f90865eaf95c9a`，tree `554c809685c73b0fad6467cc3ec28968e4b3ca67` | 51 个精确 Git blob：更新沙箱、选择/审计、数据构造、预训练、迁移、应用发布等 |
| 作者运行档案 | [Boom5426/WeightCode](https://huggingface.co/datasets/Boom5426/WeightCode/tree/4c27541829737b8a4c438634d12792043409706d)，revision `4c27541829737b8a4c438634d12792043409706d` | 四份真实保留程序源码；其 SHA256 与作者 SHA256SUMS 及仓库 fetch pin 对齐 |

代码 commit 时间为 2026-11-21，早于论文 v2；因此本文不把“代码当前固定版本”与“论文 v2 的所有实验完全对应”混成同一事实。原始论文全文不复制到本交付；原代码和作者程序的许可声明随来源材料保留。逐文件 SHA256、Git blob 和审阅入口在 `SOURCE_INDEX.json`。

## 2. “无 BP”与“无监督拟合”是两种不同合同

仓库 [`system_LEARN.md`](https://github.com/Gen-Verse/WeightCode/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/harness/prompts/system_LEARN.md) 不仅禁止自动微分、手写反向传播和有限差分梯度，还禁止把标签作为目标做 ridge、solve、pinv、回归和循环标签优化。它允许前向观察、激活统计、类均值、SVD/PCA、归因消融，以及有限数量的候选标签评分。这里的八次限制是候选反馈限制，绝不是所有前向计算的总次数。

**Hepta 的目标更宽。** 如果 Hepta 对可信特征和可信教师目标求解监督 ridge，只要没有反向传播，就仍然是可成立的无 BP 路线；没有必要为了遵守 WeightCode 的实验定义而禁止它。相反，仓库的 [`programs/resnet18-ridge-head/program.py`](https://github.com/Gen-Verse/WeightCode/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/programs/resnet18-ridge-head/program.py) 正是实际监督求解示例：从标签残差构成目标、解带 ridge 的 Gram 系统、保留旧 logits 锚点并限制增量范数。这份 CLI 示例可以说明无 BP 的工程接口，却不能代替论文主协议的复现。其应用层也明确与冻结论文实验分开。

更新沙箱仅允许 NumPy 与标准库、禁止网络，并不能单独证明程序没有手写梯度。要审的是实际数据依赖与计算，而不是是否出现 `backward()` 一词。报告中的四份具体保留程序已逐全文审阅，未见目标网络的反向传播或梯度传播；这个结论只覆盖所读程序，不覆盖作者全部会话或未来任意 Python 程序。

## 3. 四份实际保留程序究竟安装了什么

这些程序来自固定作者档案，不是本次自造 fixture，也不是只读论文伪代码。原程序的 HYPOTHESIS、预测效果和诊断打印属于作者声明；本文只把实际计算链当源码事实。

### 3.1 SCAN：复用已学组合规则，写入新原语

实际程序 `centroid_meanrow_floor.py`，SHA256 `b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320`，session `s9be29c2c302e4daa`。

它把新词 jump 的 embedding 改为 walk/look/run 的均值，把新输出动作 I_JUMP 的 head 行改为三个旧动作行的均值，并用旧任务 logits 的最小 margin 调整偏置。中间 Transformer 不重新学习组合规则。程序显式枚举 SCAN 文法、生成替换输入、运行当前模型前向，再计算有限语料保持余量。

由源码循环可以精确数出：文法共 20,910 条，其中 13,203 条没有 jump；7,706 条非单独 jump 的新组合按每八条抽一条得 964。该程序的主要前向批次对应 964 份替换、964 份 jump、13,203 份旧文法与 64 份旧样本，即 15,195 条序列行。**这是静态循环计数，不是本次执行时间或模型复现实验。** 它直接排除了“八个示例意味着只有八次计算”的解释。

规则来源也明确：[`data/scan.py`](https://github.com/Gen-Verse/WeightCode/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/data/scan.py) 含文法与词义映射；layout 暴露 token/action 的语义；experience 提供新失败样本和旧任务样本。结构化知识与网络已学组合能力共同完成任务，不能把这些条件压缩成无先验的一般语言能力生成。

### 3.2 噪声 ViT：重新寻找闲置单元，写入条件门控偏移

实际程序 `gate3_lower.py`，SHA256 `3c1cebc35ef05b3bc4552a556319509dfac240a4cce5bdc07acbda6c2f0d5946`，session `sc918e11dceef637a`，270 行完整源码已读。

`update` 先按实际 layout 重建 NumPy ViT 前向，并用八个旧输入核对参考前向，误差超限就返回空更新。它根据新旧图像局部残差估计噪声，合成四批噪声图与多个干净增广批次；对 clean/noisy 激活均值及协方差做特征分解，寻找能区分两域的方向。在候选 block 内，用激活标准差乘下游列范数评估单元，选低使用单元，先将旧均值贡献折入 bias，再用两条 GELU 构造有饱和区间的门。

门控位置不是不加计算的常数：程序对数个早期 block 及中间 block 做虚拟激活注入，比较无标签 KL，重新运行前向。权重范数还可以触发最多 400 次缩放检查。它没有目标标签梯度，但有明确的前向、统计、特征分解、搜索和合法性成本。低使用度来自这些 clean 样本，不能证明该单元对所有旧任务都不重要。

### 3.3 低对比度 ViT：无标签的激活目标拟合仍是拟合

实际程序 `k145_gated_b2_r6_orig_targets.py`，SHA256 `207b312d4295895e5fed63699f908c9560015e1a8b9ad362935181148dd8495b`，session `s760cb52ce82fb937`，270 行完整源码已读。

它先把 patch filter 的去均值部分乘以 1.45，然后从旧图像构造低对比度配对。目标不是外部类别标签，而是**未编辑父模型在对应干净图像上的 block 激活**。`gated_correction` 对配对残差做 ridge 型特征分解求解，再 SVD 截取 rank 6，写入八个低使用 MLP 单元及偏置，形成选择性修正；范数条件可触发 80 次调整。`FLAG_FRAC=None`，因此文件里另一个 flag 构造函数在这份保留程序中并未被调用。

这支持“目标网络无 BP 的低秩局部修正”，不支持“完全没有目标、没有拟合、没有教师信号”。父模型自身的干净激活就是连续目标，生成这些目标也需要计算。Hepta 可以借用这种局部配对思想，但必须把真实配对输入、父模型身份和目标取得方式作为候选来源，而不是只保存一个声称是 dataset 的摘要。

### 3.4 BabyAI：符号环境知识与整条示范轨迹驱动电路构造

实际程序 `pickup_blockfwd_v2.py`，SHA256 `aab4dc7a8fc45aab6fdd2a78077315d6f5e5204368ae001688e48f84d2acfbcd`，session `s2502912e3f1b2c04`，470 行完整源码已读。

程序不是从八个孤立动作凭空学会开放世界行为。`policyskill.experience` 给出八条示范 episode 的全部步骤、动作和时间位置；`data/e14.py` 的环境是完整符号网格，layout 直接说明颜色、对象、指令词和动作意义。程序读取每条示范最后动作，推导完成动作为 pickup；把 pick/up 的词向量复制为 go/to，以复用原导航；用 SVD 正交补构造颜色/类型/朝向判别函数；在低活动通道中安装目标面对检测及前方阻挡检测，路由到已有 head。

它还合成 4,000 个房间状态、运行 300 个原策略 rollout 来选择单元，再合成 1,500 个面对目标状态确定 action margin；最后运行三组 300 episode 的诊断。代码中的环境转移、目标面对条件和 action 语义是明确可读的外部任务知识，不能归因于权重编辑本身从零发现所有因果规则。正常部署时这些构造程序不必继续运行，但构造成本真实存在。

## 4. 审计结果不是准入证明；A.11 是必须保留的反证

[`audit/__init__.py`](https://github.com/Gen-Verse/WeightCode/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/audit/__init__.py) 明确它是静态近似分析，verdict 是报告字段；标签污点、动态代码和隐式来源的覆盖有边界。更直接的执行顺序在 [`harness/finalize.py`](https://github.com/Gen-Verse/WeightCode/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/harness/finalize.py)：`finalize_session` 先 `write_final`（约 668 行），再写 selection（约 699 行），随后 `run_audit`（约 700 行）。审计 `VIOLATION` 不自动改写已选 final；审计基础设施 error 才在记录完成后抛出 `AuditUnavailable`。

这不等于作者隐瞒问题，也不等于所有最终产物违规；它意味着 Hepta 不能把这里的 `final` 或 `audit=CLEAN` 直接升级为分布式“已证明无 BP / 已授予训练或奖励资格”。若把方法产品化，必须明确采用何种更新 profile、哪些原语允许、实际来源和保持条件怎样独立验证。

论文 [A.11](https://arxiv.org/html/2611.25476v2#A11) 主动说明三次探索会话使用主协议不允许的无标签有限差分，静态审计未识别，后续人工源码审查才发现，且从主协议证据中排除。另一次受墙钟期限影响的扫单元只处理 524/688 单元，后续轮依赖记录下来的那个父状态。**这组限制应随结论一起保留，不能把探索结果混成主协议的统一复现证据。**

## 5. 成本必须按生命周期分开

源码能确认已有网络使用常规梯度预训练：`models/train.py` 有 Adam 与 `loss.backward()`；`train_scan.py` 与 `models/e14_policy.py` 有 AdamW/backward；BabyAI 训练脚本用既有任务专家示范。LLM editor 本身也已是外部预训练系统。方法省去的是这些具体更新程序对目标网络的 BP，不是此前所有学习成本。

完整比较至少应分别计量：

1. **父模型与编辑器准备**：原网络训练、LLM 训练的摊销、模型导出、layout、参考前向及数据构造。
2. **程序发现**：LLM tokens/API、被放弃程序、诊断 forward、消融、统计、分解、候选反馈与保持检查。
3. **一次程序应用**：读取实际父权重、重建目标/统计、重新定位单元、求解、量化/导出和 hash。
4. **资格与发布**：独立 task/retention evaluation、sealed 数据管理、旧能力和完整父状态核对、存储与传播。
5. **稳定部署**：保留原模型图而只换数值，可省去构造程序和外部 LLM 的逐次推理；这与前四项总成本不同。

例如 `harness/runner.py` 的编辑器与预算、`launch.py` 的实际会话执行、`harness/program.py` 的执行墙钟、`program_driver.py` 的一次更新协议均应计入。可重放的虚拟时钟解决某些可重复性问题，但不能把真实主机运行时间变成免费或证明既往墙钟依赖执行相同。没有本次等质量端到端计时，就不能宣称其训练总时间一定优于 BP，也不能用“无梯度”作为低成本代理。

## 6. 跨五个网络复用的对象是程序，不是通用同一增量

主文的跨网络实验限于同一 ViT-Lite 架构的不同训练实例，并为目标模型提供其自身经验；同一源码重新运行、重新决定位置和数值。论文的直接增量复制对照明显更弱。这里说明**算法可重定位**，不能推导任意架构、tokenizer、特征空间或 head generation 的可交换权重。

源码对这一界限更具体：[`harness/transfer.py`](https://github.com/Gen-Verse/WeightCode/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/harness/transfer.py) 为目标模型准备其实际 weights/layout/forward/experience。若数值超出更新限制，`_child` 还允许产生明确标为 `within_limits=false`、`readout_child=unbounded` 的诊断读出；这不能误当受限部署准入。其迁移评估采用特定 dev 路径，不能把一个 `status=ok` 当成所有 sealed 保持门已通过。

应用的 [`application/bundles.py`](https://github.com/Gen-Verse/WeightCode/blob/297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/application/bundles.py) 则专门绑定 ResNet-18 adapter、输入契约、标签顺序、dtype/shape 及真实参数/缓冲区 hash。这样的显式兼容域值得 Hepta 保留。直接迁入 Hepta Q24 算子时，还须另证舍入、溢出、layout 与 reference-forward 的对应；NumPy/torchvision 的有限浮点 parity 不提供这个证明。

## 7. 连续与并发编辑：旧保持条件必须成为当前约束

论文 §4.4 提供直接反例：为原始 W0 写的 contrast 程序在 noise 更新后的 W1 上重用，会回收在 clean 样本上看似闲置、实则承载 noise gate 的两个单元，破坏 1,224/4,000 个 noisy check；81% 损失归因于该回收。为 W1 重新设计并纳入旧条件检查的程序能够绕开旧门。**这不是所有程序必败的结论，而是“同架构、clean 低使用、更新各自有效”不足以支持安全串行或并发组合的具体反例。**

由实际源码可以得到 Hepta 所需的最小合同：父 artifact/参数版本变了，就重新取得或重验相关表示与单元选择；保持集必须包含先前安装的能力域；两个候选共享父模型也不能各过一次门后盲目相加。最终联合候选必须在实际应用后的全体值上重新检查 task gain、原能力损失与资源约束。该建议不要求重做所有模型，也不把有限保持集说成全知识保留。

不同客户端若只交换本地 Gram/moments，还欠同一输入/同一表示对齐、跨 Cell 交叉项与父版本兼容；WeightCode 本身未提供这些分布式合并合同。它的程序重定位也不能取代 Hepta 当前的 manifest、withdrawal、current-read-set、真实用途和候选 CAS。

## 8. 保持、私有测试与推理独立性的准确含义

`harness/finalize.py` 对 held-out check 分数进行选择；`evalkit/sealed.py` / `sealed_finals.py` 则校验冻结 manifest、使用注册记录及文件锁避免随意重复读取 test。`application.editor.Application.finalize` 是另一个应用发布流程：先冻结更新，验证 NumPy/torchvision 指标与保持门，失败可返回 base。它们各有实际用途，不应把 check、selection、sealed test 与 application release 混成一个口径。

这些控制可以减少研究中反复窥探测试集，却不是对恶意客户端的通用加密证明，也不能证明教师标签正确、用户来源授权、前瞻收益或奖励公平。保留有限 old 样本指标并不等于全部知识不退化；附录的新能力压力例还展示了“安装单独功能”与“进入原组合计算”可以分离。

“推理独立”在已成功导出并固定的 child 网络上有清楚含义：同一模型图用修改后的参数执行，新能力不依赖逐请求调用编辑器。它不意味着建立程序、生成目标、持久发布或后续编辑不再需要外部系统，更不意味着所有生成程序均已被证明与目标执行后端等价。

## 9. 对 Hepta 的具体可复用部分与仍开放部分

| 可直接作为工程依据 | 必须同时绑定 | 本次没有证明 |
|---|---|---|
| 先用可读程序定位现有表示，再写入局部 gate/low-rank correction | 实际父参数、layout、输入配对、目标来源及有限保持域 | 任意新表示、任意任务都能在低使用单元中构造 |
| 保存更新程序而不仅保存 delta；换父模型重新计算 | 兼容 profile、实际输入/目标模型 hash、完整更新限制 | 不同基础模型的数值 delta 可直接合并 |
| 由允许的代数原语产生无 BP 更新 | 原语的真实 Q24/浮点语义、资源界和拒绝条件 | 无 BP 自动更便宜、全部 BP 可被替代 |
| 把旧能力检查纳入每次候选采用 | 当前父状态与 prior capability 来源、联合候选实际值 | 有限 retention 等于保全所有知识 |
| 已部署 child 使用原图推理 | 真实运行时/编译后端及导出内容一致 | 构造/搜索/评估成本为零 |

对现有 Hepta，优先顺序应是把真实普通会话输入、可用教师动作、当前 Replay/训练用途、实际特征与父 artifact 接成一个可拒绝且可冷恢复的路径，再在它上面尝试明确窄 profile 的更新。用户更多、Cell 更多本身不会提供缺失的表示、标签和反事实效用证据；程序化权重构造可以作为新的候选生成器，而不能替代这些既有 owner 和验收边界。

## 10. 审阅状态

* 51 份官方固定 Git 源文件的字节/Git blob/size 已核；四份作者保留程序的 hash 和完整源码已读，未执行。
* 论文官方 v2 全文可读；本文涉及的主协议、连续编辑及 A.11 边界按该版本，代码时间和论文时间分列。
* 没有模型、训练、benchmark 或私有评估复现。静态循环计数不是性能测量；程序无 BP 的局部源码判断不是全会话机器证明。
* 原获取失败与后来成功的固定来源保留；没有把 CLI ridge 示例、超预算诊断 child、探索有限差分会话或 selection 结果混写为主协议整体资格。
* 对 Hepta 的接线和验收建议是本次独立分析，尚无新增 production API、模型运行或训练收益交付。

# 固定协议：S32 监督生成提案与持续候选训练

日期：2026-12-19。协议标识：`ndu-supervised-candidate-s32-v2`。
状态：本轮固定的方法与源码草案；自然数据结果未运行，不预填通过率。旧实验、完成约束实验与其所有负结果保留。

## 1. 已观察问题及本轮变量

已读 `neural_media_model.py`、`COMPLETION_CONTRACT_ZH.md`、`completion_verification.json`、实际 codec/tree/worker 源码。完成约束实验的保存记录为：16 个 CE 门通过、16 个内容门失败；三 gated 臂各 4 次 hold；ungated 臂 4 次 commit。每个 gated 臂只有 1 个不同 proposed checkpoint，说明确定性 hold 后重复生成同一候选。固定 μ 的实际文本质量均为 0，结构合法不构成语义完成。

本版本保持 codec、目标、fixed μ、严格 CE 门、每模态实际内容严格提升门、四个原臂、每臂四个提案、8 train/8 eval 不变。只改变提案训练与候选生命周期：每次提案先做固定 32 个便宜的四 head 监督步骤，再做原来的 1 个 NDU 步骤；hold 后保留 candidate 训练进度，selected 只在原规则允许时改变。

## 2. 为什么一次 soft-NDU 步骤很难改变实际文本

文字头是 64 个位置、每位置 257 类的独立 logit 头，EOS=256。初始 EOS bias 为 0.5。以其余 logit 为 0 的局部参考点计算，分母为 `Z=256+exp(0.5)`，正文目标概率 `1/Z`，EOS 概率 `exp(0.5)/Z`。长度 L 包括 EOS 时，平均 CE 为

`ell = log(Z) - 0.5/L`。

L=10..25 时 ell 约为 5.50..5.53，`q_text=1/(1+ell)` 约为 0.153，导数绝对值 `(1+ell)^(-2)` 约为 0.0234。text 为唯一最小模态时，joint quality 对 text quality 的导数是 5/8。因此终端路径中 CE 的直接系数为

`exp(fee-joint_quality) * (5/8) / (1+ell)^2`。

在当前 numeric quality 约 0.94/1.00/0.94、固定费用 10/64..19/64 的局部尺度下，该系数约为 0.011..0.013，即直接 CE 梯度的约 1/90..1/80。完整 NDU 梯度还包括 policy、状态和反馈变化；这里没有把该系数冒充完整实测梯度。

冻结 hidden state、只观察一个正文位置的 bias 更新时，直接 CE 的一次步长 eta 更新使 target-EOS gap 增加

`eta * (1-p_target+p_EOS) / L`。

eta=1/8 时，跨越初始 0.5 gap 的线性化步数约为 `4L`，即 40..100；上述 NDU 直接项的同类尺度为数千步。它是局部尺度估计，不能当作任意全网络优化的严格迭代下界。若该位置目标类别在不同训练 context 间冲突，平均梯度还会相互抵消。

在固定 h 的线性 head 上，改变两个类别间 gap 至少 m 所需的参数 Frobenius 范数满足

`||Delta W_aug||_F >= m / sqrt(2*(1+||h||^2))`。

这来自 gap 对两个权重行的线性泛函范数。已保存 P06_02 初态的 `||h||^2=0.007009966332375705`。因此 head-only 跨 0.5 gap 至少约需 0.352 的更新范数；一次全局范数至多 0.125 的步骤，在该冻结 head 子问题中最多移动 gap 约 0.177。完整网络更新还会改变 h，这个局部结论不直接约束它。

新的 UTF-8 构造器禁止首 EOS，却允许合法前缀后的 EOS。因此它解决了空字符串和编码合法性，后续位置仍有 EOS margin。内容门只要求平均质量严格增加，不要求一次完成全文；首字节只要变为与 target 对齐的字符也可能获得正增益。因此后续诊断应测量 target-vs-winner、target-vs-EOS 的训练 margin，不能把全部失败都归因于 0.5。当前固定 S32 源码只记录 loss/norm/scale，尚未实现或产生这些 margin 记录；正文所列 margin 数值为声明参考点的解析计算。

## 3. 本轮固定提案算法

### 3.1 两份模型状态

每臂维护 `selected` 与 `candidate_state`。二者初始均为原始初始化模型的独立副本。

1. 从 `candidate_state` 复制工作候选，构造下述训练缓存。
2. 在工作候选上执行恰好 S=32 个 head 监督步骤。
3. 在该工作候选上执行原 `propose(..., factorized)` 的恰好 1 个 NDU 步骤。
4. 保存完整提案，用原真实序列化树和原双门与 `selected` 比较。
5. 原 gated 臂只有双门通过才更新 `selected`；ungated 仍按原无条件 commit。
6. `candidate_state` 始终更新为刚保存的提案。因此下一轮从已训练候选继续，即使上一轮 hold。

四轮共计 128 个监督 head 步骤和 4 个原 NDU 步骤/臂。没有早停、成功后加跑、失败后扩大步长、额外候选搜索或修改 gate。被拒 candidate 不作为 selected 执行；它只是离线训练副本。下一次提案会先复制 candidate，避免原地改动已经接受的 selected。

### 3.2 固定 μ 与缓存的精确对应

每个 context 的 μ 仍为全部 73 条规范路径的均匀分布，与 policy count 无关。对某一模态，其最终 payload 来源有 19 个位置：

| Head 来源 | 个数 | 每个来源在 73 个终端中的次数 |
|---|---:|---:|
| 初始 h、innovation=0 | 1 | 43 |
| 初始 h、innovation=-1/+1 | 2 | 7 |
| 八个一层实际反馈状态，各 innovation=-1/+1 | 16 | 1 |

总次数 `43+2*7+16=73`。初始项的 43 来自立即停止 1、第一步为其他模态后停止 6，以及两步均为其他模态 36。第一步更新本模态的每个 sign 最终保留 1+6=7 次。

每次提案开始，仅使用当前 candidate、input embedding 和 mask 重建 8 个一层实际 feedback 状态。按当前 codec 真正序列化、decode 和反馈，每个 context 需要 8 个 first-step head；全训练 cohort 共 64 个。提案缓存函数不接收 target、context ID 或 evaluation。缓存的 19 个私有 head 输入仅由这些公开运行状态及声明的 innovation 构造。

每个模态使用相同的 152×16 缓存设计矩阵；目标及变长标签 mask 只在后续训练损失函数进入。32 个小步固定该缓存，仅改变四个 head 的 weight/bias；adapter、flow、policy 冻结。缓存 state 对这些 head 更新的反馈变化由最后重新构造的实际树和原双门检查，不宣称 cached loss 是实际离散目标的全梯度。

### 3.3 监督目标与数值步骤

正文和 EOS 使用原训练 target，忽略 target EOS 之后的 padding。每条目标序列先按 L 平均 token CE，再按上表 μ 权重及 8 contexts 平均，得到 `L_text`。不经过 `1/(1+CE)`。

三个 numeric head 沿现有 normalization：image/video 使用 `target/127.5-1`；audio 使用 `target/32768`。各模态对元素平均平方误差除以 4，再按同一 μ 平均，得到 `L_image,L_audio,L_video`。

固定目标：

`L_head = L_text + (L_image + L_audio + L_video)/3`。

这是 proposal 的监督辅助目标，最终评价仍使用旧 codec 后的真实质量和旧 NDU，不改变评价尺度。每步使用原 eta=1/8，八个 head 参数块的合并梯度 norm cap 为 1；更新后逐参数 clamp 到 [-4,4]。所有 tensor 均为 CPU F32，梯度范数的累加沿原 F64 约定。无新 RNG、无 optimizer 动量、无新模型或数据下载。

实现将 text logits 批处理，并只计算本训练集最大监督长度所需的前缀行；所有 inference 位置仍保留原 64×257 架构。numeric 三头拼为一次 batch linear，再分别采用其固定元素权重。每步只有两个大矩阵乘法/对应权重梯度，无 Python 逐像素循环。

## 4. 信息、证据与比较范围

只允许 8 train packets 进入缓存与监督损失。evaluation 仍在全部 16 个提案结束后运行，结果不能反馈到 S32、步长、权重、proposal 排序或 gate。已公布的旧 eval 作为重复使用的研究 benchmark 记录；向总体外推或正式确认泛化还需要冻结算法后的新独立参与者数据。

每个 proposal 保存 selected 参考 SHA、candidate 训练起点 SHA、缓存 SHA、实际 cache emission 摘要、32 个 loss/norm/scale 的简短数值记录、原 NDU proposal 元数据和最终完整 checkpoint。不逐步序列化 812,736 个 head 梯度，避免把日志变成主要训练成本；明确 `head_gradient_arrays_saved=false`。

原四臂可比较统一 S32 proposal 下的 joint、factorized、static 和无门执行差异。相对于旧单步版的提升包含新增监督训练、候选累积和更多计算，不能单独归因为 NDU，也不能宣称训练加速。

建议另建一个预先固定的纯监督配对 control，保持四个主臂不变。它每提案同样做 32 个缓存 head 步骤，再做 1 个完整 soft-state 图上的固定 μ 直接生成监督步骤；不使用 NDU、费用或 policy 重新加权。使用同样 4 提案、初始化、数据、双门与资源上限。该 control 的完整图可匹配原 NDU 的 forward 路径数和大模型参数范围；仍须报告实际 CPU、wall 和峰值内存。若仅运行 32 个 head 步骤的 control，应明确它是相同监督曝光量的比较，不能称为精确相同计算量。

## 5. 局部可解 head 编辑的后续位置

固定缓存设计矩阵 `X=[private_h,1]` 后，可对每个位置/模态求带权 ridge 修正：

`Delta B = (X^T D X + lambda I)^(-1) X^T D (T-XB)`，lambda>0。

使用线性求解而非显式矩阵逆。text 的 T 可定义为预先固定的目标类别 margin logits；不同序列长度需要逐位置的监督 mask。numeric 可使用裁剪后的 inverse-tanh 目标，但这改变了回归 surrogate，须声明裁剪及其边界偏差。

该问题只有 17 个输入坐标，可共享小矩阵分解。它能避开普通梯度对小 feature 尺度的缓慢移动，但并不保证实际 byte 质量：不同 context 的 feature 可能近似重合，目标可能冲突，[-4,4] 参数界也可能使插值不可行。应报告设计矩阵秩、最小奇异值、残差、更新范数和实际 decode；不能以对训练 target 的代数拟合代替外部泛化。

本次 S32 运行不混入 ridge 候选，也不根据结果选择两种 proposer。ridge 是另一个将来可固定的独立方法比较。

## 6. 工作量、内存与时间

四臂四提案仍产生原 16 个完整候选、224 棵评价树、28 次 strict batch、4 次 oracle 和 128 份代表媒体。新增工作固定为：

- 512 个监督 head 梯度步骤。
- 16 个训练缓存；共 1,024 个实际 first-step head emission/codec decode、1,024 个本地 flow advance、128 个本地 initial-state 运算。没有新的 foundation encoder forward。
- 每步 152 个状态×4 个 head，共 311,296 次 head 示例预测。它们是训练 tensor 预测，独立于实际序列化 emission 数。
- 原实际序列化 head/decode 总数从 17,024 增为 18,048；实际评价树的 policy/leaf 计数保持原值。

本训练 cohort 的最大目标长度连 EOS 为 25。批量 text logits 为 152×25×257，占约 3.91 MB；numeric logits 为 152×31,360，占约 19.07 MB；numeric target 仅 8×31,360，占约 1.00 MB。权重、梯度、loss 中间量和 autograd 另外计入，Torch allocator、BLAS 工作区与 runtime 基础占用不能从这些张量尺寸直接推断。本设计预期远低于 1 GiB 的主要张量量级，但实际峰值必须由正常 runner 测量。

按显式矩阵尺寸计算，监督部分每步 forward 至多 91,893,120 次 scalar multiply-accumulate；512 步约 470.49 亿次 MAC。权重梯度为同一量级，因为缓存输入不求梯度；合计约 940.99 亿次 MAC，另有约 5 亿个 text-softmax 元素、numeric pointwise、norm 和 clamp 工作。这是操作计数，不能转成未经测量的运行秒数。

不声称旧 480 CPU 秒/600 wall 秒必然够用。normal runtime 的已有资源限制保持为真实限制；超时/内存失败保留全部已有前缀与实际成本。源码逐 context、逐监督步检查 cooperative deadline，硬限制仍由正常 supervisor 执行。协议不会因结果不理想而扩大 S32、轮数、资源或搜索次数。

## 7. 本轮解析与源码检查记录

采用正文参考 numeric quality=(0.94,1.00,0.94) 的独立标准库计算：L=10 时 ell=5.501597111714、q=0.153808361671、直接 CE 线性化跨 gap 步数39.8995；L=25 时 ell=5.531597111714、q=0.153101911048、对应99.7488。两端深度的 joint CE 直接系数分别为0.01095478..0.01260887与0.01085917..0.01249883。它们是声明参考点的解析值，不是实际神经梯度测量。

已独立枚举全部73条控制/innovation路径，四个模态的来源次数均为 `[43,7,7,1×16]`，总和73。head-only 范数下界与一次最大 gap 分别核算为0.352320669140和0.177395212584。

工作源码副本为 `neural_media_model.py` 与 `neural_media_worker.py`，旧源码没有被替换。两份新源码已经 Python AST 解析；本地环境未安装 Torch，尚未执行神经计算，因此实际 runner 的运行/数值核验仍是待完成步骤。

worker 将 `source_candidate_sha256` 与 `selection_reference_sha256` 分开。proposal 还保存 S32 后、原 NDU 步骤前的 `ndu_gradient_source_checkpoint_sha256`；该中间 checkpoint 只计算身份，不另占一个输出文件。其16次完整参数序列化/哈希合计52,935,872字节，纳入新的工作记录。缓存调用、监督 loss/梯度更新、训练 head 示例及中间参数哈希都按执行进度计数，异常时保留已完成部分。

复核补充：每条监督 trace 的 loss/norm/scale 在该步骤更新之前记录。第32条对应已经完成31步的工作模型，不是完成32步后的 loss。本次冻结运行不加入 margin 记录补丁；实际训练进展以已记录的 trace、原双门和实际输出评价为准。

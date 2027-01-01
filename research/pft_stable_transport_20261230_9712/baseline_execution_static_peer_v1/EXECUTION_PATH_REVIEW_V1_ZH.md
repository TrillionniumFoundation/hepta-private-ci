# 三个编辑基线的实际执行路径：反向传播、稀疏表示与成本边界

## 1. 审阅结论和证据范围

本报告固定读取 Root 的 SOURCE_LOCK_V1 中 AlphaEdit、StableEdit、MEMOIR 官方仓库版本，只审源码及配置，未安装或运行基线、未读取模型或数据、未测时，也未观察编辑成功率、性能或遗忘。

三条关键路径都含反向传播：AlphaEdit 用 Adam 优化隐藏目标向量；StableEdit 在生成 keys/value-gradient 缓存时调用交叉熵 backward；MEMOIR 训练完整形状的残差权重矩阵时调用 backward 与 SGD。AlphaEdit 的最终矩阵求解、StableEdit 的缓存后求解可以没有新的梯度调用，但这不使它们的目标/缓存生产成本消失。缓存命中和冷启动必须分别报告。

MEMOIR 的“稀疏”指被保留的激活坐标与梯度支持等结构。所读实现将零填充后的普通稠密张量传给完整形状的 F.linear；不能仅据零值比例声称调用了稀疏矩阵内核。关闭残差的普通 eager 分支同样先求 F.linear，再产生相同形状的全零输出。真实设备执行、编译消除、时延和总 FLOPs 均未在本审阅中测量。

本报告纠正的是比较时的执行口径，不把“无 BP”强加成这些作者自己的论文主张，也不由这些事实推断某方法质量较差。当前研究的固定 body/三行 head/条件参数场与官方 GPT-J 内部 MLP 编辑不是同一可编辑函数类，现有小模型耗时不能直接构成对这三个基线的速度比。

阅读覆盖如下，所有源的完整字节已与锁定 SHA256/大小核对；“取得全文”不等于“全文审读”。

| 来源 | 完整审读 | 定点审读及未覆盖 |
|---|---|---|
| AlphaEdit | AlphaEdit_main.py 1–228；compute_z.py 1–278；GPT-J JSON 全文 | evaluate.py 175–218、420–449，包括 get_project；未审全 evaluate 或传递依赖 |
| StableEdit | editor/stableedit.py 1–245；nets.py 1–194 | 未全文审 BaseEditor、TracerDict、util.cross_entropy 或完整训练/evaluation 调度 |
| MEMOIR | MEMOIR.py 1–555；GPT-J YAML 1–21 | 未审全部 EasyEdit 入口、实际 checkpoint/dtype/编译配置或背景特征文件 |
| PyTorch | 官方 SGD 文档相关算法和 zero_grad 语义 | 固定 v2.9.1 sgd.py 的构造、_init_group、step、调度、single/foreach 分支；不是基线已安装版本证明，也未审 native kernel |

所有固定 commit、blob、UTF8 字节数、SHA256、阅读区间、官方链接见 REVIEW_SOURCE_IDENTITIES_V1.json。公共包不复制第三方源码。

## 2. AlphaEdit：目标优化与最终权重求解应分开记账

固定 commit：b84624f44dfe8fc6cd9e41df916c44124a0c46dc。

### 2.1 compute_z 的确执行反向传播

[compute_z.py](https://github.com/jianghoucheng/AlphaEdit/blob/b84624f44dfe8fc6cd9e41df916c44124a0c46dc/AlphaEdit/compute_z.py#L83-L189) 中：

- 83–110 行构造可求梯度的 delta，并通过 hook 把它加进目标层输出。
- 113–114 行为 delta 建立 Adam，同时关闭模型参数的 requires_grad。这意味着优化变量是隐藏目标修正，不意味着不构建通向 delta 的反向图。
- 117–169 行循环进行模型前向、目标损失与 KL/正则项计算。
- 175–179 行存在提前停止；最后一个循环编号也在 backward 之前退出。
- 182–189 行执行 loss.backward、优化器 step，并限制 delta 范数。

[GPT-J 配置](https://github.com/jianghoucheng/AlphaEdit/blob/b84624f44dfe8fc6cd9e41df916c44124a0c46dc/hparams/AlphaEdit/EleutherAI_gpt-j-6B.json#L8-L13) 设 25 个循环、学习率 0.5。因此单次未命中缓存的 compute_z，在这段循环内最多有 25 次模型 forward、24 次 backward/Adam step；实际可因提前停止而更少。这个上界不包括外部表征抽取、背景统计、上下文生成、层间求解和评估，不能当作已经观测到的实际次数。

同一配置的 v_weight_decay=0.5 在 compute_z 165–167 行进入显式目标正则；它不是这里传给 Adam 的 weight_decay 选项，不应与下文 MEMOIR 的优化器衰减混为一谈。

### 2.2 缓存、统计与求解各有工作

[AlphaEdit_main.py](https://github.com/jianghoucheng/AlphaEdit/blob/b84624f44dfe8fc6cd9e41df916c44124a0c46dc/AlphaEdit/AlphaEdit_main.py#L60-L148) 的 60–104 行先尝试读取 v_star 缓存；未命中才调用 compute_z。110–129 行仍抽取 keys 和当前表征，130–139 行求解矩阵并写入权重，146–148 行再次抽取 keys 来更新累计统计。缓存命中能改变当前调用的工作量，不等于缓存生产从未发生。

同文件 154–189 行读取/生成层统计；209–228 行的上下文模板缓存未建立时调用生成函数。配置请求 wikipedia、100000 个 mom2 样本、float32 统计，这是配置预算/来源，不是本审阅确认处理过 100000 条。

### 2.3 GPT-J 的 2e-2 是小奇异值筛选，不是精确零空间断言

[evaluate.py 的 get_project](https://github.com/jianghoucheng/AlphaEdit/blob/b84624f44dfe8fc6cd9e41df916c44124a0c46dc/experiments/evaluate.py#L426-L443) 对 get_cov 返回的矩阵做 SVD，保留严格小于阈值的奇异方向，再构造正交投影。GPT-J JSON 25 行把阈值设为 2e-2，26 行另设 L2=10。

因此在这份实际配置中，被保留的统计奇异值可以正而非零；奇异值正好等于阈值时被排除。“小谱方向”可用于控制相应经验二次量，但不能直接改写成对所有旧 hidden 的精确湮灭，更不能直接推出总体保持或原生逐位输出不变。是否存在可接受的小谱泄漏、累计编辑影响和有限精度误差，应由绑定统计矩阵、误差界及实际评估分别判断。

## 3. StableEdit：缓存中包含梯度；key 与 value 的变换不同

固定 commit：be5769232cf5ba160d8f011dfb9a6d0b5a2a6470。

### 3.1 真正的缓存生产路径

[editor/stableedit.py 的 cache](https://github.com/MINE-USTC/StableEdit/blob/be5769232cf5ba160d8f011dfb9a6d0b5a2a6470/editor/stableedit.py#L162-L204) 在 178 行进行模型前向，180 行调用交叉熵结果的 backward；188–198 行取出 traced keys 与 values_grad、转为 float32、更新统计并写缓存。这足以确认该生产路径有 BP；本报告不据此猜测所有模型参数是否都可训练、各层图的准确 FLOPs，或未读 TracerDict 的全部行为。

[predict_param_shifts](https://github.com/MINE-USTC/StableEdit/blob/be5769232cf5ba160d8f011dfb9a6d0b5a2a6470/editor/stableedit.py#L68-L117) 在 80–88 行读取两类缓存，91–105 行分批构造归一化特征及 pseudo value，108–115 行使用原 hidden_states 的 Gram 加正则项求解。把这里的 solve 单独测时是有效的“缓存后求解阶段”指标，不能代表完整编辑成本。

### 3.2 key 标准化不是 key full whitening

[nets.py 的 RunningMeanStd](https://github.com/MINE-USTC/StableEdit/blob/be5769232cf5ba160d8f011dfb9a6d0b5a2a6470/nets.py#L12-L113) 给出清楚的分支：

- update 的 43–56 行累计逐坐标方差和 value 的完整协方差；注册 cov_key 缓冲并不等于此路径实际对白化 key 使用了完整 key 协方差。
- label 为 stable、mode 不为 train、v_dim 非空且样本计数 n>v_dim+1 时，95–103 行对完整 value 矩阵做 eigh，并对特征值施加最小 1e-6 后构造逆平方根。
- 同一分支的 key 用逐坐标均值/标准差变换；value 用均值平移后的向量乘完整逆平方根矩阵。
- train 分支、样本不足分支、original 分支走逐坐标标准化。

editor 在 57–62 行把 config.editor.RunningMeanStd_mode 传给 label；所选两份文件没有固定这一配置的全部运行值。因此正确表述是“存在且在相应门满足时执行的 value full-whitening 路径”，而不是声称本审阅观察到了一个具体运行必定进入此分支。特征值裁剪和统计归一化也意味着不能无条件把变换结果称为经验协方差严格等于单位阵。

完整 value 协方差、特征分解、稠密 solve、缓存读取/写入都是潜在成本组成，不能只统计模型 BP；源码未给出本审阅可用的实际时间或跨方法加速倍数。

## 4. MEMOIR：稀疏激活、稠密算子与持续残差权重

固定 commit：0f6e9b71059aa4421f7745afd2743368a94a82b3。

### 4.1 训练的是残差矩阵，仍经过 CE backward

[MEMOIR.py](https://github.com/qym7/MEMOIR/blob/0f6e9b71059aa4421f7745afd2743368a94a82b3/easyeditor/models/memoir/MEMOIR.py#L177-L277) 在 185–186 行切换训练并开放 new_weight；209–213 行首次循环建立 SGD，只优化该残差矩阵，weight_decay=1e-5。216 行调用包含模型前向和目标 token CE 的损失函数；227–238 行依次清梯度、backward、梯度裁剪、step。提前停止在本轮 forward 后、backward 前检查。

[GPT-J YAML](https://github.com/qym7/MEMOIR/blob/0f6e9b71059aa4421f7745afd2743368a94a82b3/hparams/MEMOIR/gpt-j-6B.yaml#L6-L20) 设学习率 1.0、最多 70 轮、编辑第 21 层 MLP fc_out、top_k=4096、相关门限 0.46、mean_decentered 特征聚合，背景特征保存模式关闭。70 是该循环预算；没有测得实际运行了 70 个 step。

### 4.2 mask 未缩短 F.linear 的矩阵维度

[Adapter 的实际 forward](https://github.com/qym7/MEMOIR/blob/0f6e9b71059aa4421f7745afd2743368a94a82b3/easyeditor/models/memoir/MEMOIR.py#L405-L540)：

- 459–478 行按第一条样本选活动坐标，当前批共享该 mask；训练时记录 mask。
- 481–512 行在推理时与已存 mask 比较 overlap，并可能采用最佳匹配的旧 mask。
- 520–528 行建立与 x 同形状的零张量，填入所选坐标，然后把它和完整 new_weight 传给 F.linear。所读代码没有把权重压缩成仅活动列，也没有在此转换成稀疏存储。
- 513–518 行判定为无关时，先求 F.linear(x,new_weight)，再用 zeros_like 生成返回值；456–457 行的背景特征保存分支同理。
- 539 行还需要 original_layer 的输出，两路相加。

这说明“零坐标多”与“实际使用稀疏 GEMM/跳过残差 GEMM”是两件事。对通常 eager Python，函数实参先求值，因此不能把无关分支记成没有该 F.linear 调用。若另有 compiler 优化、不同 backend 或改写实现，须单独锁源并验证，不能从此文件自动推定。打印的 sparsity 数字来自 x_hashed==x 的均值（524 行），也不直接等于硬件跳过的乘加比例。

### 4.3 mask 外旧非零列：一个有条件的衰减推论

323–325 行只在 adapter 初始化时把 new_weight 置零，后续 edit 没有逐次重新置零。362–364 行开放整个张量的梯度，所读 step 后也没有按当前 mask 恢复旧列。因此多个编辑复用同一 adapter 时，先前写入的列可在后续编辑中继续存在。下面的推论针对这一条件，不假定每个外部调用都必然复用对象。

官方 [PyTorch SGD 文档](https://docs.pytorch.org/docs/2.9/generated/torch.optim.SGD.html) 和固定 [v2.9.1 sgd.py](https://github.com/pytorch/pytorch/blob/d38164a545b4a4e4e0cf73ce67173f70574890b6/torch/optim/sgd.py#L84-L150) 确认：参数张量 grad=None 才被跳过；有梯度张量时，weight decay 对整个参数张量加入 L2 项。构造器的默认 momentum 为 0；single/foreach 分支都执行对应的耦合衰减（同文件 320–375、378–470 行）。这是官方语义参考，不是声称 MEMOIR 曾安装或运行此 PyTorch 版本。

设同一次实际 step 中：

1. new_weight.grad 是存在的普通有限梯度张量；
2. 第 j 列在当前所有训练样本的 x_hashed 中为零，故其数据损失梯度为零；
3. 这一列此前非零；使用源码的无动量 SGD、正学习率与衰减；
4. 没有外部 mask 更新器、step hook 或 step 后恢复改写语义。

则在实数算术中，该列的更新是
\[
 W_{:,j}^{+}=(1-\eta\lambda)W_{:,j},\qquad \lambda=10^{-5}.
\]
配置 \(\eta=1\) 时，名义系数为 \(1-10^{-5}\)。梯度裁剪发生在 optimizer.step 前，不会把之后由 SGD 加入的衰减按激活 mask 删掉。

这是从源码和已说明条件推得的式子，不是观测。若本轮提前停止而没有 step、整个 grad=None、该列原本为零、外部包装改变更新，或 dtype 舍入把该小变化舍回原值，就不能据此宣称该存储列发生了变化。即使列确实变化，也不能仅据公式推出回答错误、遗忘程度或性能损失。反之，“本次 loss 的非活跃列梯度为零”本身不足以证明旧非零列严格不动。

对比实验若研究这个问题，应把无 mask 的实际优化器衰减、mask 外梯度、列前后字节、被检旧输入结果分别记录；不能仅查看 loss gradient 就宣布参数保持。

## 5. 对当前研究的直接意义

可从这次静态审阅得到的正面目标是精确定义比较对象：

- “无 BP”应指定完整冷启动目标生产、缓存生产、每次写入、推理的哪一段；冻结模型参数不等于零 backward。
- “低成本”应分别报告统计/背景特征和缓存生产、闭式或迭代求解、写入、路由、正常与拒绝路径、评估以及完整进程成本。
- “稀疏”应分别注明数学支持、存储布局、实际算子输入维度和已确认的执行内核。
- “保持”至少区分旧权重/缓存不变、固定特征下的代数约束、原生 logits 容差、argmax/EOS 和新有限输入行为。三个官方实现的结构本身不能代替这些测量。
- 这些静态结果没有给出任一基线相对当前参数场的快慢、质量或泛化排序。可实际比较的预注册方案见 COMPARISON_PROTOCOL_SOURCE_ONLY_V1_ZH.md，仍未执行。

## 6. 状态

审阅结论：执行口径已可核对；没有针对第三方仓库提交修改，也没有构造新的性能或质量数字。公共交付仅包含本报告、比较方案和来源身份，不包含第三方源码副本。安装、分词、模型/数据读取、梯度计算、solver、基线运行及科学资格均为 0；Git 仅创建未引用对象，分支发布由 Root 决定。

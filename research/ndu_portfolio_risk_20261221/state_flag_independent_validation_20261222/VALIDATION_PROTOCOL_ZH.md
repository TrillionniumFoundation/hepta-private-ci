# 固定 state-flag 编辑的新域验证候选协议

## 状态与问题

SOURCE ONLY；本轮未下载 MNIST、未执行适配器、未导出新 checkpoint、未进行任何新 forward/评分。原 99 个训练集候选及原 `c_accept=0` 保持原样。问题是：旧训练数据事后发现的三个固定编辑，在预先固定的新真实数字域上，相比同 seed 原 checkpoint 的 P 与 q52 指标怎样变化？不据新结果再选 c、预处理、seed、预算或汇总方式。

固定配对为 `(7103,-10,0)`、`(8207,-8,0)`、`(9301,-8,0)`；后两列分别是 edited 与 baseline 的 c。各模型为既有 shared-training STEP600。完整 generator/actor/STEP600 身份从原封存 SOURCE_FREEZE 继承，不能只靠 seed 文件名绑定。

## 数据与适配

1. 只取 MNIST_SOURCES.json 中两个 CVDF test URL。先匹配 TFDS v4.9.3 的压缩长度和 SHA256，再解压。MD5 只是补充公开镜像身份；两个 test 压缩件共 1653419 B。
2. 严格 IDX magic/维数：图像 `(10000,28,28)` uint8、标签 `(10000,)` uint8 且 0–9；拒绝缺失或尾随解压字节。全 10000 行固定原序，不读 train 文件，不按标签、质量或结果重排/抽样。
3. target 是完整 28×28 画布的固定面积平均。在共同整数坐标，原像素区间为 `[2i,2i+2]`，新像素为 `[7a,7a+7]`。令 `h_ai=max(0,min(2i+2,7a+7)-max(2i,7a))`，则每行权重和 7。目标 numerator 为 `sum_ij h_ai*h_bj*pixel_ij`，分母 `49*255`；整数求和精确，随后明确 F64 除法再转 F32。不裁剪、旋转、再居中或试多种 resize。
4. id 为 `2000000+原 test 行号`。每行 `PCG64(SeedSequence([20261220,id]))`：先整数选择 sigma `.05/.2/.4`，再生成 64 个 Gaussian、clip [0,1]，再生成 64 个 uniform，以 `>=.3` 为可见。x 前 64 为损坏像素乘 mask，后 64 为 mask，最后转 F32。次序沿原 data.py；新域、新 id 及固定 NumPy2.3.5 不伪称旧 NumPy1.26.4 的逐字运行重现。
5. 输出 `inputs.npz={x,id}` 与 `targets.npz={target,label,id}`；保存每数组完整身份、sigma、来源和适配器 SHA。模型导出只读 inputs，独立评分才读 targets。准备程序读取原图制作目标，不计作模型评价。
6. 保留作者、来源、CC BY-SA3.0 与缩小/损坏修改说明。新域和 UCI 分表；不称新采集、writer-disjoint、原 UCI IID 或所有研究人员未见过。相同新目标上的 baseline/edit 配对是本轮可比单位。

## 仅两元素的固定导出

从各原不可变快照取 alpha=standard_weight、beta=standard_bias，仅按原 `edit_from_original` 的 F64 次序修改：

`alpha[90,2] = old_alpha[90,2] + c * old_scale[90]`

`beta[2] = old_beta[2] + c * old_mean[90]`

每次从原快照复制，不累积编辑。c=0 不作加零，全部参数逐字相同。非零只允许这两个元素变化；另 287 个 alpha 元素、beta[0:2]、mean/scale、generator 全部逐字不变。导出四个标准 actor 数组，重新载入后核全部元素及 STEP600 绑定；不把额外 raw-weight 派生字段称为只改两元素。

精确实数代数仅在 text-used flag=1 时给 action2 加 c；F64 抵消和矩阵求和仍可造成 root/post-I 漂移。保存实际 logits/probability/q52 counts 差，不能用代数式代替实际数值核对。

## 完整导出和独立评分

共同 batch32、原序 312 个整 batch 加最后 16 行，不 padding、不丢尾部。尾 batch16 是明确不同形状的数值范围。两个 actor 在相同形状上配对。完整 320 叶维持 STOP10/T100/TI100/I10/IT100；TI 图像按新 token j，IT 按旧 token i；合法菜单和 STOP/actor 成本沿原源。

每叶 `G=1[token==label]*(1-weighted_pixel_MSE)`，像素权重 `1+3*target`。先逐叶相乘再期望，不乘边际均值。`R=G-5e-6*C`；逐输入 `J=-log(sum_leaf law*exp(-5R))/5`，再平均输入。不是把全测试集混成一个 CE。并列 mean G、C、R；另报文本正确率及图像误差诊断，不能替代联合 G。

P 是原 F64 softmax 完整树的理想权重。q52 是同一树各节点 rounded CDF 的 2^52 中点格质量，精确整数 cell counts 闭合且叶总量 Q^4。两套完整表都保留，不择优。这仅定义 full-tree batch-layout 的参照律；旧 selected-only 的真实律尚未证明等同，详见接口清单。

固定 3 seed×2 actor×2 law=12 汇总组、6 个 edit−baseline 主要配对；保存逐输入和十类。三 seed pooled 先逐输入平均再作差，保留正/负/零、最差项及失败。逻辑终端项为 6×10000×320=19200000/每种 law，不等于实际 Linear MAC。除 mean J/G/C/R 外不新造择优综合分数。

## 失败与回退边界

身份错、非有限、非法动作、正 P 的 CDF 区间消失均留原失败，不 floor、不改 c、不缩范围。q52 某 batch 失败仍保留 P，q52 标缺失和整批范围；不把整批每个输入都写成已定位缺陷。10000 行不完整就不报完整 q52 平均，不用交集均值代替主表。新域 c=0 也可能失败，不预设成功。

本研究不据新质量采用 checkpoint，也不改旧 c_accept。可预先定义工程回退：edited 的运行前可执行性门失败则尝试原 baseline，baseline 也失败则返回失败，并计两次已发生工作。但它只有在真实 selected-only 数值路径/菜单资格闭合后才是可执行策略；full-tree 守卫不等于已完成的部署接口。负收益也完整发布，绝不换同网格另一 c。

根另行提出的 exact-ratio midpoint 是独立新 sampler profile；本协议的旧 P/q52 评价不默默切换该算法。若后继比较新 sampler，必须独立命名、冻结来源与分布，并保留这两套原定义。

## 费用、预算和未完成门

逻辑路径 MAC 为 6080/9568/14496/11296/14496；actor 每次 288、总预算 18000。full-tree 实际 body/actor_actual/actor_audit 分别记账，不当 selected 推理费用。准备/载入/导出/评分/存盘/失败/回退实际时段和退出分别保存，重叠时间不相加，导出总 wall 不称推理 benchmark。

候选准备预算为一次 120s/512MiB/CPU100%，尚未启动。模型导出/评分源码、runtime、完整输入、日志规模和实际预算须另审后冻结发布；这不是旧固定 512 loader 的运行授权。每次保留外部真实 OS 退出、完整双流/EOF/首失败，unknown 仅观察原身份。

适配器后继资格仅用预定格式/几何性质：正确 IDX、坏 magic/长度/标签拒绝、0/255 常数、单像素面积权重、8 行权重和 7、C-order、独立副本同数组 SHA。随后才一次真实数据获取/转换。本轮 AST 不是这些资格已通过。

评分/导出后继门为两元素精确导出、两套 law 完整叶映射、参数不更新、配对顺序、失败不隐藏。selected-only 另按接口表逐项证明；概率容差不能消除 CDF 执行边界。所有这些未完成条件均不得被来源审计成功替代。

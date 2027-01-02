# 固定 rank 8、训练 speaker 折外选择的解析语音读出 V1

本目录定义一个新的、一次性的读出候选。它不重跑或覆盖原 9915839 科学。源冻结由 SOURCE_FREEZE.json 的外部 SHA256 绑定；实际执行前还须绑定独立运行目录、输入和执行包装器。本文及有限检查不授予生产 owner/Cell/HIA 采用权。

## 1. 动机与适用范围

前一轮在固定原 HCSN 语音模型上比较四个 65 维 ridge：训练改善、验证均未超过静音。本候选将每个输出位置的拟合维数限制到 8 个主方向加截距，并仅用训练集内按真实 speaker 划分的折外值选择原四个 lambda。rank 固定为 8，不搜索其它 rank，不扩大 lambda 集，不改变原验证门。

这是条件于原 step100 encoder 的 head 泛化实验。原 encoder 已使用过原训练 speakers；本轮把某 speaker 从 head 拟合中留下，不表示整个 encoder 从未见过该 speaker。rank8 的动机受此前已暴露开发结果影响；原 validation/test 保持已见开发集身份，不能称为新的独立确认集。

本轮只比较原图像/语音任务混合上的读出候选，未把工作费用扣入共同 NDU，未实现动态 clock/law/费用组合最优，也未评价可感知或语义语音质量。

## 2. 身份与原材料

保持原科学冻结 SHA256：

9915839bf3ce1bb8ac491863471ef4de5962fa853928d27b72334f088e941474

其 36 件源、227917B 全部原字节保留，包括原数据 loader、原模型、原 readout_math/common_value 和 CPU 环境合同；不引用后来改过的 structured training 候选。新源集合为这 36 件加本目录 6 件：三个执行模块、独立合成资格入口、本文及原 BASIS_SOURCE_FREEZE.json，共 42 件。外部 freeze 明示全部 path/bytes/SHA256。

原 14 输入仍由 INPUT_MANIFEST 的精确 SHA 绑定：

c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b

原 speech.pt 为 1148085B，SHA256：

3ec3adad97fc8c462ba53115d631481f27079d483b7c2a8a9ef5589d4deee018

不使用前轮静音 checkpoint 作为初态；不改原输入、权重、config、归一化、PCM 有效长度或 padding。数据是原内容重建及外生模态混合，不是语义配对跨模态生成。

入口继续使用原 load：身份读取含三个 split 的所有原字节，但在训练内 lambda 封存前禁止 validation 前向/损失，最终采用选择封存前禁止 test 前向/损失。完整性加载不记成评估调用。

## 3. 实际 speaker 及泄漏边界

读取原 manifest 的 speech.split_records.train.selected_records。必须满足：

- 64 条，source_row 顺序为四个 64 行块的前 16 条。
- 每条实际 speaker 是有界非空字符串；存在四个不同 speaker。
- 每个 speaker 恰对应原顺序中一个连续 16 行块；不能只凭块号代替真实 speaker 核查。
- 原 validation/test speaker 集与训练 speakers 无交集。
- 每折 held16、fit48，交集为空、并集为全部 train64，四个 held 集恰覆盖一次。

speaker 字段仅用于训练内部的分组，不成为模型特征；数字标签不作输入或调参。新结果单独声明 speaker 元数据用于分组，不改原 manifest 的历史声明。

四折各自的均值、PCA、投影标准差和回归只能看该折 fit48。held16 的输入只供已拟合头预测，目标只供训练集内部 OOF 评分。禁止先在全64拟合 PCA 再宣称折外评估。

## 4. 数学候选

原 hidden h 为既有 decoder 第一层 tanh 的 64 维实际 FP64 输出，仍位于 [-1,1]^64。只捕获原模型的这一层，不换 encoder，不添加 PCM skip。

对每个 fit 集的 n=48 行（最终重拟合时 n=64）：

1. 计算训练均值 mu 和中心化矩阵 A。
2. 一次 full_matrices=False SVD，取前 8 个右奇异方向 P，按每列最大绝对坐标的符号规范化。
3. 训练投影 Q=A P；s_j=max(std_population(Q_j),1e-6)；D=diag(s)。
4. 构造 X=[Q D^-1, 1]，维数为9。

固定数值门：

- SVD 重构的相对 infinity-norm 残差 <=1e-10；
- max|P^T P-I| <=1e-10；
- 第8奇异值 >1e-12 max(1,首奇异值)；
- 第8与第9奇异值差 >1e-8 max(首奇异值,1e-300)。

秩不足或 cutoff 简并时拒绝该科学候选，不降低 rank 或换子空间。尺度 floor 次数如实保留。

四个 lambda 固定为 (1e-6, 1e-3, 1, 1000)。目标保持旧代理：clip PCM 到 [-1+2^-15,1-2^-15] 后取 atanh。按每个输出坐标有效 mask 分组，行权为 4096/(n L_i)。每组解：

(X^T diag(w_i m_i) X + lambda I_9) C
  = X^T diag(w_i m_i) atanh(clip Y)。

截距同样正则化。全空有效 mask 的组仍按同式执行：正的 lambda I 保证唯一零解，不做未记账 fallback。prefix mask 组数最多 n+1。每组记录实际9维solve、列数、有效行数和 scaled normal-equation residual；残差门固定为1e-10。小残差不被解释成普遍前向误差界或泛化证明。

设前8行系数为 B、末行截距为 b，logit=(h-mu)P D^-1 B+b。严格折回：

W2=(P D^-1 B)^T；
b2=b-mu P D^-1 B。

只可修改 speech.decoder.2.weight 和 speech.decoder.2.bias。这个 rank 约束及正则化几何不同于前轮65维ridge，不声称优化目标等价。

每次候选预测同时计算 reduced 和 folded 两条路径，核 logit 及 tanh 输出的 allclose(atol=2e-12,rtol=2e-10)，两条路径和投影乘法全部计费。最终选中的头另做真实 Torch 完整前向并核同一容差。不能把选中头的 Torch parity 推广到未选头。

## 5. 训练内选择、开发采用与测试顺序

四折各拟合四个 lambda：每个 lambda 得到恰覆盖64行一次的 OOF PCM 输出。共同 NDU 保持原定义：

- 64个图像原子 Y=-0.25-MSE；
- 64个语音原子 Y=-0.25-0.5*逐例有效PCM MSE；
- 128个原子等权；
- RHS=E[Y]-0.1*(sqrt(1+Var[Y])-1)；
- 解 1.02 U +0.005 log(cosh U)=RHS，固定80次二分。

图像输出始终是原冻结图像模型；不因折或 lambda 重跑图像。训练 OOF 的共同 U 最大者选择 lambda，严格浮点相等时按 lambda 升序。这里不新增事后可调的 OOF 接受门。四项 OOF 值和每折记录先写 CV_SELECTION.json 并 fsync，再在全部 train64 拟合一次 PCA 和仅被选中的 lambda。

之后才计算原 validation 输出和该唯一重拟合头的 validation 值。候选集合固定为 original、silence、rank8。每个候选同时须在 train 与 validation 的平均有效 PCM MSE 不劣于 min(original,silence)，容差仍为2e-12+2e-10*|ceiling|。可行集合中按 validation 共同 U 最大、再按名字排序，封存 SELECTION.json。

validation 参与这个固定采用门和基线比较，不重新选择 lambda/rank。没有可行候选则完成负结果，不做任何 test 前向，不改权重。

封存采用选择后才运行原 test 基线以及最终选中头的实际 train/validation/test 前向。将实际输出重新送入同一 train/validation 门；若失败，精确回滚两 Tensor，并核全部模型身份回到初态。不把仅缓存过门当实际采用成功。

严格质量字段只有 selected=rank8、实际门通过、validation/test MSE 均低于静音至少2e-12才可为true。silence 被接受不是语音能力改善。production_adoption_authorized 永远为false。

## 6. 事前工作上限

以下是上限，不是已经执行的工作。所有操作在调用前记录 attempted、完成后记录 completed；失败过程中已开始的工作不能填零。自然科学回执与合成资格工作分开。

| 操作 | 上限 |
|---|---:|
| 实际模型 B8 前向 | 72 |
| 模型处理行 | 576 |
| backward | 0 |
| PCA/SVD 调用 | 5 |
| 9维 ridge solve | 849 =16×49+65 |
| 参数折回 | 17 |
| 双路径缓存 head 评价 | 19 |
| 双路径 head 行 | 448 =16×16+3×64 |
| 共同 NDU 根 | 15 |
| 固定二分步 | 1200 |
| 声明的 dense MAC 总量 | 628688704 |

15根调用表：train原/静音2；四OOF4；重拟合train/validation2；validation原/静音2；test原/静音2；最终实际三个split3。原/静音/重拟合的采用表复用这些已取得的值，不另算免费根。若最终选择不是rank8，则test缓存头评价可省，实际工作据实减少。

dense MAC 细分：

| 范围 | 最大MAC |
|---|---:|
| 实际原模型及最终模型前向 | 415531008 |
| 五次PCA的SVD重构、正交核与训练投影 | 1003520 |
| ridge Gram、RHS、残差乘积 | 39696192 |
| 17次W及bias折回 | 40108032 |
| reduced/folded head及评价投影 | 132349952 |

SVD和solve算法本身、norm、bias逐元素、其它逐元素函数、复制、序列化、I/O及主机开销不折算成dense MAC；保留其实际调用和完整科学墙钟。MAC不是完整FLOP或现金费用。未把计算费用、clock或随机费用引入原共同 NDU。

## 7. 环境、执行与失败

优先通过原已授权 HeptaRuntime Colab/Kaggle 可用路径。源允许两个已观测精确CPU元组：

- Python3.12.3 / Torch2.9.1+cpu / NumPy2.3.5；
- Python3.13.18 / Torch2.14.1+cpu / NumPy2.4.6。

实际一次运行必须冻结一个元组；不能在失败后悄悄换版本重跑。不继承旧CPU build或新环境未实际完成的数值资格。entry 不安装依赖，不访问网络、不启动子进程、不调用GPU。

科学450s、整树540s、外600s。1CPU affinity、Torch/interop/BLAS 1线程、AS16GiB。新执行包装器的RSS2GiB如采用采样终止门，必须明示是观测值，不冒充cgroup硬限制；既有ROG wrapper原件不改。需要整树subreaper及ECHILD后才归档；一旦状态未知，先按原请求身份对账，不重放。

入口核原36源和新6源；前后核全部输入与模型身份。固定schema、环境、有限数、形状、有效长度、真实speaker、rank/gap、SVD/solve残差、投影/折回/实际Torch一致性、时间、工作或证据容量任一门失败，即保留失败原件并停止，不自动试别的lambda/rank/进程。

事件最多4096条、单条8192B、事件文件4MiB；每份JSON1MiB；每个实际artifact4MiB、最多64件、总64MiB，RESULT预留1MiB。输出只到新的目录。私有保留train/validation/test实际hidden、四个OOF输出、全train候选头、被选中输出和临时选中checkpoint，均不公开Tensor。

## 8. 可执行入口与资格

入口：

python run_rank8.py --repo SCIENCE_REPO --inputs ORIGINAL14 --manifest-sha256 c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b --source-freeze SOURCE_FREEZE.json --source-freeze-sha256 FROZEN_SHA --output NEW_OUTPUT --expected-python PIN --expected-torch PIN --expected-numpy PIN

实际使用已审独立包装器调用这个路径，不复用原9915的once marker、H idempotency key或输出目录。Python isolated模式由包装器按固定入口显式建立源目录，不用未审路径覆盖import。

qualify_rank8.py只用确定性合成数组检验：折外数据不能改变折内拟合、真实speaker错误拒绝、空mask零解、固定秩和gap拒绝、有限数拒绝、head不可变身份、投影/折回一致性、训练OOF选择及独立上限代数。它不读原14输入、不运行自然模型、不产生自然科学根。实际资格结果报告Python/NumPy、源SHA及合成操作计数，不冒充真实质量或Torch模型执行。

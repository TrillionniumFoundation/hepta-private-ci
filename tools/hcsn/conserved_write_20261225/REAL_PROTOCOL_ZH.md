# SHD 真实数据对照协议

这是本轮在读取新编辑结果之前固定的协议。准备和结果分开记录；本文件不是已完成真实拟合的结果报告。

## 输入身份

没有在已知 HCSN 工作目录内找到 mass.npz 或 price-target 缓存。随后按本轮授权从官方当前入口下载：

- https://zenkelab.org/datasets/shd/shd_train.h5.gz
- https://zenkelab.org/datasets/shd/shd_test.h5.gz

两份文件已经分别与原分支 spike_bins.ARCHIVES 的 SHA-256 及官方 MD5 核对。数据保存在任务独立目录，不进入 Git。

| 文件 | 实际字节数 | 原分支 SHA-256 |
|---|---:|---|
| shd_train.h5.gz | 130839480 | e95bdc00c03c36537ff587d85d14efeee14a01b3846e14a70defc7e8a14e387c |
| shd_test.h5.gz | 38137408 | bfd3d30d08a1eab1e9549f1b7f08d36044f38efa260f32241bafdf6e42bd2326 |

原始方法固定为提交 59031e4f17081770275c27619b8ca7d8d5ef52ab 的 event_clock.py、spike_bins.py、clock.json，以及 price_targets.prepare 的原始依赖。独立源目录记录每个文件的 Git blob 和 SHA-256，不改写原预处理或模型代码。

事件时钟按完整录音的累计事件量分成 16 个区间；每相邻 10 个原始输入通道合并，得到 70 个通道。分界处同时发生的事件按比例分配，保持时间重参数化和事件排列的不变性。重建必须通过原 clock.json 的训练/测试计数、标签和说话人数组的全部六个 SHA-256；只保留总样本数相同不够。

原协议的输入样本计数为训练文件 8156、测试文件 2264；原拟合排除说话人 11 后为 7158，开发说话人为 998。这些数字在重建时重新核验。累计事件时钟依赖完整录音，不能把该实验解释为在线因果编码器的评测。

## 固定特征和目标缓存

real_prepare.py 只调用原 price_targets.prepare。它保留原 roll 输入变换、hybrid 编码、读出和 support 教师生成方式，保存：

- features：说话人 11、4、5 的归一化固定键和标签；
- prior：原保护键；
- w0：已经过 paired 正交变换的旧读出；
- rows：27 组登记 support/query 索引、support hash 和教师成本；
- target：精确 paired 教师概率，只用于覆盖核查与事后评价；
- coded：physical/direct 两种方式在 12、16、20 位的六组区间。

特征时间池化严格使用原 acoustic_model.features：16 帧按相邻两帧取均值成为 8 组，然后展平；固定键按原训练中心和 L2 归一化构造。原 roll 变换先做样本均值归一化、频带 (1,2,1)/4 平滑及平方根，再按原代码进行时间均值扣除和 ±1.5 通道插值组合。

登记条件沿用种子 151、257、353，每类 1、3、5 个 support。每组 support 从 query 中排除。程序逐组核对原 enroll_development.json、enroll_official.json 的 support 摘要、query 数量和 frozen hybrid 的原始正确数；若旧 baseline 正确数不同，保留缓存及诊断 receipt，并停止正式对照，不静默替换任务语义。

## 编辑器看到什么

三个编辑器都只取得相同的 X、W0、保护基和残差区间。已知质量由当前模型和概率归一化计算：

\[
s_i=1/\sqrt2-\sum_{j<10}(XW_0)_{ij}.
\]

精确教师 target 不传给编辑器。读取 target 来检查区间覆盖是数据验收；三个更新都已返回之后才用 target 算实际损失改进。

比较三组紧凸目标集合：

1. box：原区间 minimax。
2. sum：原区间加前 10 个变换坐标的行和。
3. probability：同一区间、行和及完整 \(a_j\ge |d_j|\)；使用 probability_write_20261225 的独立核。

两种保护设置分别为空保护和原 prior 保护。每个固定组、每种保护只构建一次相同的 Guard 因子，随后三种目标集合复用它。统一 FP64、lambda=0.25、maxiter=4096、tol=1e-10，显式允许返回带 gap 的未收敛诊断，并保留 converged=false。未收敛不计为通过门槛，不能仅凭有返回值宣布问题已闭合。

## 必须分开的结果

每个更新分别报告：

- 最坏正则化平方损失改进、上界、返回更新的 gap、真实教师上的事后改进；
- 原 query 的分类正确数、原交叉域保留集合的正确数及保护键漂移；
- 选定目标的 simplex 违例；
- 更新后 support、query、保留集合的原始线性分数若解释为概率时的最小值、负值幅度、总和误差和违规行数。

不对线性输出补做 softmax 或截断，以免掩盖“目标满足概率条件，但更新后的预测不满足”这一差异。负类别分数本身不使一个 logits 分类器失效；它说明不能直接把这些线性分数称为合法概率输出。

另报告更新在类别空间中的共同偏移能量和类别间差异能量，以及相对 box 更新差的同一分解。给所有类别增加相同的线性函数不改变 argmax；两类解析例中的 (.4,.4) 正是这种情形。因此更强 MSE 最坏保证不自动带来分类信息。另用归一化公共类别方向 u=1/√20 计算固定公共目标 t=(1−sum(base))/√20、固定公共保证 tᵀHt、实际公共增益及 common optimality gap。对 sum/full，worst−实际公共增益是当前更新的对比方向最坏保证；同时保留 worst−固定公共保证。box 的公共目标不固定，相关数值只作为归一化参考，不称为 box 保证的分解。

每个较小集合的上界必须不低于较大集合的已证下界。分类准确率不具有同样的单调性，任何增益、持平或下降均保留。

## 成本和统计口径

缓存构建独立记录源文件核验、模块导入、完整 prepare、缓存写入及原 teacher 时间。编辑阶段单列缓存加载、保护基、因子构建、三个求解器和事后评价；不把冷准备省略后称为端到端训练提速。

各组、各区间、各方法均从同一 W0 独立编辑，不是累积写入序列；本轮不能据此声称长期连续编辑保留。

完整协议为 27 组 × 2 种保护 × 6 种区间，每条记录包含三种编辑器，共 972 个编辑结果。多组 query 相互重叠，汇总中的 query_exposures 是登记组中的重复评测次数，不是独立样本量。不据此制造统计显著性或跨数据集泛化结论。

## 入口

在通过冻结 core 检查及完整概率核检查后，使用已有的任务环境和原 source_manifest：

~~~bash
python real_prepare.py --source-root /task/pinned/paired --mass /task/shd/mass.npz --out /task/price-targets.pt
python real_compare.py --cache /task/price-targets.pt --registration-dir /task/pinned/paired/active --out /task/real-results-v1
~~~

源文件与运行 receipt 均需归档。原数据、mass.npz、完整教师缓存不进入 Git。运行目录必须为新的目录，程序拒绝覆盖已有 records.jsonl 或 result.json。

# 冻结真实联合生成器的风险敏感控制：方法与边界

本轮复用三份已训练、可恢复的 `joint-digits` checkpoint，训练新的风险敏感 continuation heads。
生成器输出一个数字 token 和一幅 8×8 像素图；输入为 64 个带遮挡和噪声的像素及 64 个可见性位。
这是一项两输出、有限生成过程的控制实验，不代表自然语言、音频、视频大模型或全参数 NDU 训练。
结果及是否成功由实际执行记录决定，本文说明固定方法。

## 1. 具体随机过程与联合效用

同一冻结 encoder 得到 16 维隐藏状态、初始 token logits 和初始 image logits。
先采样初始 token，控制器再选择停止、文本细化 T 或图像细化 I。
每种细化最多执行一次；第一步细化后还可以停止或执行剩下的一种。
五条可能路线为 STOP、T、TI、I、IT，终端叶数分别是 10、100、100、10、100。
图像细化读取当前已采样 token；文本细化读取当前像素，因此同一叶的 token 与图像必须配对计算效用。

令真实数字标签为 y、干净目标像素为 z，生成终端为 (k,v)，定义

\[
G(k,v;y,z)=\mathbf1\{k=y\}
\left(1-\frac{\sum_{j=1}^{64}(1+3z_j)(v_j-z_j)^2}{\sum_{j=1}^{64}(1+3z_j)}\right),
\qquad X=G-5\times10^{-6}C.
\]

风险参数固定为 η=2。目标为最大化联合净收益的 entropic certainty equivalent：

\[
U=-\frac1\eta\log\mathbb E_{\text{input,generation}}e^{-\eta X}.
\]

每份 checkpoint 单独算输入和生成不确定性下的全局 U，再平均三份固定 checkpoint 的差值。
不能先平均每张图的条件 CE 来代替上述全局 U；结果会同时披露两者。
这里的效用和风险参数都不参与训练缩放，不允许通过改变 reward scale 获得表面提升。

## 2. 用指数矩差训练 continuation

以尚未支付的成本为准，记剩余净收益的条件指数矩为 `M_a(s)=E[exp(-η X_remaining)|s,a]`。
head 回归 `D_a=M_STOP−M_a`；正值表示动作降低指数矩、提高 CE。
这是新的风险敏感监督目标。旧 risk-neutral head 仍只作为旧基线，不能视作新 CE critic。
动作确定支付费用 c 时，正确传播为

\[
M_a(s)=e^{\eta c}\,\mathbb E[M_{\pi}(S')\mid s,a].
\]

不能把费用从指数矩直接线性减去，也不能平均各后继的 CE 标签。
子阶段 after-T 的 I 动作没有新的 token 抽样；after-I 的 T 动作必须对完整条件 token PMF 求和。
根阶段 T 先对新 token 求和，再依据冻结子策略决定 I/STOP；根阶段 I 同样传播冻结 after-I 策略。
`root_targets` 只使用子 head 的可见状态动作，未调用依赖真实标签的最优后继。

基础生成器曾训练于完整的原 1,078 行训练集。本轮继续使用原有、互不重叠的 539 行 child / 539 行 root critic 划分。
这避免 critic 阶段直接用 root 行的监督标签决定子策略；**不意味着两半相对于整个已训练生成器统计独立**。
本轮不将这项拆分套用成新的分布无关泛化置信保证。
三个 ridge 与三个 margin 的菜单在实验前固定，共九个候选。
head 是原来的 100 维 token-conditioned weighted ridge：16 维隐藏状态、10 维已观察 token one-hot、64 个当前像素、10 个当前 token 概率。
有限特征上的线性拟合属于近似控制；回归值无需是物理可实现的精确矩，不能作为原生严格价值界。
独立有限枚举评估选定策略的实际值，不替代运行时的 head 决策。

## 3. 费用、预算和运行时信息

沿用原 dense-linear MAC 合同：base 5,792；T 3,200；I 4,928；根 head 200；每个被访问的 child head 100。
即使 child 选择 STOP，已执行的 child head 仍计费。第一步细化前预留该 100 MAC。
根阶段 base 和根 head 对候选动作是共同沉没费用，训练根指数矩差时可以约掉；最终净收益仍完整收取。
固定路线没有控制 head；所有策略共享 18,000 的硬上限及相同单位费用，未声称平均成本完全相同。

运行时 head 与原 `rollout` 只接收受损输入、当前生成状态、冻结权重及随机数。
`execute_actual` 的接口不含真实标签或干净目标；这些信息只在离线训练监督与输出评分中使用。
整个离线评估进程能读取标签；隔离成立于实际决策接口，不能扩写成整个进程在生成前从未见过标签。
行 ID 只给预注册随机流命名，不作为学习特征。
完整有限枚举本身有计算费用。记录把离线枚举 generator/head MAC、资格执行 MAC、真实 rollout MAC 分开，另报训练、枚举、bootstrap、压缩及 I/O 的 wall/CPU/RSS。
非线性算子、内存、采样与 I/O 不伪装成额外已认证 dense MAC；枚举不是部署时免费的 oracle。

## 4. 数据与选择顺序

原 359 行 validation 负责固定菜单选择：按全局 CE 选动态候选，再与同一 validation 选出的最佳固定路线比较。
仅当动态 CE 高于固定路线超过 1e−12，部署项才使用动态策略；否则回退至该固定路线。
三份 checkpoint 的选择和完整系数全部保存并封存后，才解析本轮的评估数组。
预先读取压缩文件字节做身份 hash 不等于解析评估数组或使用其结果选模型。
原 360 行 test 与原 3,823 行 confirmation 都已在历史研究中使用。
本轮称它们为**历史数据再分析**，不能称新的未见 holdout。
旧 risk-neutral 动态策略及原验证回退决定保持原样；此外披露全部五种固定路线。
bootstrap 以图像行为配对单位，相同重采样行同时作用于所有策略和三个固定 checkpoint。
区间只描述历史样本的行重采样差异，不覆盖新 writer、重新训练或全模态任务的不确定性。

## 5. 同一实际生成 law 的资格检查

为避免批量矩阵运算与实际单输入 rollout 在 F32 下产生不同决策，有限树使用相同的单输入 encoder 和单向量 refiner 形状。
采样 PMF 保留原 F32 softmax 后转 F64 重新归一化的顺序；head 也采用单 feature 与系数矩阵相乘。
在每份 checkpoint 的三条预注册训练行上，强制执行五种固定路线的全部 token 序列，共 2,880 条真实路径。
检查像素与采样 PMF 逐值相等、路径 MAC 相等，并以独立 scalar `math.fsum` 计算质量和指数矩。
选定新策略与旧策略还在相同资格行上枚举各自实际可达路径。
这是指定资格点的实测一致性，不是所有可能输入上的浮点等价定理。
此外逐行执行四种目标盲策略，预计产生 50,196 份真实 token+64 像素输出。
完整路线、MAC、最多两次决策的 token/动作/分数以及原输出一起保存。
各策略共用预注册随机流构造配对比较；这些实际路径不当作独立的额外统计重复。

## 6. 复核与复现入口

- `PRE_REGISTRATION.json`：首次执行前的源文件/协议身份，先推送 GitHub。
- `launch.py`：一次性结果目录、输入/源码打包、600 秒 wall / 540+550 秒 CPU / 2 GiB 内存限制。
- `SELECTION_SEAL.json`：拟合完成后、加载评估数组前冻结的模型与数据划分身份。
- `*_law.npz`：每输入的指数矩、条件 CE、净效用、质量、MAC、路线概率质量。
- `*_actual.npz`：真实 token、所有像素与决策轨迹；轴和缺失位由 `ARRAY_AXES.json` 说明。
- `SOURCE.zip`、`RESTORED_INPUTS.zip`、`FILE_MANIFEST.json`：完整重放材料与字节身份；hash 不证明效用来源可信。

即使新控制器优于基线，支持的也只是这个固定生成器、有限动作集和历史数据上的受限结果。
自然四模态模型、可学习全局偏好状态、连续控制误差、真实云资源就绪和全参数训练仍需独立推进。

## 7. 从仓库恢复完整证据

`run_01/FILE_MANIFEST.json` 登记 31 个输出文件；连同清单自身共 32 个文件、20,771,190 bytes。其中九个大文件以无损分片存放在上级 `evidence_parts/frozen_digits_entropic_run_01/`，每片最多 480,000 bytes。`selected_policies.json` 先用 gzip 无损压缩，其余二进制保持原字节再分片。其余文件直接保存。

在本研究目录执行以下命令会逐片、逐文件核对 SHA256，并恢复到原逻辑路径。已有相同内容只核验；若已有内容不同则拒绝覆盖。

```bash
cd research/ndu_portfolio_20261226
python3 restore_evidence.py
python3 verify_frozen_digits_artifacts.py --run frozen_digits_entropic/run_01 --output frozen_digits_recheck.json
```

重新拟合须使用新的输入/输出目录，不能覆盖已封存的 `run_01`。从恢复后的 `RESTORED_INPUTS.zip` 解出输入后，可执行 `frozen_digits_entropic/launch.py --inputs <新输入目录> --output <不存在的新结果目录>`。新计时、压缩文件的元数据或不同数值库环境可能产生不同文件摘要，因此应另存新运行记录，而不冒用本轮原 manifest。

# 完整状态观测：预冻结干预、新任务负结果与完整原件

## 结论与边界

**固定随机三维观测未解决 HCSN 的任务失败：H 0/4 新任务组合通过，ordinary 对照 1/4。** 四组 H 的时间离散一致性均达门，但收益门全失败。H 固定投影相对同样重拟合的原观测，线性任务误差增加 6.96–30.33 倍，非线性任务增加 3.81–10.07 倍。没有更换投影种子、rank、阈值或重评 future。

TRAIN 的目标相关投影显示，完整 H 状态含有旧三项观测未充分暴露的线性可读信息；这只是特定 TRAIN 轨迹上的信息上界，不是完整系统信息论证明，也不是新任务收益。固定随机压缩的负结果同时否定了“只要换成任意三个完整状态方向就能修复”的具体方案。

原 HCSN utility=HOLD；本实验 authority=UNANCHORED；旧 clock 5 observed + 1 UNKNOWN 原样保留。旧能力保持 NOT_ASSESSED，故不允许采用。没有 native Dataset provenance、ModelUpdate/current adoption 或 RSI 结论。

## 冻结合同与真实执行

- 两条新事件延续 seed=930823/930827，保留原 1 s checkpoint 的前 40 帧；TRAIN=[40,104)，future=[104,168)。每段 64 个物理采样时刻、4 个既有轨迹成员。
- 2 个已存在模型种子 × H/ordinary × dt=0.025/0.0125。普通对照使用自身完整原生状态，未借用 H 特征或额外标签。
- 一个共享 28×3 固定高斯 QR 投影，seed=930829、R 对角线正号规范；84 个生成常量、1 次 QR、0 个投影训练参数。每个 population 3 个新观测，8 个 population 加 2 个慢变量，仍为 26 维。
- 两种观测各按同一冻结 RMS 规则/1e−12 floor 归一化，无截距；每个 head 26×4=104 个拟合系数，另保存 26 个 TRAIN RMS 统计量。使用相同 λ=1e−4 的 normal penalty 和 γ=10 的 paired-mesh penalty，共 16 次拟合，未用 oracle 结果选择拟合。
- 同一物理 label 同时用于两种 dt 视图；每条流有 256 个 label 向量，在联合设计中形成 512 行。**这些是同一物理轨迹、自相关时序与重复 dt 视图的代数行数，绝不是 512 个独立统计样本。**
- 所有 head、投影、输入历史和完整 TRAIN 末态先落盘封 SHA。future 在另一个 PID=2752771 中恢复；fit PID=2741473。独占、fsync 的 once marker 先于 future 生成；全量实际预测字节先于 future 标签生成。
- 原先 launch_unknown 的 job 1a254f84d60-e37d-1b714 只执行明确的 retire_unobserved fence：阻止原身份未来启动，但历史执行/成本仍 UNKNOWN，未证明进程静止、未撤回业务效果。经 root 明确授权的 controlled replacement 使用新身份、新目录；各阶段原目录仍未出现。不能将未知成本记零。

源与执行身份：TRAIN source 1aaee1326f47fb543c93eefa8d43a82e0c4004f9 / job 1a254fd01cb-e37d-1b768；analysis job 1a254fe6a58-e37d-1b794；future source eaed769 / job 1a2550185aa-e37d-1b7e4。均保留原请求、原输出、退出回执与完整 source pins。

## 原生状态、观测维数与读取成本

| 后端/视图 | 全 fast tracks / member | effective fast / member | aligned+slow | 预测头输入 |
| --- | ---: | ---: | ---: | ---: |
| H coarse | 448 | 224 | 226 | 26 |
| H fine | 480 | 240 | 226 | 26 |
| ordinary coarse/fine | 224 | 224 | 226 | 26 |

H 的 26 active probability bins 加 coarse 2/fine 4 refractory age bins，每个 population 都完整保存。只有固定观测路径把 fine age 相邻两格求和对齐；没有修改动态状态、eligibility、slow 或完整 checkpoint。真实/匹配两条 H track 的全部字节另存，effective 是两者之差。原 3 项观测是 refractory mass 与两项 inherited financial/reward 特征；旧 26 维 span 不能等同完整 H state。

每个物理样本/member 的固定投影额外计 8×28×3=672 次标量乘法；fine H age 对齐另计 16 次加法。snapshot 前后实际哈希 fast/eligibility/slow；原观测可从 aligned state 重建，TRAIN 最大误差 1.52656e−16。完整读/复制、哈希与记录耗时均在 per-context wall 中，不把 backend 外层 advance_seconds/read_seconds 的 0 当作免费操作。

## TRAIN 信息上界：全部联合设计

共同使用 eps×max(N,D)×s_max cutoff，56 次 SVD/目标投影和 8 次旧 span 嵌套检查均计为计算；目标投影不是零监督计算。下表 NMSE 分母是同一 TRAIN family 的目标二阶矩。full aligned 的大维数及数值 rank 不能证明泛化。

| 流 | 模型 | 观测 | N×D | rank / 残差行自由度 | linear NMSE | nonlinear NMSE |
| --- | --- | --- | --- | ---: | ---: | ---: |
| 930823 | 860201__hcsn | legacy | 512×26 | 26 / 486 | 7.7519545e-05 | 0.0004662222 |
| 930823 | 860201__hcsn | fixed | 512×26 | 26 / 486 | 0.0012266319 | 0.00133902 |
| 930823 | 860201__hcsn | aligned | 512×226 | 165 / 347 | 1.6848713e-10 | 6.6727896e-08 |
| 930823 | 860201__ordinary_linear | legacy | 512×26 | 26 / 486 | 6.7847225e-12 | 0.0010652815 |
| 930823 | 860201__ordinary_linear | fixed | 512×26 | 26 / 486 | 1.1026193e-08 | 0.001045579 |
| 930823 | 860201__ordinary_linear | aligned | 512×226 | 60 / 452 | 1.737813e-23 | 0.00087372006 |
| 930823 | 860203__hcsn | legacy | 512×26 | 26 / 486 | 5.8136705e-05 | 0.00048438138 |
| 930823 | 860203__hcsn | fixed | 512×26 | 26 / 486 | 0.0010253055 | 0.0013308575 |
| 930823 | 860203__hcsn | aligned | 512×226 | 164 / 348 | 1.2421041e-10 | 2.6639342e-08 |
| 930823 | 860203__ordinary_linear | legacy | 512×26 | 26 / 486 | 2.7678999e-10 | 0.0010858604 |
| 930823 | 860203__ordinary_linear | fixed | 512×26 | 26 / 486 | 2.5123283e-08 | 0.0010353135 |
| 930823 | 860203__ordinary_linear | aligned | 512×226 | 60 / 452 | 7.1087863e-23 | 0.00087459473 |
| 930827 | 860201__hcsn | legacy | 512×26 | 26 / 486 | 3.2176216e-05 | 0.0004201008 |
| 930827 | 860201__hcsn | fixed | 512×26 | 26 / 486 | 0.0010342243 | 0.0013201032 |
| 930827 | 860201__hcsn | aligned | 512×226 | 165 / 347 | 2.0042551e-10 | 3.5037646e-08 |
| 930827 | 860201__ordinary_linear | legacy | 512×26 | 26 / 486 | 7.0097838e-12 | 0.0021190104 |
| 930827 | 860201__ordinary_linear | fixed | 512×26 | 26 / 486 | 1.0679448e-08 | 0.0021238817 |
| 930827 | 860201__ordinary_linear | aligned | 512×226 | 60 / 452 | 2.1242937e-23 | 0.0017236349 |
| 930827 | 860203__hcsn | legacy | 512×26 | 26 / 486 | 4.2371364e-05 | 0.00040115824 |
| 930827 | 860203__hcsn | fixed | 512×26 | 26 / 486 | 0.00078625806 | 0.0016917023 |
| 930827 | 860203__hcsn | aligned | 512×226 | 165 / 347 | 1.3548094e-10 | 5.9765365e-08 |
| 930827 | 860203__ordinary_linear | legacy | 512×26 | 26 / 486 | 2.1259923e-10 | 0.0021749805 |
| 930827 | 860203__ordinary_linear | fixed | 512×26 | 26 / 486 | 2.4859e-08 | 0.002109492 |
| 930827 | 860203__ordinary_linear | aligned | 512×226 | 61 / 451 | 4.5996495e-23 | 0.0017181855 |

H 单视图完整原状态的设计：coarse N=256,D=226,rank=164–165；fine N=256,D=242,rank=180–181，仍有 75–76 残差行自由度。普通单视图完整状态 rank=36。联合普通状态 rank=60–61 也包含两 dt 的数值差异，不应解读为新增独立数据。完整 56 行、全部 singular values/RMS、残差与正交性检查在原 JSON；数值 rank 不等于精确符号定理。

## 一次冷 future：所有模型/流均保留

门：固定观测相对重拟合 legacy，在两个 family、两个 dt 都至少降低 10% MSE，且输出 mesh NMSE≤1e−4。表内 ratio 为 coarse/fine，越小越好；只有 ratio≤0.9 才通过对应收益条件。

| 流 | 模型 | linear ratio | nonlinear ratio | fixed 最大 mesh NMSE | 联合门 |
| --- | --- | ---: | ---: | ---: | --- |
| 930823 | 860201__hcsn | 9.709572/9.714132 | 9.579458/9.583148 | 3.9493013e-08 | FAIL |
| 930823 | 860201__ordinary_linear | 0.768249/0.786228 | 1.093430/1.100264 | 1.4350914e-05 | FAIL |
| 930823 | 860203__hcsn | 30.331460/30.333806 | 10.071985/10.070360 | 9.8324876e-08 | FAIL |
| 930823 | 860203__ordinary_linear | 0.880326/0.900154 | 1.092633/1.099888 | 1.4392882e-05 | FAIL |
| 930827 | 860201__hcsn | 6.958936/6.959263 | 3.813021/3.813372 | 2.9933526e-08 | FAIL |
| 930827 | 860201__ordinary_linear | 0.820690/0.823796 | 0.764971/0.768070 | 1.0136863e-05 | PASS |
| 930827 | 860203__hcsn | 10.521036/10.522548 | 9.278249/9.282688 | 6.618459e-08 | FAIL |
| 930827 | 860203__ordinary_linear | 1.170225/1.174066 | 0.862051/0.864823 | 8.0756707e-06 | FAIL |

H 固定投影最大 mesh=9.8324875687e−8，四组均通过这个数值门；任务收益仍 0/4。普通投影 1/4 成功不能归为 H 成功。重拟合 H legacy 对 ordinary legacy 的线性 NMSE 比为 1.2915–5.1661，非线性为 0.6680–1.8219；一个 H 非线性组合较好，不构成全任务净收益。

原 frozen head 也保留在所有 rows/PREDICTIONS 中：ordinary 的原 frozen reference 经常优于两种新拟合方案。不能只展示 refit baseline 隐去这一对照。此次任务、head 规则及事件流与旧 0/24 在线学习实验不同，不能用跨实验分数变化声称因果改善。

## 完整成本，不以核调用代替全部预算

| 阶段 | 新 state steps | kernel calls | 拟合/分析 | 实测 wall seconds |
| --- | ---: | ---: | --- | ---: |
| TRAIN 状态采集 | 1536 | 4608 | 1 fixed QR，0 head | 2.258220912 outer / 2.128325923 inner |
| TRAIN 目标投影 | 0 | 0 | 56 SVD+projection，8 span check | .265336512 outer / 0.203233235 inner |
| TRAIN 预测头拟合 | 0 | 0 | 16 × 104 coefficients | .093985005 outer / 0.036496972 inner |
| 一次冷 future | 1536 | 4608 | 0 fit，1 evaluation | 2.519706404 outer / 2.412241303 inner |
| 原件归档/校验 | 0 | 0 | 266 members verified | 1.124769467 |
| 首次未知启动 | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

已知成功数值采集总计 3072 state steps / 9216 kernel calls；H 自身的 kernel 总数 6144，ordinary 3072。相同维数、标签与拟合规则不等于相同实测墙钟、功耗或总资源；没有声称本轮证明等总预算收益。所有读取/哈希/压缩、teacher 双精度积分检查、拟合与诊断成本分别保留。
固定 QR 0.009631606s；目标投影内部合计 0.115692077s；16 heads 内部 solve/forward 合计 0.004423294s。future 两 arm 新 head prediction matmuls=2048，输出 scalar values=32768。

| 段/后端 | state steps | kernel calls | measured kernel s | snapshot observer s | 全 context wall s |
| --- | ---: | ---: | ---: | ---: | ---: |
| TRAIN/hcsn | 768 | 3072 | 0.758081587 | 0.032004691 | 0.968733827 |
| TRAIN/ordinary_linear | 768 | 1536 | 0.051621386 | 0.016667653 | 0.211991050 |
| future/hcsn | 768 | 3072 | 0.764414993 | 0.032881865 | 1.086062685 |
| future/ordinary_linear | 768 | 1536 | 0.052876047 | 0.017535963 | 0.309997091 |

运行使用原 ROG pinned CPU 环境；没有重发 Colab allocation_unknown，也没有绕过 Kaggle 拒绝。它是有明确资源回退和已知成本的小机制实验。原未知启动的成本继续单列，故不能封闭总体预算净收益结论。

## 原件、SHA 与恢复范围

- 完整 archive：56,451,437 bytes；SHA256 c3a20a2c9bb026b929e8dee7e51701add9a77c93f6dd8cd7955bddc600470a89。
- 索引 SHA256 4a5d752fd7b421ff9f7ab7181a8d7e0e1a94188e8bc6f60e337df18f41415cbf；265 个原件加索引共 266 个 archive member，逐件 size/SHA 校验并复查源文件未变。
- 包含 TRAIN/PREDICTIONS 全数组、16 个 heads、56 个 TRAIN oracle 输出、所有输入/末态完整 capsules、原始动力学 source/base/events、全部执行源码与原 UNKNOWN 请求/fence；没有只留下摘要。
- 大型完整 archive 保存在 ROG，并将由独立 owned evidence Git 分支固定；本地当前只回收完整小源码/JSON/索引，**未声称 TRAIN/PREDICTIONS 的 26 MB 原件已下载本地**。精确 Git blob/tree/commit/ref 发布回执单独补充。
- TRAIN.npz SHA256 bca551c7120d597075e275279c1df00952f4f5d926d3ed46bce189fd53d9318a；PREDICTIONS.npz SHA256 4a07fbcea850dadb4a12a381647432463275f2946220a5729f956ff0fcbda6c8。
- HEADS.npz SHA256 5aea9c23f83ef6ff857bab18ad512abff54994c7a44d23448b52da7b37b0b999；HEAD_SEAL.json SHA256 cadb3134def37238874017b973d270e3d30d61becdcda3095134904a3e8b57f6。

## 下一机制的可证伪问题

当前证据支持继续检验观测基的选择，而不是增加 population 或更换已暴露 future 上的随机投影。下一候选应先依据 TRAIN 预冻结一个目标无关的可学习观测基，与 legacy/fixed-random 对照；普通 reservoir 取得同样的原状态、投影训练参数与 SVD/学习预算。TRAIN 的高维 oracle不能拿来选择 future 胜出的 rank，也不能把更多参数的收益称为纯机制收益。

新投影/新 head 必须完整封存后才生成新的独立 future。旧 930823/930827 future 已揭晓，不再用于选择 projection/rank/尺度/阈值；本轮负结果与 UNKNOWN 回执保持不可变。

# 原 proper target/text-RB 梯度与媒体控制变量：冻结训练干预

当前目录是新研究源，不能修改原 151 源或原正式结果。科学执行需先取得显式数值 v5 profile 下的完整 CV 资格及固定原失败点 kernel 门：195 条真实路径、96 个完整梯度、三个固定输入各 16 次独立创新、三次原路径 parity、模型未变且零优化器更新。门只检查资格完整性和有限数值，不看方差比是否有利。

## 注册人口和目标

同一个 `hepta-17-32` 祖先，两个训练 replicate，每个有 raw/CV × `lr=1e-3/1e-4` 四臂，共八个训练终点。每臂都执行 30 次 Adam 更新，每次使用一个公开输入、一个 mask、四条独立完整路径；mask 1–15 循环两遍。每条路径保持原 encoder → shared × 3 → STOP → 四模态真实交付。每臂的更新数、路径数、服务计价相同，CV 额外算术的实际 CPU/wall 成本单独报告。

训练保持原全部 55 个 generator 参数块、589,968 标量参与更新，冻结 actor 和两个 critic。Adam 除注册的学习率外保持原默认执行：betas=(0.9,0.999)、eps=1e-8、无 weight decay、foreach/fused 均为 None。完整原梯度先保存，再按原 `clip_grad_norm_(5, foreach=False)` 裁剪。没有逐块归一化、选择性冻结、步长挑选或新增逐步准入门。裁剪与 Adam 更新不继承理想未裁剪 CV 梯度的无偏性结论。

祖先加八个终点共九个模型，每个评估相同的 120 个新确认 case，即每 mask 八个。全部人口为 240 次更新、5,280 条真实路径、15,840 次核心转移及 21,120 件媒体。总计 34 个科学作业：16 个训练片，每片 15 更新；18 个确认片，每片 60 case。

评估目标明确为 15 个 mask **各权重 1/15** 的联合 MMD² 风险均值，边际 MMD² 作为第二指标。条件目标律、完整 text 积分以及 kernel 均调用父 source 原实现。它是已知有限 560-public-condition/64-template 人口上的新创新 follow-up。它不是新自然数据，也不是新 latent-configuration 留出。

所有 source-addressed 输入、core、emission 与 target seeds 均由 `plan.py` 和冻结协议预先定义。地址不含 estimator 或学习率，从而同训练 replicate 的四臂共用创新。TRAIN 与 CONFIRMATION 地址分离。这些固定 PRNG 地址提供可复算配对设计；代码散列本身不证明理想连续创新独立性。

## 保留与失败

每个训练 case 保留四条原路径的全部中间张量、Gaussian 创新、核心分数、media、原完整 loss receipt 和全部 55 块原 autograd 梯度。原梯度存为无损压缩 NPZ；None 与数值零通过 GRADIENT.json 显式区分。裁剪后向量不重复存一份，保留原向量、原范数、原裁剪比例及实际裁剪向量 hash，可按原规则复算。

每个 15 步分片保留 INITIAL 和 FINAL 的完整 model、buffers、Adam、案例前缀及 source bindings。FINAL 立即恢复成实际第二个 model/Adam 实例并核对全状态。每一步额外核验全部 55 块实际 Adam step counter，仅对非 None 梯度增加一次；初末 checkpoint 与恢复回执都保存这些计数。第16步前的 INITIAL 完整 tensor-tree 必须等于第15步 FINAL，涵盖 model、Adam、buffers、执行快照、case 前缀和 source pins。下一片仅能读取对应原前驱，不能从祖先重新开始后声称接续成功。确认片严格读取 30 步 FINAL，并在整个评估期间检查 model、buffers、Adam 不变；保持原 gradient-enabled score 前向，但不调用 backward。

原 151 源及未执行的训练 v2 均完整保留；本独立修订统一将全部八臂及九个确认模型接到已有 formal111 数值 v5 profile。执行 source manifest 为 `NUMERICAL_SOURCE_MANIFEST.json`，原 151 manifest 只作 ancestry 来源证据。v5 仅在 Sdirect=1 且 2^-54<F≤2^-53 的旧拒绝区间采用 S=1−F、log1p(−F)，旧接受区间算术不变；其余模型、codec、目标律和拒绝门不改。31 控制坐标逐位一致、原失败坐标严格证明及强制 hit 一阶资格并不证明整个新浮点区域的统一误差界。其它极端区域仍可能触发原数值拒绝门。失败时保存当时完整 `FAILED_STATE.pt`、Adam、梯度、所有已写前缀和阶段，停止该片；不重抽 seed、不隐式修改核、不将失败终点替成祖先。不完整终点不能计作 30 次更新完成。独立作业可以继续，但分析始终保留八个注册训练终点、九个确认终点和 1,080 个确认 case 的分母。任一缺片或失败时，分析只输出完整性状态，不从成功子集生成全研究主比较。

## 分析

`analyze.py` 全量验证每片原件 inventory、source/population 身份、前驱 checkpoint、全部 case 地址、每项 reported loss 与原 risk 十六进制值、全部 path 和 media 文件散列。它不会声称这些字节检查等同于重新导出所有神经梯度或再次解码全部媒体数组。

只有全部 34 片齐全，才计算九个终点、四个 CV−raw 比较、八个训练终点−祖先比较、四个小学习率−原学习率比较。每个比较报告 joint/marginal，共 32 个区间。2,000 次 bootstrap 在每个 mask 内重采样其八个 case，**对全部模型、指标和比较使用同一重采样索引矩阵**，保持配对，mask 权重固定 1/15。全部原始 endpoint 数组和重采样索引保留。

这些是逐比较、未校正多重性的名义 percentile 95% 区间，只描述固定 checkpoint 上评估 Monte Carlo 变化。两个训练 seeds 不足以量化广泛重训不确定性。所有终点全报，不根据任一个区间过零宣称 family-wide 确认收益，不挑选最优终点，再把同一确认集当新检验。

## 可执行接口

先由 `python -B plan.py /new/PLAN.json` 导出全部 34 个预登记 job。这个命令是纯元数据展开，没有神经计算。

一片真实作业的接口为：

```bash
python -B run.py \
  --source /input/numerical-source-v5 \
  --cv-source /input/cv-v5 \
  --ancestors /input/ancestors \
  --data /input/original-data/qualification \
  --qualification /input/complete-cv-v5-receipts \
  --job-id TRAIN/raw-lr0.001-seed202612090701/0 \
  --output /new/block-output
```

`--qualification` 必须包含实际完整资格的 `RESULTS.json`、`ADMISSION.json`、`COMPONENTS.json` 和 `KERNEL_V5_QUALIFICATION.json`；真实完整资格原件另行保留，四份引用不是新做的独立重导证明。祖先目录包含原 `CHECKPOINTS.json` 及其注册相对 checkpoint 路径。第二个训练片和已训练模型的确认片另传 `--predecessor /input/prior-block`，其中至少保留原 `RESULTS.json`、`FINAL.pt`、`FINAL.json`。完整前驱原件依然必须归档并供最终分析验证。

分析输入是 job_id → 完整原始结果目录 的 JSON 映射：

```bash
python -B analyze.py --blocks /input/ALL_BLOCKS.json --output /new/analysis
```

代码拒绝输出到原 source、数据、资格或前驱目录内部，不恢复/重用已有输出目录。执行需通过 HeptaRuntime 的批准云入口；当前协议优先 Colab/Kaggle；此前私有输入路由已实际失败且保留回执，root 已授权健康 Linux fallback 继续本研究。实际平台包装、私有输入路由和 transport receipts 由 runtime 保存。

## 已做验证与预计工作量

封包前完成四个 Python 模块的 AST 解析、协议 JSON 解析，以及纯元数据的 34-job / 5,280-path / 每 mask 数量 / 180 个独立 case 地址核对。对全部 endpoint 完全相同时的合成数组，配对 bootstrap 返回所有 32 个差值及区间严格为零。未因此产生新神经前向、梯度或模型更新。真正 tensor/恢复/训练调用仍待完整 CV 资格和随后原注册作业执行，不能把 AST 或合成数组检查称作训练验证。

历史 producer 的实际 elapsed 时间给出旧训练每更新约 3.15 秒、旧评估每 case 约 2.21 秒。按当前 240 更新加 1,080 确认 case，预计顺序 producer 等价约 3,000–4,500 秒；云平台性能、启动、运输、输出收集及复核另计。这不是硬时限保证。单保留全部 raw 梯度约 1.13 GB 未压缩，再加完整原路径；按 15 更新或 60 确认 case 分片封装，不通过删 case、梯度或原件降低体积。

## 未执行源版本的明确替换

原训练 v2 seal 为 `9b358e8cfb847fe74c6d15fbb8b147d1391ba26b52aebfc76acef39153c9ac19`，从未执行神经训练。本数值 v5 修订保持同一随机地址 schema 和 population `eec2bd61bdac5a397e4948c3e000a8c26554b91606139f2fd2758d45ad41ccaf`；只修改全臂数值 profile、资格/source 绑定及完整 Adam 计数证据。原 30 步、两个训练 replicate、两档学习率、祖先、全部确认 case 和统计规则不变。任何新 profile 资格失败均阻止训练；不能用旧 v4 资格回执代替。

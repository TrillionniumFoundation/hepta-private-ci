# 最新正式训练链的源码审计

## 范围与版本

审计主线 `494689d10dde0883f9140b9ed6c42f1c97833fac` 及当前研究分支
`dd44d7bd6eb811ca3c69efed3040c65b7625bdae`。本笔记聚焦最新审计第 42 节的
136 个正式块、32 个训练终点及其梯度实现，不把早期 v3 的 summary observation
缺陷移用于已采用 `full_public` 的模型。

物理生成与梯度代码从仓库中的原始 144 源归档读取：
`research/ndu-portfolio-control/20261209/kaggle-history-600/HISTORY_KAGGLE_ORIGINAL_144_SOURCE.tar.xz`。
正式科学结果绑定源 manifest `27d3e157f161e258e4373d59dc006c5638d1ee30c5381d3b92a3b22e15c96835`，
且回执明确报告 130 个祖先科学源成员逐字一致。正式包装层的行为同时用独立人口与原执行回执核对。

## 关键结论

1. **没有发现已被证实的梯度符号或 Adam 实现错误。** 独立六步资格读者对局部末端律、梯度、裁剪与 Adam 已核对；后续独立全链数学读者覆盖 3,539,808 个参数导数标量，最大绝对差约 7.96e-13。正式 960 步对原保存的完整梯度和更新算术有审查，不能扩大为全部 960 步都独立重推了神经导数。
2. **正式训练确实全面退化。** 32 个端点的联合风险与边际风险均高于各自祖先。八组主要联合 target/text RB 比较，联合风险差中位数 +0.173845，八个逐比较名义区间全正。这个结论与第 40–43 节冻结生成器上学程序/码本输出头的改善并不矛盾。
3. **最明确的未接入能力是完整媒体梯度控制变量。** 最新 `proper_joint_rb_v1/loss.py::_nontext_objective` 仍将每个粒子的全局 Hepta 事件得分及 4,864 维 Gaussian 发射得分乘未中心化的 kernel influence coefficient。target/text RB 积分了目标和文字，未降低这一高维媒体项的条件噪声。已存在的 `kernel_control_variate_v4.py` 有对应 raw-media proxy/residual 与留一粒子核心基线，但正式 proper study 没有用该项。
4. **裁剪不是“几乎没更新”的证据。** 960/960 步裁剪、原梯度范数中位数 4,895.60、裁剪乘数中位数约 0.0010213。正式 004 的原 15 步 Adam 参数位移 L2=3.22343556；把同一固定原梯度序列交给不裁剪的影子 Adam 得到 3.21445083，夹角余弦 0.96434799。后者不是新训练，不具有新轨迹或新梯度；它足以排除从裁剪乘数直接推断步长近零。
5. **正式训练数据量和更新方式很小。** 每个端点 30 次更新，每次只有一个公开输入、一个 mask、4 条独立生成路径。mask 1…15 顺次出现两遍。全生成器 589,968 个标量、55 个命名参数块，Adam lr=0.001、betas=(0.9,0.999)、eps=1e-8、无 weight decay。Actor、critic、delivery critic 冻结，日程固定 shared→shared→shared→STOP。不是学习中的动态 portfolio policy，也没有每次更新在同一参数点平均完整 15-mask 人口。

## 本次新增的独立梯度分解

从 `ROG_SIX_UPDATES_COMPLETE_EVIDENCE_V1.tar.xz` 内 `actual_v3/complete.tar.gz`
中的原 `review/GRADIENTS.jsonl` 重聚合 6×55 个命名块的范数平方，没有调用模型。
三个 Hepta joint/target_text_rb 资格更新如下：

| 更新 | 总梯度范数 | 媒体发射头占平方范数 | video 发射头 | text 发射头 |
|---|---:|---:|---:|---:|
| 0 | 2398.34 | 78.8365% | 62.8881% | 4.49e-8 |
| 1 | 1765.13 | 72.8189% | 57.9632% | 6.11e-8 |
| 2 | 3298.40 | 81.5490% | 63.4621% | 5.16e-7 |

最后一列是占比而非百分比。这些值表明仅优化文字积分不针对目前主要的梯度能量来源。
它们不能单独区分信号和方差，也不是正式 960 步的同分解。完整结果在
`qualification_gradient_block_fractions.json`。

真实发射 `EMISSION_SIGMA=0.035`，image/audio/video 坐标数 768+1024+3072=4864。
在固定 Gaussian 均值坐标中，即便 kernel influence coefficient 近似常数 c，
无中心化的 c·score 仍有 c²D/σ² 的平方范数期望，而常数项真实梯度为零。
这是提出控制变量干预的机制依据，不是对原实验退化因果的事后证明。

## 最小干预实现

保持当前完整条件联合 MMD²、原观察 codec、目标 law、两端文字概率质量和冻结 kernel 不变。
在 `proper_joint_rb_v1/path.py` 保存或返回已采样 raw Gaussian 的 frozen 与 transport 两份计算图。
以同一 Gaussian、同一变换构造量化前连续媒体 proxy，按照完整 q 加权所有目标，保留两个学生端点。

令 Rq 是量化后的目标/text RB 风险，Rf 是媒体固定的平滑 proxy 风险，Rt 是同一 raw Gaussian 的
重参数化 proxy 风险；cq、cf 是各自的完整路径 influence coefficients。首阶估计器为：

    d(Rq − Rf + Rt)
    + Σ_i (cq_i − b_without_i) d log p(H_i)
    + Σ_i (cq_i − cf_i) d log p(Z_i).

所有 score coefficients 与 b 在乘 score 前 detach。b 仅由同输入的其余完整独立粒子和固定目标 law
构造。Gaussian residual 必须搭配 raw Gaussian score，不能改搭量化 cell score。报告数值继续采用
原风险，所有新导数项用 term−term.detach 的零前向方式加入。

实现可复用既有 `continuous_proxy_terms` / `control_variate_surrogate` 的结构；当前正式目标有完整 q
积分、风险最小化符号、literal returned head masses 三个差别，不能直接调用旧单 target 的 reward
形式就声称等价。若要保证当前有限 CPU 计算图等价，文字概率质量和 both-endpoint derivatives 都应保留。

## 应如何验证，不重复做旧实验

第一步在**同一固定参数点、同一公开输入、同一 raw 路径**比较旧 target/text RB 与新 CV。
保留原梯度及每组独立重抽样，比较完整参数向量的均值、协方差或预先固定投影的方差，而不拿不同
训练端点的范数代替方差比较。资格应包括两条学生端点的文字导数、zero-forward 相同值和重复 raw draw
不变，额外计算与原研究分开记账。

第二步预先冻结训练干预：原估计器、CV、CV+完整 mask 平均，以及较小学习率的受控选择；同预算或
同梯度请求两种口径分开。所有候选保留祖先 baseline，选择只用 FIT/DEV。旧 TEST 已经反复分析过，
不能将其作为新方案唯一的确认集。确认使用新独立种子/严格留出配置，同时报告联合风险、NDU、实际
四媒体交付、稳定性、费用与最差 mask。任何获得的改善仍限小型研究生成器。

## 源码与证据定位

- 正式结果和第 42 节：`research/ndu-portfolio-control/20261209/HEPTA-NDU-FULL-AUDIT.zh-CN.md`。
- 32 端点退化、960 范数及掩码：`formal/independent-136/TRAINING_DEGRADATION_MASK_AND_ANCESTOR_REVIEW_V1.json`。
- Adam 原记录与固定梯度影子：`rog-independent-learning/ADAM-004-SCALE-SENSITIVITY.json` 及同目录 `adam_scale_sensitivity.py`。
- 六步资格原梯度范数、有限律、更新：`rog-independent-learning/ROG_SIX_UPDATES_COMPLETE_EVIDENCE_V1.tar.xz`。
- 151 源正式行为绑定：`formal/independent-136/independent-full-136-evidence.tar.xz` 内 `jobs/004/science-producer.json`、`science-collector.json`、`independent-review.json`。
- 原核心和目标实现：144 源归档中的 `proper_joint_rb_v1/loss.py`、`path.py`；`proper_joint_training_v1/path.py`；`experiments/multimodal_output_portfolio/joint_hepta_20261029/kernel_control_variate_v4.py`、`proper_fitting_worker_v4.py`、`model.py`。
- 独立正式人口：`SOURCE_AND_BINDING_V2.tar.xz` → `ROG_FORMAL_READER_V2.tar.xz` → `source/formal_population.py`。

此笔记只记录本次源码核验与新增六步范数分解。没有声称执行过新的模型训练，没有将数学或数据
一致性检查算作新模型收益，也没有将尚未验证的干预称为已闭合的 blocker。

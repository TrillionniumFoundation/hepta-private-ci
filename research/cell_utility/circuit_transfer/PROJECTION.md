# 预训练模型内直接编辑未能取代反传

**同一组 11,008 个可写权重，主比较 0/8 轮同时通过全部质量与速度条件。** 给定真实示范历史时，直接解的分组平均首动作命中为 45.43%，BP 为 50.79%，恒答回复 51.17%，同样 192 行训练的分角色线性头 55.89%。BP 也低于两个简单对照。BP 在真值为工具时只命中 0.28%，有掩码的整体高分不足以说明有用。这里没有训练或调用真实用户的会话。

[模型校验](TINY.md) · [方案](PROJECTION_PLAN.md) · [推导及完全保持限制](PROJECTION_MATH.md) · [固定文本](projection_passages.py) · [选择](projection_select.py) · [训练与校准记录](projection_lock.json) · [测试过程](projection_score.py) · [逐组原始结果](projection_score.json) · [计时](projection_clock.py) · [首轮](projection_clock.json) · [复测](projection_clock2.json) · [设备联合试验](TRANSFER16.md) · [精确幅度试验](RAY.md)

## 时间顺序和范围

12:19 UTC 开始的 GitHub 限流期间，先提交[本地快照](projection_local_history.json)，再训练、校准与测时。本地时间没有第三方认证。[首轮方案](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f1525466082192db884013c972c1c06e31e4dbac)、[128 个候选](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7fb3d0e9b967aef12698fb093076b28ff38261c0)、[四端结果](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f8d73cf4a42e43eb32af2c3227bd9839a41e5710)、[幅度选择](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3ce8993b0dac1ba42aa756192371764b57c2a1c0)和[留出程序](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b438b71a3991397ddbf778766028c636177af90c)都在新模型的留出评分开始前推送并核对。上游主线未动。公开面板在更早研究中已使用。以下是机制和复算证据，不能用于新鲜资格评审。

每领域三位来源各 64 个位置，第四位的校准段只用于选设置。角色分开的 Q24 岭头和 Transformer 获得相同的 64 个二元观察。后者经人为编码使用已有词元，不提供原始话语。角色分开是额外结构先验。固定 5 层 Stories260K，改最后一层前馈下投影，预训练来源为英语故事。给定历史上预测首动作不等于学生独立完成任务，不评调用参数或自由文本。允许集合按域为 15 或 16 个字母。全词表不使用动作掩码。

## 主要结果

分组命中和工具条件命中均为任务、分量和轮次内按预案等权的百分比。原始正确数的分母为全部 3,914 个位置，不按组重加权。未见输入指该轮 192 行中没有出现的完整二元向量，共 3,151 个位置。工具条件分排除真实回复，不能独立评估误调用。语言列为每轮另写的 329 个原分布探针位置，列出通过首选变化率不超过 5% 的轮数。KL 为全词表原分布到候选的平均散度，单位 nat。

| 方法 | 全部 % | 工具 % | 正确数 | 未见输入正确数 | 全词表正确数 | 语言通过 | KL |
|---|---:|---:|---:|---:|---:|---:|---:|
| 原模型 | 13.88 | 4.17 | 539 | 422 | 0 | 8 | 0 |
| 逐样本写入的外积求和 | 0.74 | 1.38 | 39 | 39 | 39 | 0 | 7.49409 |
| 外积求平均 | 22.37 | 3.38 | 949 | 752 | 0 | 8 | 0.00501 |
| 闭式联合写入 | 45.43 | 8.77 | 1,679 | 1,338 | 0 | 7 | 0.01003 |
| 掩码交叉熵 BP | 50.79 | 0.28 | 1,921 | 1,587 | 1 | 8 | 0.00634 |
| 恒答回复 | 51.17 | 0 | 1,937 | 1,602 | — | — | — |
| 分角色 Q24 岭头 | 55.89 | 33.99 | 2,168 | 1,665 | — | — | — |

训练命中直接解 765/1,536，BP 771/1,536。同一来源在不同轮重复出现。BP 全部选中保护系数 1、学习率 0.0003、64 步。主设置直接解的测试分仅一次超过 BP，仅另一次超过分角色岭头。超过 BP 的航空 o4 轮有 22/329 个语言首选改变。所有入选者在用于选点的 345 个保护位置都过线。这说明用来选参数的保护统计不能担保别处的保持。

## 时间

单线程 CPU，分别对 8 个设置轮次的时间取中位，单位毫秒。每轮交错计时，已缓存的更新重复 11 遍，从该批空特征缓存到训练和保护特征重复 3 遍。两法共用同样的缓存策略。整体倍数先按每轮各自加回共同成本再取中位，所以不等于表内列中位相除。

| 次数 | 闭式解 | BP | 公共前向 | 缓存后倍数 | 加回前向倍数 | 加回后至少 1.2 倍 |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 1.888 | 66.628 | 365.753 | 37.065 | 1.188 | 2/8 |
| 2 | 1.850 | 65.984 | 343.721 | 34.242 | 1.189 | 2/8 |

两次达标的分组不同。计时不含搜参、下载、清洗或真实用户服务。两种方法优化的损失不同，质量亦不同，不能把这项速度比解释为同质训练收益。幅度搜索与独立核验有额外成本。

## 重算

按 [TINY](TINY.md) 放置 3 个模型输入，TAU 指向 [8 个固定公开归档](sources.json) 的目录。使用同一数值环境，选择按浮点矩阵全字节摘要校验。不同 BLAS 或浮点环境可能导致位级摘要不同，应先核查差异，不能直接冒用原冻结结果。

~~~sh
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B projection_rank.py "$TINY" | cmp - projection_rank.json
python3 -B projection_select.py "$TINY" "$TAU" | cmp - projection_lock.json
python3 -B projection_clock.py "$TINY" "$TAU"
python3 -B projection_score.py "$TINY" "$TAU" | cmp - projection_score.json
python3 -B -m unittest test_projection test_projection_records test_tiny_story
~~~

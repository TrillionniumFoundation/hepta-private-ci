# 动态终局 VERIFY 合并：完整原始资格独立核验

**结论：固定的 12 个模型、144 对旧／新实际执行、四种输出及 24 组原始神经梯度全部通过第二位完整独审。** 36 对自然触发合并，108 对没有触发；未删除零覆盖单元、未修改模型或随机种子。合并每次确切节省 30 个服务 credits，144 对共节省 1,080 credits。该结果验证一个条件明确的局部控制改进，不证明完整动态策略或重新训练后优于强固定策略。

## 实际执行和独审范围

科学源为 `71f5d9b03b5af8b39baea572e98f5ffc8a4ab22f00ad59e2ce3273569aee5628`，117 个完整文件中包含 111 个未改动的 d78 继承文件。12 个端点固定为四个初始模型及全部八个媒体 CV 训练模型，不是根据新 TEST 结果挑选。每模型运行六种固定上下文、dynamic 与 greedy 两种策略、旧与新两个执行器，共 288 请求和 1,152 媒体；实际内容转换产生 228 个 core 原始轨迹文件。六项组件测试原回执全通过，无 skip。

第二位独审没有导入原科学模块，没有创建模型、执行 forward/autograd/optimizer 或重抽 RNG。它实际读取原归档全部 2,464 个 regular 成员，逐成员 SHA 和完整嵌套人口核对，拒绝链接、重复、额外及不安全路径。原压缩档 49,540,794 bytes，展开成员 538,749,102 bytes。然后直接读取既有原始 tensor packet，严格使用 `torch.load(weights_only=True, map_location="cpu")`，不使用 allowlist 或 unsafe load。

实际独审作业 `1a255bafc64-e37d-1c55d` 成功退出，耗时 2.685 秒，峰值 279,968 KiB。核验全部 288 份 trajectory／audit-close、1,144 个实际费用事件、1,152 个媒体 SHA、228 个 core SHA，以及 24 份完整梯度包。完整 116 declared source files 与输入在前后核对保持相同。

## 动作规则与覆盖

该 profile 要求双边 policy 的物理时钟特征为 `logical_zero`。实际 CPU 和 wall 时间仍被测量、收费和保留；把实际时钟放入 actor 会让执行开销改变后续决策，超出本次同路径保证。

只在动作前可判定的条件 D 下合并：未停止、验证未新鲜缓存、steps 小于 horizon、remaining 至少 85，且 `(steps + 1 >= horizon) or (remaining - 30 < 80)`。这保证旧 VERIFY 后仅剩无需再次查询神经 head 的 forced STOP。

随机策略保留一次旧 categorical 抽样再映射动作；新 STOP 质量为 `p_STOP + p_VERIFY`，其余动作质量不变，VERIFY 质量归零。没有先屏蔽 VERIFY 再归一化。Greedy 映射旧分布 argmax，而不是对合并后分布重新 argmax。确定性 greedy 与 forced STOP 的记录 score 为 0；只有随机路径记录原 latent 或合并 marginal log probability。

独审从每份实际 service ledger 和 action prefix 独立重建合法动作集合、D、完整随机抽样次数和哈希链；每次合并只能发生在新轨迹最后一步，旧轨迹必须只多一个未查询 head、未抽 RNG 的 forced STOP。四媒体实际字节、post-codec observer 结果、输入、参数／observer 快照和完整 core 轨迹均相同。未合并轨迹还要求终态元数据哈希相同。

| 模型 | Dynamic 合并 / 6 | Greedy 合并 / 6 | 合计服务 credits 节省 |
|---|---:|---:|---:|
| hepta-17-32--initial | 2 | 0 | 60 |
| ordinary-17-32--initial | 2 | 0 | 60 |
| hepta-29-32--initial | 2 | 0 | 60 |
| ordinary-29-32--initial | 2 | 0 | 60 |
| ordinary-17-32--r2026120702--joint_media_cv_anchor | 3 | 4 | 210 |
| hepta-29-32--r2026120702--joint_media_cv_anchor | 3 | 4 | 210 |
| ordinary-29-32--r2026120701--joint_media_cv_anchor | 0 | 0 | 0 |
| hepta-29-32--r2026120701--joint_media_cv_anchor | 0 | 0 | 0 |
| ordinary-17-32--r2026120701--joint_media_cv_anchor | 0 | 0 | 0 |
| hepta-17-32--r2026120702--joint_media_cv_anchor | 3 | 4 | 210 |
| ordinary-29-32--r2026120702--joint_media_cv_anchor | 3 | 4 | 210 |
| hepta-17-32--r2026120701--joint_media_cv_anchor | 0 | 0 | 0 |

总计 dynamic 20 对、greedy 16 对发生自然合并，其余 108 对零合并完整保留。每个触发 pair 的服务收益增加 0.003，未触发则为 0；逐对浮点核对容差为 2e−15。概率推前的最大绝对误差为 1.11e−16。物理收益差全部保留，未宣称物理成本支配性。

## 完整原始梯度核验

24 个固定组是 12 模型各两个预声明的 D 上下文：budget_dominance 与 horizon_dominance。每组保留实际 encoder→features→actor 图得到的五种梯度表示：latent expectation、effective expectation、effective score、latent score、以及错误使用旧 STOP score 的负对照。后者不要求等于正确梯度。所有参数名、形状、dtype、requires_grad 与实际 trajectory 内的模型快照逐项核对，冻结参数的 None 与可训练但未使用的 None 分开保留。

每组 67 个具名参数块：8 个冻结且为 None，44 个可训练但当前动作图中未使用、仍为 None，15 个实际使用；使用参数共 519,431 个标量。原始 features 和 logits 及其梯度同样保留、核验。五种表示共 8,040 行具名参数检查；四个正确表示含 reference 自比累计核对 51,029,568 个标量，去掉 reference 自比后的三个非平凡对照为 38,272,176 个。没有将 None 补成数值零。

四个正确表示逐元素按原容差 `atol=2e−11, rtol=2e−10` 比较，最大绝对误差为 8.326672684688674e−17。独审还只用原 logits、合法 mask 与 Python `math.exp/fsum` 重建 softmax，解析计算 `p * (mapped_coefficient − E[mapped_coefficient])`；与四个实际 logit 梯度的最大误差为 2.220446049250313e−16。没有调用原政策函数或 autograd。

负对照独立重算 `wrong − correct = p_VERIFY * c_STOP * (e_STOP − e_VERIFY)`，最大误差为 1.1102230246251565e−16。24 组实际均可分辨，解析差值尺度范围为 0.0147831 至 0.417382；仍保留未分辨也不重选 seed 的既定规则。

这些是固定七动作系数下的有限 action-law 导数资格，不是 codec 实际收益或完整 trajectory NDU 的梯度资格。实际 encoder 路径虽然均有非零保存值，但 generator 组范数范围约 1.41e−15 至 0.04339；极小的非零数只说明当前图连接，不能单凭它声称训练中存在强有效信号。

## 保留的独审失败及修正

独审 V1 已完整通过归档、全部请求的费用／媒体／core 和 24 原始梯度组，但我把 deterministic greedy 的 log score 错当成神经 categorical 的 logp，使恰好 60 个执行过 head 的 greedy pair 被误拒。原 runtime 明确规定 deterministic score 为 0。V2 只把该检查改为：stochastic 比较 logp/logq，greedy 与 forced STOP 必须精确为 0。全部其余规则、原科学源、固定人口与容差未动。失败回执 `80c55fae...`、V1 审计源码 `b6c831f1...`、格式回执和原始完整错误行均保留；V2 从头重读同一个原始档案，没有重跑科学请求。

## 适用边界

本次确认同 profile、logical_zero、固定 fee/reserve/动作定义下的局部终局优化和其两种正确 score 表示。不能将结果推广到 measured-clock 控制、任意 VERIFY 作用、真实语义验证或任意长程任务。原完整 NDU TRAIN/TEST 的成绩仍是原封存结果；本次没有 optimizer update，也没有训练收益比较。

原始终态 context/shared/slots/core 的完整 tensor 值没有另行序列化，本独审没有声称重算这些未保存值。可独立核验的是实际四媒体字节、observer 结果、完整 core 轨迹、非合并的终态哈希、合并前每步状态哈希与费用／RNG 记录。逐元素重新读取的是确实保留的五种全具名梯度和 features/logits。

## 固定身份与交付

| 内容 | SHA-256 |
|---|---|
| 科学源 | `71f5d9b03b5af8b39baea572e98f5ffc8a4ab22f00ad59e2ce3273569aee5628` |
| 科学 RESULT | `7f0b083157aa408db429bd05522afff540a6b81464735057e892fad197c149a1` |
| 完整原归档 | `414b8136e232121344848a1401fb69547228667672b9800b7b1cbb11db8362c8` |
| 独审 V2 源码 | `f3457f0f92982f2d6b9324cedf5e1b772eb97961edf7e0ad4933fafd4ae31883` |
| 独审 V2 回执 | `db2c3eb1981cbac3722d2da3bc7b02e73f9d904fdc45213b932789477fab2948` |
| 原独审失败回执 | `80c55fae002a3e3cf212d5ff4da9d32cbe8ce206098d592bf1d24f300784a8ce` |
| 完整具名梯度检查CSV | `4669cb10d80b3b39918342039cb4250230afe3922f5b4cd8edee98a73a12f322` |
| 全部144对检查CSV | `d5b1c94d999c005176197b114abba68d878b2ed367ea6bee7b5ebc50bff97c2f` |

同目录保存完整 `ARCHIVE_MEMBERS.json`、`GRADIENT_PARAMETER_CHECKS.csv`、`GRADIENT_REVIEW.json`、`PAIR_REVIEW.csv`、`REVIEW.json`。`LOCAL_OUTPUT_VERIFICATION.json` 确认这五个审计产物均按原字节 SHA 回收。完整 49.54MB 科学原档及 raw .pt 在 ROG 原位置保留，本地只回收审计产物与原 metadata，不冒称原始神经媒体已全部转到本地。

# 新观察数据验证 R4：两个成功字段完全冻结，零再优化

## 状态与问题

本提交只冻结设计与执行源码；注册种子尚未生成，未派发计算。需 root 静审准入后，才可按这同一冻结版本执行一次。当前 48 维 TRAIN 成功已归档于 [2b65676c](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2b65676c72519ba04e220f21771082f1de91ba4d/tools/hcsn/task_margin_edit_20261230_r3)，并不代替本验证。

问题是：原 354 条 TRAIN 约束求得的两个固定字段，能否在原六个已知任务场景的新观察数据上，分别满足静态改善与动态保持预算？它不是一次新的字段搜索，也不是新增未知任务族的测试。旧 R2 holdout 已是设计背景，不能再称本轮未见样本。

成功字段均来自 [0a388cfb](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0a388cfbdf00ccbcd9adc0450d42b63611de8180/tools/hcsn/task_margin_edit_20261230_r3/results)，完整 FIELDS NPZ SHA256 为 `b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade`。HCSN 与 EWMA 的 parent/candidate 四数组全部固定。candidate 的每数组 SHA 分别为 `d6da1a416a44e6f2fa7817b587db7cb6643c78e84f2d2291a33ea6c55d0df8cd`、`0d9a565cc8f317fccbfc24187752a1ce0c9e68dcd6b4d54fabab70a245c617c7`。

不改原 24 列、读出字段、TRAIN RMS、q 顺序/公式、bank 参数/先验、0 分 tie-break 或任务生成器；不在新数据重算 RMS。0 LP、0 BP、0 GD、0 校准、0 字段选择。两个候选都报告；不能据新结果只留下较好者而宣称事前选定。

## 明确的生成律与强基线

沿用 R2 固定源码 cd00163976b05174ff207b935dad3917942df479 的 tasks.py/model.py，核心依赖与两份 evidence NPZ 见 SOURCE_MANIFEST.json。每个 predictor 仅接收原 numeric32 观测，第 0 维为带噪 ±1，其余为独立干扰。族、真值、seed、p/h、未来切换时点均不传给实际 predictor。HCSN 在终端真实执行零 query；q 对最后观测状态取值，不额外做一次 hazard 转移。

| index / 场景 | N | p | 潜在规则 | 每场景 seed 范围 | 角色 |
|---|---:|---:|---|---|---|
| 0 static_iid | 64 | .65 | 初态不变 | 67010000…67010127 | 改善 |
| 1 markov_iid | 64 | .8 | t>0 hazard .125 | 67110000…67110127 | 保护 |
| 2 forced_iid | 64 | .8 | t=48 前翻转 | 67210000…67210127 | 保护 |
| 3 static_long_shift | 128 | .6 | 初态不变 | 67310000…67310127 | 改善 |
| 4 markov_high_hazard | 64 | .8 | t>0 hazard .25 | 67410000…67410127 | 保护 |
| 5 double_switch | 96 | .8 | t=32、80 前翻转 | 67510000…67510127 | 保护 |

t 从零起。每族 128 个镜像 seed 对，每 seed 正/负初态各一次，共 768 对、1536 条。原 PCG64 抽样顺序、未用 flip 样本的消耗、干扰与 query 全保留。固定 seed 规则为 67010000+100000×index+pair，pair=0…127；嵌套名单的规范 JSON SHA256 为 `a6c99ea32bdd7e8127bfe4c2053af2445d29f9099bba7692d47eeafa0677fcb7`。它与 R2 的 12/13/14 百万范围不交叠；旧后继 TRAIN 单位仍只用了 R2 TRAIN。

各场景等对数；仅作辅助汇总时，六族权重各 1/6，等价于 static/markov/forced 各 1/3、同类两个场景各占一半。主门槛始终逐场景检查，总体均值不能抵消保护族回退。

保留同 bank 的 unknown_bayes、原 fast/slow、clock_gate、固定含零专家的 hcsn_equal、last、majority、uniform，以及知道真实 p/h/切换规则的 known_process_bayes。后者不知道实际初态、潜在路径或噪声，是信息更强的过程先验对照。hcsn_equal 沿用原 sum(margins)/3，不重新称为两细胞数值均值。

bank 假设是每 episode 固定一个 (p,h) 的 12-HMM 均匀混合，网格 p=(.6,.75,.9)、h=(0,.02,.1,.3)。实际六族含网格外 p/h 及确定时点翻转；即使某族对应一个网格成分，其已知条件分布也不等于整个混合先验。因此需区分两个命题：

1. 在该声明混合律正确、目标为当前 z、只有同一历史信息时，b=sum(q_plus−q_minus) 的符号已是 Bayes 最优 0/1 决策。任何 HCSN+q 决策 d 的总体超额风险为 E[|b|·1{d≠sign b}]，不可能降低该律下的 Bayes 风险。
2. 本轮是在上述实际六族生成律上测量固定字段。完整 q 的 TRAIN 修复可达，不推出实际总体质量改善；错设也不自动意味着新字段更好。

每族同时报告两候选相对各自 parent、unknown_bayes、known_process_bayes 的比较，以及 HCSN 候选与 EWMA 候选的直接比较。报告使用浮点 b 的 bank-model disagreement penalty；它是该数据上的模型内分歧诊断，不把它命名为实际生成律的真实超额风险。独立检查还报告 exact-bank 与浮点 b 决策不一致的数量。

## 有限面板准入与区间

每个固定候选单独满足：

- static_iid 和 static_long_shift 相对其自己的 parent 各至少 +5 个百分点；
- 另外四族相对自己的 parent 各至少 −2 个百分点。

原 parent 的符号须与其 frozen fast 基线相同；结果仍报告两者数值，不把正比例分数叫逐位相同。固定决策均为 score>0 预测 +1，否则 −1。各族记录 accuracy、zero score、旧错变对 repair、旧对变错 regression、共同正确/错误和每镜像对的准确率差。

统计单位是 seed 对，不能把两镜像、两个输出行或复制 score 算作独立样本。每族使用 2000 次配对 bootstrap，seed=68000000+index，linear .025/.975 分位数，明确为描述性区间。另报告单比较 Hoeffding 95% 区间 mean±sqrt(2 log40/128)。12 个主比较（两候选×六族）另给同时 95% 的保守区间 mean±sqrt(2 log480/128)，只覆盖这些声明的族均值。

有限 +5/−2 门通过不自动意味着总体非劣性；区间很宽时照实保留。即使某候选通过，也不自动采用生产字段。所有失败、回退、点估计和区间都保留，绝不据本轮改阈值或字段。

## 状态因果消融，字段不再拟合

每条轨迹都沿原 R2 的合法状态合同：在 query 前分别清空 fast 或 slow 的 boundary/ready/memory，再各真实执行一次零 query，共额外 2 次 Stem.step。组合出 erase_fast、erase_slow、erase_both；EWMA 对应清空相同两个或四个标量。以上保留实际 q。

另将 q 替为均匀先验 1/24（reset_belief），保留原 H/E；以及同时 erase_both 与 reset_belief。这清除新增过滤状态，不以全零 q 冒充合法 posterior。全清后是固定常数分数，平衡镜像上应为 50%；未要求其分数必须为零。erase_both 保留 q 可直接揭示新增 bank 单独承载了多少效果，不能将其成绩归给旧 HCSN 状态。

消融比较基线为对应完整候选，主字段和决策阈值不变。新 q 在现有 ObservationBank 的同一次过滤中读出，不重放第二套 bank，也不从任务标签构造额外特征。

## 独立检查和数值口径

新 verify.py 不调用 HX 或 LP。它确定性复核同一 seed 数据、字段 SHA、实际特征/分数、每族计数/区间、调用数及冷消费记录。其生成器重构是原样复核，不增加独立样本。

对实际 F64 行与 F32 字段，独立 Fraction 内积以 gamma99 和 196×2^−1074 包围两点积/相减误差。所有候选、parent 和固定消融的实际读出都检查；旧原生基线的内部计算不由这个内积检查冒称全链证明。

另对全部 1536 条观察串进行独立整数 posterior 参考：冻结 F64 p/h 的精确二进有理数、精确补数、均匀联合先验；终端归一化，不加额外 query 转移。每条质量和 bit length≤111N+11。此参考另计 122880 事件 /1474560 hypothesis 更新，整 checker 120 秒内；不得中途扩预算。最大 q 误差须≤1e-12；用十六进分子/分母保留最大精确误差，避免 Python 十进大整数打印限制。

每个主候选另报告将 q 换成理想 q_star 后、保留旧 H 为实际存储行时，决策是否逐条稳定；有无法认证的行照实记数。combined_finite_panel_and_numeric_pass 要求有限任务门、q 误差门与该候选全部决策稳定同时成立。它仍不包围整个神经状态生成误差或未见轨迹。

以第一个 static_iid 正镜像，从同一冻结 NPZ 在新 Python 进程重新消费原输入并比对特征、q 和全部非消融 predictor 分数。该冷重放只消费同一历史，不生成新种子或增加样本量。

## 资源、完整代价与失败留存

- 正常 Stem.step 248832，真实状态抹除 3072，冷消费 130，总计 **252034**。
- 主过滤 122880 bank /1474560 hypothesis 更新；加冷消费后 **122944 /1475328**。整数参考另计，不能从总成本消失。
- 测量完整观察、原生核心、bank 过滤、终端/24特征、q 提取、固定字段读出与全程序时间。核心/bank 时间嵌在观察总时间内，不能重复相加。字段读出计时包括反事实特征构造。
- 记录原始文件字节、每字段 384 字节、q 的 24 列及 bank 最低 192 字节预测状态；还须计常量、诊断数组、对象和临时开销。EWMA 的四状态和同 bank 成本单列。这里只提供共同面板实测与操作/状态账，不将混合执行时间伪装成独立 EWMA 或 HCSN 的速度对比。
- 主程序与顺序冷消费共享 240 秒，整个 checker 120 秒，科学总计≤360 秒；监督 420 秒，1 CPU、1 GiB。包装器软 AS 限制为 64 MiB，唯一活动科学 worker 为 960 MiB，二者合计≤1 GiB；冷消费在主程序退出后启动，不与其并行。provider/Jupyter 服务自身开销不在这个应用进程限制声明内。Colab 优先，root 统一 fresh plan；profile 600 秒为更外层上限，artifact≤32 MiB。
- 参数、字段、源和 provider request 在派发前冻结。未知执行状态只 inspect/collect 原身份，不重派。输出必须新建；生成/前向计数在尝试前累加，历史启动日志、已完成逐例、部分家族与异常保留。失败即报告，不补选样本或扩大资源。

## 唯一受限入口（待审后才可调用）

```sh
python -B -m tools.hcsn.posterior_validation_20261230_r4.execute \
  --source-commit FINAL_FROZEN_VALIDATION_COMMIT \
  --fields tools/hcsn/task_margin_edit_20261230_r3/results/POSTERIOR_FIELDS_V1.npz \
  --output-directory NEW_VALIDATION_DIRECTORY
```

execute.py 顺序执行主程序、冷消费、独审，各用独立进程组；前两者共享 240 秒（冷消费自身最多 60 秒），独审最多 120 秒，合计科学时间上限 360 秒；超时立即向整个组发送 SIGTERM，5 秒后仍未退出则 SIGKILL，再最多等待 5 秒，不留下 cold 子进程继续计算。清理属于监督预算，不允许启动替代科学运行。原始成功或失败都会封装为 POSTERIOR_VALIDATION_V1.zip。仅做后续零 LP 复核时，可对同一实际目录调用 verify.py；这种复核需另计时间和身份，不能冒充原执行恢复。

源冻结阶段只进行语法/摘要核验，不执行这里的 seed、滤波、核心或数据面板。该面板最多支持这六个已知合成场景中的新数据表现，不是多模态基础模型或对 SNN/Transformer 的全面优势证明。

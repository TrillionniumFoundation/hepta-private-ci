# Paired rare-transition：新推导与一次精确有限验证

## 已完成结果

本目录给出两个层次的解析结果，并保留一次完整的新执行。

1. [METHOD_ZH.md](METHOD_ZH.md) 把同批完整价值小更新与稀有跳转集中界组合。输入、方法、脚本和依赖身份在 **`31755cf02e0c2bc1097882bb0598ee1f863d1c83`** 提交中先行冻结，随后才执行枚举。
2. [RARE_VARIANCE_SHARPENING_ZH.md](RARE_VARIANCE_SHARPENING_ZH.md) 利用方差增量自身的稀有性，进一步收紧原系数。在原冻结、新鲜数据和稳定传播条件下，处理风险尺度与时间步相等时原粗界的统计松弛。这是执行后继续完成的解析推导，原实验没有重跑。
3. [run_v1/RESULT.json](run_v1/RESULT.json) 的精确有限结果通过预设覆盖检查：原两条物理概率律不变，732,290 次分类全部已决，联合尾概率上界不超过 **0.000130876699292389221711210635**，小于预设的 **0.01**。

![Analytical bounds and exact finite result](RADIUS_COMPARISON.png)

曲线是固定时间步下的解析界，不是对不同样本量做了训练或抽样。右图仅对应本次固定 $n=128$ 实例。[plot_bounds.py](plot_bounds.py) 读取既有结果绘图，没有执行第二次枚举；浮点运算仅用于图形显示。

## 实际执行

执行发生在 2026-12-29 22:54:40 UTC。科学部分 wall time **3.080005353 秒**，CPU time **3.073869980 秒**；含启动和落盘的外层进程为 **3.258199686 秒**，退出码 0，stderr 为空。此处明确记录短时实际执行，不将其称为长时训练。

| 项目 | A 行 | B 行 |
|---|---:|---:|
| 完整计数向量 | 366,145 | 366,145 |
| 严格阈值事件向量 | 361,669 | 361,665 |
| 阈值内向量 | 4,476 | 4,480 |
| 未决向量 | 0 | 0 |
| 严格事件概率上界 | 0.000065444252202571590620020772 | 0.000065432447089817631091189863 |

向量数不是等概率样本数；不能把上述“严格事件向量数 / 总向量数”当失败概率。脚本按各个向量在原概率律下的精确多项分布质量求和，并核对两行总质量分别严格等于一。所有分类在首轮 32 位向外根号区间已决；64、96 位后备精度没有用于任何未决向量。

两条物理概率律分别为 $(378,1,2,3)/384$ 和 $(378,3,2,1)/384$。风险尺度 $\kappa=h=1/64$，样本量 128，完整函数对总数 2，固定阈值 $r=1/200$。由解析有理数比较，$r$ 同时严格小于原 rare 半径与收紧后的半径，后者又严格小于原 Hoeffding 半径。

## 结论的任务含义

本次验证的是已知完整终端表上的估计误差控制。两行的真实增量分别约为 **−0.04900740227** 和 **−0.04897867632**，因此这组输入也没有提供“新候选带来正收益”的证据。通过覆盖检查不等于通过采纳门。

执行计数：精确枚举 1 次，唯一计数向量 366,145，行分类 732,290；随机采样、模型训练、HIA 调用、原生核调用、生产采纳均为 0。结论不扩张为自然输入训练收益、完整网络能力提升或一般 RSI。

本补充对网格细化仅给出有条件的统计贡献结论。完整后继无隐藏随机性、完整函数漂移界、冻结后采样、总失败预算、传播权重稳定性都须成立；离散偏差、锚点误差、完整策略误差、真实成本和下一代消费另外验证。

## 身份与复现

| 对象 | SHA-256 |
|---|---|
| INPUT.json | `3cffbb7aa629abb24f8bc45b02d1690b01be29a12944ec86d9932a3a5a72d94e` |
| verify.py | `d62c96f3ed214364d32d629e553114265adcf824417d3eeb2789c4f2a1973686` |
| 原 METHOD_ZH.md | `b017e6487b48a1e0f851b6e2eee54e36dba6e15e6161b437b0aad256743db9b5` |
| 复用的冻结数学工具 | `a285c1f9fd022b6eacbb011612f1c029c1c578610c87c3f3b8818bc216e8f2c6` |
| run_v1/RESULT.json | `eee02affced5b893e0c16063a41d695fbb38216929d849a95870962ad4adcde5` |

[FREEZE.json](FREEZE.json)、[SUPERVISOR.json](SUPERVISOR.json) 和 [RUN_RECEIPT.json](run_v1/RUN_RECEIPT.json) 记录原始身份、实际命令、运行范围和结果身份。数学工具的 Git blob 为 `d2ad1b06685cccc6dd3355b718a3c446957c655b`；只导入其整数、有理数和向外根号函数，不执行旧主程序。

在仓库根目录运行，输出目录须尚不存在：

```bash
python research/cell_system_review_20261229/paired_rare_transition_verification_v1/verify.py \
  --input research/cell_system_review_20261229/paired_rare_transition_verification_v1/INPUT.json \
  --utility research/cell_system_review_20261229/paired_encoder_risk_bridge_v1/independent_finite_verification_v2/verify_v2.py \
  --freeze research/cell_system_review_20261229/paired_rare_transition_verification_v1/FREEZE.json \
  --output /tmp/hepta_paired_rare_reproduction
```

科学验证只需 Python 标准库。绘图另外使用 NumPy 和 Matplotlib。复现应保留提交中的原始字节与换行形式，否则预执行身份核对会拒绝。

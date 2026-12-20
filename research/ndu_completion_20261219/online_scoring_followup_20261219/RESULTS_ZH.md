# 已冻结在线 NDU 比较：sealed test 评分与逐例配对结果

日期：2026-12-19，America/New_York。来源固定于
`aa7b639acd3b3708f004fc6ee0c9791af3797a39`。

## 本次完成的工作

使用原有 `generative_controller/score_online.py` 对已经完成并冻结的在线
128 次模型调用执行最终评分。评分没有调用模型、重新训练 critic、改变决策、
挑选新的策略，或修改原始输入输出。原始执行的三个策略、全部 32 个测试输入、
全部四位参与者以及预先声明的三个 token 费用率均保留。

原 scorer 在第一次读取 sealed target 前，重新校验了完整原件、冻结源码、
critic、同一任务的输入、实际调用顺序、选择时序、tokens 和资源记录。
`scores/ADMISSION_PASSED.json` 先于 target 读取生成，随后 target 的
7,332 字节及 SHA256
`cdad7c12f42d33e22008519ee3df36750a5ecd022f99962ef381665a14806d18`
与原始选择 manifest 一致。最终生成 `scores/ONLINE_SCORES.json`，没有失败回执。

评分于 23:00:03.065369 至 23:00:03.779937（UTC−05:00）实际执行，
wall time 0.714249105 秒，exit 0。七份相关源文件在执行前后身份一致。
时间是本次本地评分时间；128 次 GPU 调用属于已保存的原在线执行。
精确命令、Python 版本、输入路径、源身份和终态在 `EXECUTION_RECEIPT.json`。

## 关键实测结论

**本次 NDU 策略与始终使用第一次输出的策略，在全部 32 个测试输入上的
初始原始文本、初始 token 序列、最终文本和质量完全相同。**
NDU 没有选择一次 refinement。始终 refinement 虽然又执行了 32 次调用，
但全部 32 个输入的评分仍与第一次输出相同；其中三份最终文本发生改变，
变化未改善已冻结的质量指标。

三个策略均为 0/32 完整 caption 恢复，缺失字符准确率均为 0。
已知字符准确率均为 1，是 `known_projected` 后处理保留可见输入的结果。
平均 byte-edit quality 的精确值为
`40239004361 / 69537811200`，约 0.57866366034。
这一数值与“所有缺失字符均未恢复”同时成立，不能用平均编辑质量单独表达任务完成。

| 原有策略 | 实际调用 | refine 次数 | output tokens | exact captions | missing accuracy |
|---|---:|---:|---:|---:|---:|
| NDU，η=1/256 | 32 | 0 | 261 | 0/32 | 0 |
| always initial | 32 | 0 | 261 | 0/32 | 0 |
| always refine | 64 | 32 | 513 | 0/32 | 0 |

下表为 rho=1 的全测试集经验熵确定性等价值；80 位十进制计算、显示 18 位
有效数字。它是这 32 例上的统计量，不是总体界或向外舍入区间。

| 策略 | η=0 | η=1/256 | η=1/64 |
|---|---:|---:|---:|
| NDU | 0.577527113555138672 | 0.545571780058600473 | 0.448556107006981875 |
| always initial | 0.577527113555138672 | 0.545571780058600473 | 0.448556107006981875 |
| always refine | 0.577527113555138672 | 0.514545576196921452 | 0.320871342415228462 |

NDU 相对 always refine 在 η=1/256 的显示 CE 差为
0.031026203861679021。两者每例质量相同，每例 always refine 都支付额外生成
费用，因此这个比较支持“避免无质量收益的额外调用”，没有建立 NDU 相对
always initial 的策略收益，也没有建立 decoder 学习收益。模型训练调用数为零。

## 四位参与者与时间记录

P17、P21、P24、P29 各八例，训练、校准和测试按参与者分离。
每位参与者的三个策略均为 0/8 exact captions、缺失字符准确率 0。
NDU 与 always initial 在每位参与者上的质量、tokens 和全部费用率 CE 均相同。

下面差值统一为 NDU 减 always initial，保留原始测量。

| 参与者 | 同一最终文本 | 生成 wall 差，秒 | output-token 差 | η=1/256 CE 差 |
|---|---:|---:|---:|---:|
| P17 | 8/8 | +0.057244135 | 0 | 0 |
| P21 | 8/8 | −5.350089925 | 0 | 0 |
| P24 | 8/8 | −0.076976267 | 0 | 0 |
| P29 | 8/8 | −0.398537274 | 0 | 0 |
| 合计 | 32/32 | −5.768359331 | 0 | 0 |

原在线运行按输入轮换策略执行顺序，并为各策略重新执行初始生成。
本次确认相同 seed 的全部初始文本及 token 序列实际相同，没有假定这一点。
仍然存在不同调用时段的 wall 差，其中 92.7489% 的合计差集中在 P21。
NDU 控制计算合计比 always initial 多 0.001683397 秒。单个轮换批次的
生成时间差不能归因于更少 token、更好的动作或算法加速。

原始批次记录为 128 次调用、9,683 input tokens、1,035 output tokens，
调用 wall 合计 52.266401368 秒，CUDA event span 合计 50.735606590 秒。
actor wall 为 101.753131276 秒，其中下载 9.918638422 秒、模型加载
14.033179522 秒、策略区间合计 54.168966060 秒，其余 actor 区间
47.584165216 秒。下载和加载属于其余区间，不能重复累加。
控制时间已包含在对应策略 wall 内，另列用于诊断。
actor wall 不包含完成 archive 后的外部回收/释放全时段，不作为完整账单。

## 独立数值复核与交付

`analyze_pairs.py` 在完整重新 admission 后，使用独立的完整矩阵编辑距离实现
核对全部 96 个“策略×输入”评分记录，再用 100 位直接指数求和独立核对
45 个“策略×参与者组×费用率”的 CE 显示值。全部一致。
它保留三个策略对的 96 条逐例配对记录和 15 条组级配对记录。

- `scores/ONLINE_SCORES.json`：全部原 scorer 结果、成本、源和输入身份。
- `paired/PAIRED_PACKETS.csv`：每例、每策略对的质量、动作、tokens、call 数、
  wall/CUDA 以及全部费用率净收益差；无 target 文本。
- `paired/PAIRED_PARTICIPANTS.csv`：全部四位参与者与总组的配对差。
- `paired/PAIRED_ANALYSIS.json`：分析源、结果和 target 身份，96/45 项复核与范围。
- `REPOSITORY_INVENTORY.json`：固定 Git 树完整文件盘点。

重做原评分时，使用 `EXECUTION_RECEIPT.json` 的 argv，并将 `--out` 指向一个
新的目录。原始 target 可从当前保留路径取得，或从
`CURRENT_ORIGINAL_RETENTION.json` 指定的
`Hepta_NDU_Independent_Cohort_Originals_20261219.tar.xz` 恢复后核对字节身份。
重新执行配对分析时，给 `analyze_pairs.py --targets <同一原件> --out <新目录>`。
分析脚本不覆盖已有输出。保留 [数据署名](../generative_controller/DATA_ATTRIBUTION.md)，
源 annotation 的许可证为 CC BY-NC 4.0。

本轮闭合了原在线执行的 sealed scoring、逐例配对与成本解释。
自然四模态联合生成、共享 encoder/decoder 的 NDU 训练和新任务上的优于
匹配 static 基线的表现仍需新的独立实验。已揭盲的测试结果只能用于本次评价；
任何据此修改的新生成动作、critic 或训练规则需要另立训练/验证和最终评价方案。

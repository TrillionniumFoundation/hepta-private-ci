# 冻结独立队列：真实在线与离线评分

日期：2026-12-20，America/New_York。评分源固定于
`aa7b639acd3b3708f004fc6ee0c9791af3797a39`。

本轮闭合此前尚未完成的实际 sealed-test 评分：三个在线策略、23 个离线前缀策略、
三个预定 token 价格，以及四位参与者各八条记录全部保留。
没有重新生成模型输出、训练 decoder、修改评价规则、选择测试集赢家或改动历史失败结果。

## 已执行结果

| 在线策略 | 实际调用 | 输出 token | 精确恢复 | 缺失字符准确率 | 已知字符准确率 | CE，η=1/256 |
|---|---:|---:|---:|---:|---:|---:|
| 只生成一次 | 32 | 261 | 0/32 | 0 | 1 | 0.545571780058600473 |
| 固定 NDU controller | 32 | 261 | 0/32 | 0 | 1 | 0.545571780058600473 |
| 每条精修一次 | 64 | 513 | 0/32 | 0 | 1 | 0.514545576196921452 |

三者在零费用下的经验 CE 均为 `0.577527113555138672`。
离线 `input_copy` 对照没有模型调用；它在全部三个价格下的 CE 均为同一数值。
在线 NDU 与只生成一次的 32 组原始文本、token 序列和最终文本逐项相同。
精修有三个最终文本不同，但没有带来所报告质量指标的改善。
这些观测不支持生成内容优势，也不支持相对只生成一次的动态组合优势。

在线三个策略的模型调用墙钟分别为 17.561172245、11.792812914、22.912416209 秒。
NDU 与只生成一次执行相同动作和 token；单次旋转次序试验中的这个耗时差不能归因于算法加速。
实际整批 128 次模型调用合计 52.266401368 秒，任务墙钟 101.753131276 秒。
共享模型下载、加载及其他批次开销保留在批次账本，不任意分摊。
这批模型调用发生在原来的 Colab T4 试验；本轮新增的是 CPU 评分，模型调用数为零。

离线 23 策略是同一已留存轨迹的前缀重放，不能计为 23 个新的在线实验。
全部 12 个拟合策略在各自预定目标和终端表示下都选择只生成一次。
全部离线策略在 32 条 sealed-test 数据上的精确恢复与缺失字符准确率也均为零。

## 复现

取得原来已保存的以下三份文件，保持文件名与内容不变：

- `Hepta_NDU_Independent_Cohort_Originals_20261219.tar.xz`
- `Hepta_NDU_Online_Original_Execution_20261219.tar.xz`
- `Hepta_NDU_Critic_Original_Fit_And_Decisions_20261219.tar.xz`

对应 Library 身份保留在原目录的 `LIBRARY_RECEIPT.json`；本轮
`results/INPUT_VERIFICATION.json` 保留三份归档和每个成员的身份。
完整源码 checkout 必须包含冻结提交，然后从仓库根运行：

```sh
python -B research/ndu_completion_20261219/sealed_evaluation_20261220/replay_scores.py \
  --archives /absolute/directory/containing/the/three/archives \
  --work /absolute/new/extraction/directory \
  --out /absolute/new/results/directory
```

脚本首先逐字节核对评分依赖与冻结 Git 版本、核对全部归档身份，随后调用原评分器。
在线评分器在首次读取标签前写入 `ADMISSION_PASSED.json`，核对 96 个策略槽、
128 次实际调用、原始输出、完整费用和已冻结源/权重/决策。
离线评分器先核对原始权重与决策冻结身份，再读取同一目标文件。
本轮未向模型上下文输出测试参考文本。

`results/online/ONLINE_SCORES.json`、`results/OFFLINE_SCORES.json` 保留全部结果；
`results/*_EXECUTION.json`、stdout/stderr 和 `EXECUTION_SUMMARY.json` 保留本次实际退出状态。
CE 使用原评分器的 80 位 Decimal 计算并显示 18 位有效数字，属于有限记录的数值评估，
不当作总体置信区间。

## 另行完成的资源控制核验

原有 `../continuation_theory/verify_resource_qp.py` 已实际执行：33 个四通道正定二次模型，
2,112 个精确有理数目标差核对全部通过；独立 SLSQP 最大坐标误差
`1.8761119380261704e-7`。结果为
`results/RESOURCE_QP_RESULTS.json`，执行记录在本目录 `results`。

2026-12-20 合并 resource-control 研究线时保留了其原有
`../continuation_theory/RESOURCE_QP_RESULTS.json`；本轮独立执行的结果迁入上述
本轮目录。两次运行的全部数值、案例和源码身份完全相同，只有实测运行时长不同，
各自的执行原件保持完整。
这验证已声明的模型与数值实现；其中系数是数学例子，没有把它们冒充真实多模态生成动态。

## 接下来的科学问题

当前优先问题是让生成动作在固定的任务评价下产生有益补全，再检验当前可观察状态是否能预测
这种收益，并在同一费用下比较动态控制。单纯改变费用价格、停止阈值或解码后投影，不能替代
缺失内容恢复。新的生成动作、训练方法和特征族应保留原对照，并用新的独立数据验证。

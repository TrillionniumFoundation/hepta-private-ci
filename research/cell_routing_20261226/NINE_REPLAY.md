# 九臂原始动作复现与经验增益的逐项诊断

[预定方法](NINE_REPLAY_PLAN.md) 见 c4a9d71b。[原留出](../wsp_continuation_20261226_29b5/nine_readout/NINE_RESULT_SUMMARY.public.json) 仍然是同一批 512 对世界，**原统计通过数仍为 0 / 216**。新增的是完整动作复现、所有比较方向的经验诊断和归档恢复程序。未增加训练样本、重新抽取世界或修改统计门槛。

## 两次完整复现

私有压缩归档的输出清单有 4,114 项。逐文件核对长度与 SHA-256，另比对仓库五份结果的摘要。工作目录有 4 项缺失，归档内全部存在。恢复了 18 个基础文件、10 个学习侧文件、生成器投影、2 个评估侧文件、原评估驱动和 8 份模型。解析终局臂使用 E6 模型，只有提交方向规则不同。

[第一次](nine_original.json) 从工作目录读取旧世界、动作和锁定输入。[第二次](nine_restored.json) 从归档在新目录组装并重跑。两次均执行 68,515 次原模型预测。逐访问核对模型角色、公开输入及状态摘要、合法动作、决策时刻、全预测字节和实际动作。每个世界九臂两律共 18,432 个返回值，逐个核对联合分布、边际、费用、完成率、回报及决策期望。除时间外两份结果相同。在 4 世界试跑中，汇总器起初引用了不存在的全局返回计数。随后改为逐臂比对返回数，并单独核对总回调数。改正后重跑 4 世界和全部世界。未替换原模型或修改原评估器。

## 216 项经验结果

均值指净回报，尾部为损失的最坏 5% 平均，调用为期望任务决策数。非退化指三者均不变坏。J 为净回报均值减去四分之一尾部和百分之一调用。改善均按固定父臂和候选方向计数。六条件交集按同一有向比较计数。

|组别|环境律|非退化|仅要求 J 严格提高|三项都严格改善|非退化且 J 严格提高|
|---|---|---:|---:|---:|---:|
|IID|learned|6|17|5|6|
|IID|independent|6|17|5|6|
|OOD|learned|4|17|3|4|
|OOD|independent|4|17|3|4|
|合并|learned|6|15|5|6|
|合并|independent|5|15|4|5|
|总计 / 216||31|98|25|31|
|六条件交集 / 36||1|10|0|1|

唯一在六个条件都达到非退化且 J 提高的比较是 analytic_terminal 对 E6。其平均回报改善为 0.000251 至 0.040560，尾部降低为 0.000051 至 0.003491，决策次数恒等。learned 下 188 个世界方向为正，836 个不变。independent 下 172 个为正，836 个不变，16 个为负，其中 IID 11 个、OOD 5 个。六个条件上的正均值不能保证每个世界改善。另有九对在六个条件都提高 J，但不能同时保持三项非退化。

## 算法与复算

[nine_marginal.py](nine_marginal.py) 用有理数从每个联合分布重建边际与期望，在同一经验混合内按每个世界等权聚合。合并组将两个分组的支持放在一起，只求一次尾均值。总质量缩放至 2⁹⁶ 的整倍数，每个原子向下取整。残余质量分别移到最小和最大损失处，两种结果按随机序包住真实分布。最坏 5% 以整数质量精确截断边界原子。均值和调用按双向有理数界累加。使用同一批世界的配对方向计数，但不假定不同世界轨迹一一映射。[结果文件](nine_marginal.json) 中区间端点需除以 10¹⁸。每项正负均可判定。数值包围只约束旧样本的算术误差。

[5 组回归](test_nine_marginal.py) 覆盖全部分组、78 个已发布比较的四项区间与通过标志、18 个合并臂的三项区间、分数原子、先混合后截尾和非法记录。无需私有输入即可在本目录运行第一条命令。其余命令需要原始私有包。MODELS 下八个文件为臂名加 .json.gz。两个 ZIP 分别为 E6_FRESH_HOLDOUT_SOURCE_PREPARED_v1.private.zip 与 FRESH_HOLDOUT_ARCHIVE_CONTROL_Q1.private.zip，TRUTH 为固定的 truth_transitions.npz。使用 Python 3.14.4、NumPy 2.3.5 和原 GNU x86-64 浮点环境。

```sh
python3 -B -m unittest -v test_nine_marginal
umask 077
python3 -B nine_marginal.py "$ARCHIVE" audit.json
cmp audit.json nine_marginal.json
python3 -B nine_material.py "$ARCHIVE" "$TRUTH" "$MODELS" restored "$PREPARED" "$CONTROL"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 BLIS_NUM_THREADS=1
python3 -B nine_original.py "$PWD/restored" "$PWD/restored/old" 1024 replay.json
```

[恢复程序](nine_material.py) 只在新目录写入指定材料。[复现入口](nine_original.py) 在载入前核对冻结摘要，运行时沿用原始浮点控制和动作一致性检查。私有原始世界、动作、权重和外部路径不随本报告发布。

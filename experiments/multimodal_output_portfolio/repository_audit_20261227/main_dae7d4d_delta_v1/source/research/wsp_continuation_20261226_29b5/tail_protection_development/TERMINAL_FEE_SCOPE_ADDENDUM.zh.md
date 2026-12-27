# 终端费用与费用域：对尾部保护草案的补充核对

本补充保留 `TAIL_PRESERVING_TERMINAL_GUARD.zh.md` 的原字节与 SHA，不改变已完成九臂实验。

## 实际 E6 PMF 在 SUBMIT 分支不另加费用

已只读核对冻结的 `policy_flow.py`，SHA256 `5a3dd88f85fdef864d1bb1d8372141367da5a891bbd698f82901beea81d70282`。`ReachableOriginalPolicy.evaluate` 对动作 4/5 直接把质量放入 `(1−fee, tick+1)` 和 `(−1−fee, tick+1)`，随后增加 completion；它没有另收终端费用或额外惩罚。费用只在继续分支按 `Fraction(float(child['charges']−state['charges']))` 累加。终端决策计入 N，但不因此另产生 monetary fee。

所以草案中的 f 正是这个原评价器的最终累计费用，最大终端损失为 `1+f`。若任何后续运行时增加 SUBMIT 交易费、滑点或其他终端罚项，必须重建最大损失上界和固定 η，不能直接沿用这个结论。

## 费用与 tick 的范围不能只靠当前状态声明

原评价器对每个增广状态检查精确累计 fee 在 [0,2]，并检查 tick 为 0..6；继续转移须使 tick 恰增加一，tick=6 禁止继续。这是逐运行的拒绝条件，单凭这些检查还不能声称所有未来输入都属于合法生成域。

已经冻结的原来源域分析 `reference/statistics_assets/design_source/SUPPORT_RESULT.public.json`（2,996 B，SHA256 `610c8c0d5359310df587c8ee092dff82b692003f3dca38bfc349ae6fafe4ac97`）给出更强的有限控制域结果：reads≤3、repairs≤failed completions≤reads、最多 6 次继续；IID 原费用上界约为 0.525，OOD 约为 1.05，并另加 2^-40 的舍入余量。两者都严格小于 2。它还报告最大实际 F64 charge 误差分别为 `17/144115188075855872` 与 `41/144115188075855872`。该分析绑定了原 `joint_task.py`、`run_kaggle_holdout.py` 和 `joint_protocol.json` 的字节。

本次没有重跑该控制域穷举，也没有把原报告升级为新的全机器证明。最终新实验需要把这个源域证明、原生成器、`initial`/`successor`/`legal`、浮点环境与每步运行断言共同绑定。来自其他状态构造器或其他收费规则的输入不在此保证内。

## c=0 的开发对照更简单

固定费用上界 `Fraction(charges)+tick×2^-52` 在非负 charges 与 tick 下，只有 tick=0、charges=0 时可能不大于零。于是 c=0 保护等价于“只在原初始状态且父动作已经是 SUBMIT 时替换方向”。此时尚无费用增量，最终 f=0，完全不需要从非零历史费用推算上界。

旧九臂保存了所有候选在初始状态的真实完整预测。若父在初始状态 SUBMIT，原完整 PMF 的 N=1、fees=0，改方向只需把净收益的 ±1 两个原子互换；若父初始动作不是 SUBMIT，整个父 PMF 原样保留。这个开发反事实可以用保存的实际输出精确推导，不新增 Actor 或环境展开。它仍是新的受执行保护计算图，并且旧样本仍只属于 development。

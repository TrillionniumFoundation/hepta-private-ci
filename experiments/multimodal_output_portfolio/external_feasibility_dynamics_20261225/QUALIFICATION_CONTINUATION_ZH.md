# 资格续接合同：保留首失败，复用完成切片

## 状态与唯一修复

原完整冻结 c0afe2398e59488c031d43d484314286f2c2b581、manifest 91cac0d0 的首次资格 exit 1；其状态永久保留。已保存两个完整 Library 原件及 SHA。失败位于纯线性 fixture：journal 的位置参数 phase 与 trial event 的同名字段相撞。原 accepted decision 已写入，但该 trial 没有提交为 optimizer update。

本修订对 optimizer 只改一个日志调用：将原 event 作为 trial_event 嵌套传入 journal。decision.json 的 phase、数值、状态及字段原样保留；参数更新、比较次序、费用、阈值、32/32 迭代、12 个步长、4 完整迭代一段、候选序号与数据种子均未变。

## 不是重跑，也不是恢复纯 fixture 的中途状态

新显式模式为 qualification_continuation。入口不再调用旧 feasible_qualification.run；不导入或执行 math_checks、atoms、search_checks。以下完成切片仅通过原件身份和保存的成功结果获得资格依据：

- 1260 个联合 target/token/path 原子的独立求和。
- 30 个完整梯度比较、12 个漏链比较、4 个 baseline/constraint 输入比较。
- 84 次已付差分前向、共享基准前向及两次 reverse 的原结果。
- 3 个纯搜索语义例与 4 个纯搜索早拒绝。

完整原失败 results 文件集合由固定 FILE_MANIFEST SHA 及每个成员字节核验。原 29 个源码成员同样全部核验；新源仅允许改 5 个接线成员和加入 5 个续接成员。其余 24 个原成员（包括数学、完整原科学协议、搜索、fixture 和拒绝资格）逐字一致。feasible_training 还须恰好等于原文本替换那一个日志调用。原结果的 source、输入、parent、物理 anchor、law、host/Python/NumPy 绑定必须相同；新的 execution source identity 单独记录。

首失败纯 fixture 已付 3 次 assessment（base、gradient、trial），有 1 个 accepted decision、0 个已提交 update。原件不删。新纯 fixture 从其声明的初始点重新开始，不称为断点恢复。35 步连续布局与 9 段布局各执行 71 次纯 assessment，共 142 次；停止边界的额外纯 assessment 另按实际记录。原已付 3 次不混入新增计数，也不被抹掉。

## 新执行范围与工作账本

新一次受控资格仅完成尚未完成的原固定门：

1. 为 exact tree/objective 绑定拒绝资格建立 1 个新 FeasibleEvaluator、1 个完整 base 前向；gradient=False，不做新 reverse。
2. 从头检验原纯连续/分段 parity 及两个停止边界。
3. 原 actual-cache 资格：1 个独立 Emit 构造、2 个完整前向，restore 本身零模型调用。
4. 原 24 个调用前拒绝例；原 1 个完成 forward 后故意阻断 reverse 的 paid-prefix 例。

因此新增 4 棵两行完整树、2 次 Emit3 构造、0 次有限差分、0 次 reverse。原声明的实际 step 边界计数为 1280 次 qvi_step、2560 row-ticks；initial_state 6 次。完整参数、状态、原始计数与失败前缀先保存。最终 NEW_QUALIFICATION_WORK.json 从不同原计数文件求和并核验，不从预期代替实测。

组合资格成功时，新 PHASE_RECEIPT 和 QUALIFICATION 描述“旧数学切片 + 新剩余门”的有来源组合；不会把原 PHASE_RECEIPT 的 failed 改为 passed。新的 source 资格不等于重新运行了数学差分。

## 同环境资源估计

g_max 使用原唯一完整 shared forward + external/NDU 两次 reverse 的实测 1.0316115679997893 秒；其执行数学成员与全部依赖保持相同字节和同一个实际环境。f_max 取原完整 forward 最大值与新 base/cache 实测跨度的最大值。它们仅用于原已冻结的调度估计，不是最坏时间证明。

后续训练只接受本修订成功的 qualification_continuation receipt、相同新 binding 和完整原始结果 manifest。仍用原资源公式、实际 600 秒外部进程组监督器及 570 秒内部上限。资格外部 120 秒、内部 110 秒、1 worker、0 自动重试。完整归档后 128 MiB 本地 transport 门不变，不声称沿用云的 32 MiB 合同。先保存 Library 原 ZIP，再生成可公开摘要。

## 前置身份检查与覆盖范围

实际监督器先核新完整 expected manifest 和每个新源字节，再启动 wrapper。wrapper 与 child 的纯标准库 admission 都先核原失败 results、原完整源码、相关全部依赖、输入和环境，之后才允许导入科学模块。输出阶段再核相同原件未改变。

该修复闭合一个已暴露的日志消费者接口问题。首轮已经验证数学的范围与尚未验证 optimizer/后续训练的范围明确区分。原主审及独审均未在首轮前发现此消费者冲突；本次不能把此前定点数学/结果保全审读扩展成已覆盖全部接口的声明。


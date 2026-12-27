# 相同边界读出比较：独立登记的执行恢复

本目录是 `matched_readout_training` 原登记实验因主执行环境丢失后的新恢复尝试。原尝试终态不可得，最后可核验记录为 19/27；本目录不把缺失记录推断成成功，不将新结果补写到旧运行。完整中断记录保存在 `INTERRUPTED_ATTEMPT.json`。

## 科学问题和比较保持一致

原数学 core、单次 worker、27 次 controller、`PROTOCOL.json`、理论、优化合成检查及独立优化检查逐字节保留。3 个 case、3 个 arm、3 个 repetition、轮换顺序、120 秒单 worker 上限、零初值、全部精度门和成本归属不变。主要比较依然是 SVD 与同样支付目标 SVD 成本的 shared-SVD L-BFGS；native L-BFGS 是条件数对照。任一比较的固定重复不全部合格时，原 controller 不给速度比。

`PROTOCOL.json`、`README_ZH.md` 和 `SOURCE_REFERENCES.json` 保留原登记时的历史表述；新增恢复范围和执行路径由 `RECOVERY_PROTOCOL.json`、本文件和新的 `SOURCE_FREEZE.json` 规定。本次恢复不是未经观察的新数据验证，不把此前暴露的样例当作独立确认。

## 存储路径与历史身份分别校验

预处理源码只改变路径关系：真实上游文件从当前 Git checkout 的同级 `probability_resume_v2` 读取；原执行 receipt 中的 model、output 和 script 仍必须等于历史绝对路径。`--model` 选择当前存储目录，六个模型文件仍必须与原冻结摘要相同，且前后均核验。历史 receipt 不重写。

原上游 commit `1613f69c3ae2d9f19f5a4d955e30f4aef9058893` 和新发布 commit 的真实 Git objects 必须可供 `git show` 读取。冻结源码和输入字节校验不能绕过。准备阶段只提取 `hidden`、`protection_hidden`、`logodds_boundary`、`targets`、`writable` 五个成员，绝不使用旧候选权重作为初值。

新准备产生的三个 NPZ 必须逐字节等于原准备已记录的 SHA256。新输入 manifest 的路径、源 commit 和冻结摘要会变化，故 manifest 摘要变化属于明确的执行位置变更；实际数组档案摘要不允许变化。`run_recovery_study.py` 在启动任何 worker 前强制检查这些摘要，结束后再次核验。摘要不符就停止并报告，不能修改预期值来接受差异。

## 执行顺序

1. 发布全部源码、新冻结、恢复协议及合成检查结果，独立核对修改范围。
2. 在 ROG 隔离 CPU 环境准备源和六个模型文件；精确验证 NumPy 2.3.5、Torch 2.10.0+cpu 和原 L-BFGS 文件摘要。Python patch、平台、BLAS 实际版本另行记录。
3. 运行 `prepare_registered_inputs.py --check-only`；这只校验文件字节和历史元数据，不打开实际 NPZ 成员、不加载模型。
4. 用新输出目录运行一次准备，再用真实 manifest 摘要运行 `run_recovery_study.py --check-only`。
5. 用 `run_recovery_study.py` 启动完整 27 次计划。全部 worker 顺序执行，同一任务的真实模型验证和训练不同时占用计时资源。外层 controller 上限 3600 秒，无自动补跑或选取最佳结果。
6. 保存全部 worker 结果、候选、日志、receipt、准备记录、输入与最终汇总。执行完成与科学质量合格分别记录；完整执行但质量不达标的比较保留失败，不强行给出速度比。

参数使用 `--source-commit`、`--input-manifest`、`--input-manifest-sha256`、`--output`；准备阶段另用 `--model`。所有输出目录必须新建，已存在目录不覆写。完整参数与最终冻结版本由运行 receipt 记录。

## 恢复检查

原 28 项准备合成检查通过。新增 40 项恢复检查确认九个科学/历史文件逐字节未变、原准备函数除终端身份引用外语法树相同、损坏档案/manifest/历史 commit/协议摘要会被拒绝，并用模拟 controller 分开检查全部合格、完整运行但质量不合格、未完整执行三种终态。合成检查不打开实际样例，不导入 Torch，不启动真实 worker。

本目录研究固定特征下的条件读出求解，不衡量整模型训练速度，不证明表征学习或泛化改善，也不把 NumPy/Torch 实验称为 HIA 原生实现。

# 联合训练评估保存工件复核协议

本候选由 `score.py` 的作者另行实现，属于计算组织不同的保存工件复核，不声称作者身份独立。root 与另一审阅者应静态交叉审读后固定本目录六源，形成 `SOURCE_FREEZE.json`，再由 root 授权一次运行。当前仅写源和 AST 检查，没有 import 候选、读取 validation 目标或新评估输出。草拟期间 root 提供了部分汇总数值；这些数值不决定输入、比较对象或容差。

## 固定输入与运行边界

科学源码版本 `897d7ff62f206a54ffb616fa532b34701c9eb75c`，冻结 SHA `8e635b7b98affde0bd21b3c5d2261e0f1be50e9abefbe4a658b84a475c0a52da`。训练版本 `ecbb793d13f54ffd9f432f40f889abe613f8a0e5`。三个已成功阶段的退出收据、RESULT、MANIFEST 哈希及成员数写死在 `audit_common.FIXED`；不得接受另一次运行或修改收据来匹配。

CLI 必须提供 `--audit-freeze-sha256`、`--evaluation-source`、`--training`、`--training-receipt`、`--export`、`--export-receipt`、`--score`、`--score-receipt`、`--targets`、`--output`。目录可以搬移，绑定字节不得变化；输出须为新的独立目录。解释器固定 CPython 3.12.16 / NumPy 2.3.5。外层保存真实命令、stdout/stderr、退出和耗时，设置 180 秒有界超时，不自动重试。

按标准库完整验证 training 149、export 183、score 104 个清单成员及真实退出收据，核对 12 个 fit 的 7,200 条更新、21,600 条调用事件、训练摘要引用和科学源首末身份，之后才首次 hash/打开固定 359 行目标。训练工件只按字节和 JSONL 元数据验证，不重新优化或解码 checkpoint 权重。

## 数值与路线复核

按 18 个策略、108 个批次读取已保存概率和连续图片。先由 `p0/pt/pit` 与三类保存的 actor 概率重建 stochastic/greedy 或 fixed 叶律；greedy 只对已保存概率取 argmax，不计算 actor 网络。

计算组织与评分器不同：显式逐像素求前景加权平方误差，逐初始 token `i`、新 token `j` 和路线逐项累加。STOP/I 的最终 token 为 `i`；T/TI/IT 的最终 token 为 `j`。TI 图片按新 `j`，I/IT 图片按旧 `i`。每叶先算 `1_correct * (1 − MSE)`，再以概率加权；不使用准确率与平均图像质量的乘积代替联合质量。

独立求和结果与保存数组的预定绝对容差：质量/效用/准确率/MSE/路线概率 `2e-12`，MAC `2e-8`；叶分解及概率归一化 `2e-13`。这些只是浮点求和顺序差异的允许范围，不能改写目标或掩去负值。实际路径概率/图像/公共特征与批量输出的容差沿冻结导出合同分别为 `2e-10` / `2e-11` / `2e-11`。

检查全部 6,462 条保存路径的 started→returned→verified 顺序、真实返回数组、token/route、候选 STOP 保持、actor/生成器层清单与 MAC、预算、已用动作 mask 和 forced STOP；不执行原路径函数。保存 RNG 的端点、连续链、概率和 token 合法性接受检查，不新增抽样，也不将其称为 SeedSequence/PCG64 独立重放。

## 全量表与配对

保留并核对 48 组每输入数组、64 条策略汇总、640 条策略类别行、48 条配对汇总、480 条配对类别行、48 个配对数组及 24 条 train/validation gap。pooled 先按同一 input ID 平均三个 seed，再相减。正/负/零严格依据保存 F64 数组，判零阈值为 0；独立求和容差不参与符号分类。

全部 12 个 pooled 主比较来自 joint 的 stochastic/greedy/actual × actor_only/generator_only/static_T/initial_dynamic。对静态比较者，两个期望模式对应 fixed，actual 对应 actual。所有十类诊断及负收益输入计数都保留；不重新选择 seed/模式/策略，不做 bootstrap。

`AUDIT.json`、中文说明及其完整 `MANIFEST.json` 写入新输出目录。失败保存到达范围、异常及末次可得身份，不改任何原件，不换容差重试。通过仅说明这些固定已保存工件在规定检查内一致；不能证明作者独立性、新输入泛化、逐输入改进、训练全局最优或推理提速。

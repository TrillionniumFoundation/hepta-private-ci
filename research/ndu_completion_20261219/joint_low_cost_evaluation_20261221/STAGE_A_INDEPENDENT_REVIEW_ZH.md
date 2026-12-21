# 联合学习后固定验证 A 组：独立静态审阅

## 结论与范围

四份候选共 424 行，均已逐行阅读、独立核对 SHA256 和字节数，并只作 AST 解析；未发现确定错误。作者清单 SHA256 为 `998fbdcc30f7dff927655f87c0231bee7f7c546ec782bb1c639165c4d7599b69`，原字节和四份候选均随本审阅封存。本轮没有 import 候选、打开训练原件或 validation 文件、执行模型、枚举生成树或运行路径。

当前结论仅限 A 组。`paths.py` 与 `score.py` 尚未纳入此报告；它们正在按分工补齐，不是本组源码的缺陷，也不能由本报告提前认定正确。完成源闭包、独立审阅、冻结和发布后，才可另行授权首次评估。

| 文件 | 行数 | SHA256 |
|---|---:|---|
| eval_common.py | 127 | 80ad260323ee47add2a392cd080f753736d7ce5a3ad47b12bff562063611e755 |
| checkpoint_gate.py | 101 | e599492ffc5d9f47566338c99a50d1f26c67a195f351584e07dcec24634be118 |
| laws.py | 55 | d66f88d28b47ee286a1eeb6d0fbe86300b66f508ff9b3edd65ec5d9ea37f6ee0 |
| export.py | 141 | c3968b776737e8ae0ef1e2579bc2357108a42b8e7856756eeca0efa7d12ec43a |

对照来源为固定训练 `model.py`、`train.py`、`common.py`，以及固定 `frozen_generator.py` 和 `linear_actor.py`。两份 NumPy 参考源码的实际摘要与候选声明相符；完整来源身份保存在 AUDIT。既有协议同样保存原件。本次不重复运行训练资格或重新证明已审核的联合梯度。

## 1. 训练终态与完整更新链

`training_gate` 先核实际训练执行回执摘要，要求约定 schema、actual_exit_code=0、terminal_state=succeeded，以及 output_complete/output_durable/exit_confirmed 均为真。回执必须指向固定训练发布 `ecbb793d13f54ffd9f432f40f889abe613f8a0e5` 与 freeze `6495e0d549b6cb5e325916b7ca598b8bd87442610b4f469a2df0037fef74355b`。再按回执指定 SHA 验证完整训练 MANIFEST、所有成员字节及训练 RESULT 身份。

代码要求三个 seed 与四个 arm 按预定顺序全部 attempted/completed，not_started 为空，总计 7,200 次完成更新；每个拟合必须完成 600 次。逐 seed 重建固定批次索引，并与保存数组逐项比较；每次 update 的批次摘要与 seed/arm/step 都必须对应。每个拟合还要求恰好 600 条更新记录和 1,800 条 attempt 事件，依序匹配 update_started、optimizer_entered、update_completed_and_logged。因此全部 12 个拟合需要核对 7,200 条更新和 21,600 条有序事件。

各 fit 的嵌套 MANIFEST 也须完整，fit RESULT 必须与总 RESULT 的相应记录相等，最后一步参数摘要必须等于最终导出摘要。候选没有筛选 fit 或 checkpoint 的入口。顶层成员数由实际完整 manifest 决定，并在 gate 摘要中记录；本审阅没有读取或重新认证父任务已报告的 149 份训练原件，不能把源码检查改称这些原件已经由本轮再次审核。

## 2. 参数、固定部分与坐标转换

参数文件使用 `allow_pickle=False` 读取；generator 的 16 个数组和 actor 的 6 个数组都要求确切键集合、形状、F64 dtype 和有限值。generator 的原始字节按训练参数命名转换后与 `parameter_before/after` 比较；α、β亦分别与训练记录绑定。四组起始参数摘要必须逐项相同，μ/scale 也必须逐数组相同；每组的 μ/scale 在训练前后不得变化。

冻结参数检查同时要求训练记录的 fixed_parameters_unchanged/buffers_unchanged 为真，changed_parameters 属于该 fit 的 trainable 集合，以及集合外所有最终参数摘要都等于初始摘要。这里的 trainable 集合来自已由完整训练回执绑定的 fit 原件；它不是允许评估阶段重新指定训练组的自由参数。

折回式为 `W = α / scale`，`b = β − μ @ W`。源码要求保存的 W 精确一致，b 在预先声明的绝对容差 2e−11 内一致。完整生成树随后在全部 120 个公共决策节点对照标准坐标和 raw 坐标 softmax，要求概率误差不超过 2e−10；greedy 首索引差异另行计数，并未被静默当成必为零。因而报告应区分概率容差和实际确定化动作一致性。

## 3. 完整终端分布及压缩表示

dynamic 使用固定完整树，按照 STOP/T/TI/I/IT 的 10/100/100/10/100 个终端保存 320 叶 stochastic 与 greedy 概率。greedy 只把 actor 分布替换成首索引 argmax 的 one-hot，p0、pt、pit 仍保留随机文本生成。route_macs 明确使用每次 actor 288 MAC，与训练模型和协议的 6080/9568/14496/11296/14496 相符。

static_T 单独计算 p0、pt 和初始图像，只形成 100 叶分布并收取 8992 MAC；不运行 image refiner 或 actor，也不把 dynamic 费用混入静态基线。两种 static 身份分别读取本 seed 的初始 generator 和训练后 static_T generator。

压缩初始图像成立，因为 image0 只依赖 h 和 image head，不依赖初始 token i。TI 图像输入为 h、新 token j、image0；执行 T 没有改变 image0，image refiner 也不接收旧 token i 或文本概率，因此图像可仅按 j 保存。源码不是只依赖这项推断，而是要求完整 image0/image_ti 与压缩后 broadcast 的数组精确相等。I 和 IT 的图像仍保留旧 token i 的索引，不能使用 TI 的压缩方式替代。

完整终端质量需要 label/target，未在 `laws.py` 中计算。该模块只输出目标盲概率、图像、动作分布和路线费用；检查有限值、图像范围以及非负且总和为一的终端 mass。压缩数据的最终 reward 展开及指标统计仍需审阅后继 score.py。

## 4. 导出顺序与身份闭合

输入入口只接受固定 SHA 的 x/id 文件，要求 359×128 F32、合法数值和 visibility 位，以及 359 个合法唯一 int64 id。导出源没有 target 参数，也不通过 label/target 选择路线。它先读取全部固定训练来源，之后只读取上述公开输入；固定训练集的历史质量摘要属于来源记录，不被送入生成函数。

每 seed 预先列出全部六种策略，总计 18 个身份。initial_dynamic 与 initial_static_T 都使用同 seed actor_only 拟合的 initial 导出；其余身份使用自己的第 600 步最终导出。每种策略分批保存完整生成规律，再记录每条实际路径的 started、returned、verified 事件；只有核对完的路径才进入 samples 和计数。完整计划要求每策略 359 条、总计 6,462 条，任何首次异常都会停止后续计划并保留 partial。

开始和结束都重新核对七源 freeze、两份 reference、validation 输入；结束还要求训练完整 MANIFEST 和真实训练回执摘要未变。导出的 RESULT 把全树枚举和实际路径连同保存成本归入测量时间，没有把 646432/37792 的全树逻辑成本冒充单路径推理费用。

## 5. 仍待单独核对的部分

本组源码只接收并记录 `--publication`，没有在程序内对该字符串执行 Git blob 回读；实际源执行绑定由传入 freeze SHA 和全部成员字节完成，发布身份仍须由父任务的预发布回读记录证明，不能单凭 RESULT 的 publication 字段证明发布事实。

后续必须独立核对 paths.py 的随机序列、实际调用、预算与 payload，以及 score.py 的压缩叶展开、质量公式、同输入配对、重复使用 validation 的解释和真实生成退出门。导出自身写出的 passed 仍不能替代调用者保存的实际 exit 0。当前没有任何新评估结果；更不能从这项静态审核推出质量提升、端到端加速或全局最优性。

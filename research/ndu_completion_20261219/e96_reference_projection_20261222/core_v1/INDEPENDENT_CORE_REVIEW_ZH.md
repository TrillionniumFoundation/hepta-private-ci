# E96 四核心独立静态审阅

审阅对象是 SOURCE_MANIFEST.json 固定的十件载荷及清单，共 51,010 B。独立审阅者对十一件进行了首末全文字节核同，并对照原 reference_graph、fit_reference、proposal_core、model、forward_ledger、exact_cost、prepare_costs 和 baseline_adapter。Root 另外完整读取全部十一件，并审读四核心及接口。这里记录源码结论；没有执行新模型、反向、LP 或资格。

## 图与原切片

同一 tree、actor、terminal_mass 前向及三个 moment 保持，15 次 Dense 注册调用不变。每个 moment 的一次 autograd.grad 同时返回有序 64+32 参数块，三次反向的 retain_graph 顺序保持。新增 HiddenLedger 捕获第 7 号 I 分支 image_refiner.2 输入并核同 SHA，不额外调用模型。

根目标的导数采用负的 moment 导数之和除以五倍 moment 之和。均值、derivative sums 和旧 64 维最终切片均要求精确相等。后继 driver 仍必须核每一行旧三个 moment、3×64 梯度、四组 320 叶字值和旧 trace hidden 输入 SHA；聚合相等不能代替这些检查。

## 成本延拓

新成本精确累加保存锚点与 reference batch hidden 的 dyadic 交叉矩阵，再乘同一原模型的 actor 系数及 output weight。旧 64 维成本另行重算并强制等于原 c。

旧 c 相等不能验证新乘子的 output weight，因为旧切片不使用 W。driver 必须绑定同一 STEP600 的 image_refiner__2__weight。新 hidden 与旧 row-wise 图像、概率组成的是明确声明的锚定参考延拓；不是整数 q+ 成本的实际梯度，参考到实际的误差仍需后继验证。

理论采用的 atanh 表达式在 hidden=±1 时取饱和常值延拓。也可用 (h+tanh t)/(1+h tanh t) 表达有限 t 的同一延拓，导数为 1-h²；不得将边界输入排除后仍声称覆盖全部实际字值。

## 精确运算登记

每 seed 的 Fraction 检查：Aggregate.add 297,984；成本初始化 2,433；成本前缀 66,560；Cost.finish 8,481；admit_old 2,125；Aggregate.finish 1,060。合计 378,643，三 seed 1,135,929。

每前缀 4,419 次 dyadic 操作和 97 次 dyadic 浮点输入。三 seed 共 67,875,840 操作、1,489,920 输入、15,360 count products 与各 15,360 次 anchor rounding attempted/returned。其受控结果经过 16,384 位门。解析、比较、GCD 和 Python 内部操作没有被伪称逐项计数；driver 附加运算必须另列。

## 对偶投影

旧 primal/dual 的可行性与目标同值实际由代码检查。新组合为 b0+lambda1*b1+lambda2*b2-lambda3*c_new。输出只给 V_old+rho*L1 的条件上界；一个保存对偶的残差非零不是严格增益证明。rho 尚未选择，全部旧最优对偶尚未检查，新 LP、候选和实际五门均未执行。

## 尚需接线

33 个唯一输入声明长度合计 26,296,177 B 仅为 metadata，不能代替完整首末读取、解压、runtime 和父端重核预算。driver 须冻结严格 EOF、数组形状、输入 ID/prefix、实际资源上限、失败部分产物，以及模型字节、flags、grad 和 observer 的恢复。完整准入保持未完成。

本静态审阅未发现确定的核心数学或实现阻断；该结论不覆盖未冻结的 driver 或实际复现。

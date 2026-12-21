# LP 系数到三个真实端点：下一独立实验的固定设计

本文件是后续源码与合同的准备范围。它不属于本 LP PROCESS 的执行菜单，不授权自动启动模型。只有已正常接收的非空 COEFFICIENTS.f64le 才可绑定后续 INPUT。没有合格LP向量就保留无候选出口，不把旧方向重放成新结果。

## 基点、方向与实际参数

继续使用原θ0、原48条F32 VJP文件、原保护投影和原norm2d作业保存的48个dyadic scales。全部来自同一 immutable proposal/原native manifest；不得使用新λ1作为未声明的新基点，也不得读取heldout来改方法。

按原顺序重建每列 B_j=P(h·g_j)/σ_j，再依次做F64乘法与加法形成D。原4保护块直接复制θ0原字节，包括−0；自由词按原λ·D、原加法、box4投影和F32 RNE。不执行VJP、norm kernel、Gram、Hildreth或新的LP。只做已有列的方向组合与必要finite/身份检查，实际编辑范数从最终F32词独立计算。

三个完整checkpoint固定为λ=1、1/2、1/4，在任何模型评价前一次全部冻结。名义L1证明与真实norm门分开；所有端点的总半径相对θ0，不能把每一步的1/8叠加成更大半径。

## 固定真实评价

用已审原source的实际生成器、codec和assessor，执行3×8 train树，完整保存所有媒体字节、head/flow/policy计数、概率/count实现、原32κ×3laws、三个原NDU profiles、domain、文本等号与公开分区。所有unavailable位置仍占原96行，不能删掉失败坐标。

完整验收不依赖LP两个proxy flags。计数cell退出、公开分区变化是算法范围报告；实际原门通过的点不因跨cell被伪称科学失败。相反，原门未过也不能靠LP residual通过抹掉。

## 原有限filter与既有对照

沿用旧signedκ的精确filter：设θ0的正缺口最大值、总和为H0,S0。每个真实端点的H,S满足

H≤H0 且 (H≤15H0/16 或 S≤S0−H0/16)

才是filter候选；再联合完整domain、all-actions、文本字节/质量等号、四块保护、实际F32半径门。顺序按(H,S,实际编辑范数平方,固定λ次序)确定。NDU不用于PhaseI点的排序，额外Q≥Q0仅报告诊断。

旧独立λ1的79/96结果保存为同θ0、同原κ的既有部分恢复对照，包含其checkpoint与独立质量/结构原件。新增三个端点必须明确报告相对旧点的H/S变化，不能把比旧点差的“本轮filter通过”称为当前最好。后续源码可同时报告本轮选择与历史保留点，二者身份分开；历史原选择不被覆盖。

仅当真实全部96κ及原实际可执行门均通过，才产生待ROOT接收的θF。没有θF，mean/NDU目标臂、heldout评价、冷加载和部署均不由此任务自动进入。即使有θF，原全局递归NDU训练门仍是不同问题，不能偷换成可行性本身。

## 预算与输入绑定

方向文件6,616,984字节和原checkpoint/媒体文件帽必须明确保留。该后续任务需要原Torch环境；小数据LP隔离环境不替代它。预算需在三端点完整菜单与原48文件读入规模下独立冻结，不能以本包12CPU20wall数据预算冒充真实生成预算。

可复用原helper的逐字身份及原实际24树菜单，只新增数据LP系数admission与compose seam。后续完整source delta、INPUT、PROCESS及独立receiver必须先由ROOT和peer静态审阅，再由ROOT唯一执行。当前没有新候选得分或成功θF可填入。

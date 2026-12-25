# 标签驱动解析逆目标编辑：独立静态审阅

日期：2026-12-18（America/New_York）。审阅本目录的 population、data_factory、
geometry、editor、support、run 源码、协议草案及理论。没有导入这些科学模块、
构造随机数据、调用解析逆、做 SVD、训练或运行数值面板。AST、文件身份及
父 inverse 的冻结绑定见 `STATIC_REVIEW_SNAPSHOT.json`。

**固定十五 case 方案静态就绪，可进入源冻结和发布步骤。** 这不是执行许可、
数值通过或学习效果结论；正式运行仍要求冻结协议及 manifest 匹配。

## 数学与实现对应

四个三类 case 使用满行秩读出伪逆，raw 方向为 `B† E_y`；额外的三十二类
case 使用范数为 20 的不同读出行，方向为 `Bᵀ E_y / 400`。后者不要求
`rank(B)=32`。geometry 保存并核验实际行范数误差、全类别及已标注类别的
正 margin 因子；理想 logits 使用实际 `B @ raw_direction`。因此没有把
满行秩模式的“其他 logits 不变”错误地用于 overcomplete 模式。

population 的 reshape 将每群体四个物理坐标按样本列排列，与父逆的
`(call, C1_risk, mean_count, terminal_rate)` 一致；rate 没有乘 T。sigmoid
严格盒检查、`T/2<r<T`、父 inverse 的数值拒绝和 inverse-logistic 的符号
均正确。已有父 inverse 保持冻结身份；整个过程含 Brent 一维求根，不能
称为仅由有限次初等运算组成的闭式训练。

保护基检查、`P=I-QQᵀ`、`S=PX`、`S†S` 的样本行空间投影及
`ΔA=ΔZ S†` 方向正确。兼容性和 latent 残差以非零目标增量范数缩放；
raw、logit 和保护残差各有明确分母。代码没有以固定绝对小残差把极小的
不可行目标冒充精确实现，也没有目标裁剪、正则化补救或失败后放宽阈值。

理论的开像小步、保护最小范数解及 CE 误差界已独立推导，见
`INDEPENDENT_TARGET_GEOMETRY_ZH.md`。固定有限盒与固定读出给出 CE 正下界；
有限步严格下降不能推出 CE 趋零或解决任意规模任务。

## 标签、数据及 heldout

教师仅在数据构造器内用于生成标签，没有被传给 fit。固定随机流分别生成
输入、初始 encoder、读出、保护基和教师；四个三类 case 复用共同初态，
overcomplete case 单独使用三十二类教师和读出。重复冲突与保护碰撞是在
协议规定位置构造的负面对照，不是在观测结果后修改标签。

fit 参数只包含训练输入、标签、初态、固定读出及保护基。heldout 位于
runner 的持久化闭包内，只用于保存原始数据；编辑结束后才分别评价初始和
最终 encoder。闭包在源码中没有向编辑器返回 heldout 信息。没有依据
heldout 选步长、选模型或改变阈值。

## 数值门与失败语义

每一步按 `2**(-k), k=0..30` 的固定顺序取首个通过全部门的候选。父逆或
盒检查的正常拒绝返回已完成的参数前缀、mask 和拒绝原因。兼容性、权重
更新、验收 forward 的原始数组及指标依阶段保存；所有候选失败则记录 stall，
不重复执行未改变状态的剩余步。

浮点接受门要求的是 **实际平均训练 CE** 超过舍入保护量的下降。逐样本
实际 CE 变化只作保留诊断，并非该门的一部分。理想精确目标的逐样本严格
下降定理不能直接改写成已验证的浮点逐样本门。

正例必须完成八次更新、实际改变 encoder 并满足总保护残差；负例必须零
更新、零 encoder 改变、stall 且至少有一次行空间拒绝。读出及 bias 的
逐字相等现在也纳入 scientific gate。未完成或异常 case 保留为失败，不因
CLI 正常结束或其他 case 成功而消失。

JSON 和 NPZ 各自采用临时文件替换；两文件之间不构成跨文件事务。中途
中断仍须检查 summary 记录的 NPZ 哈希，不能把不配对的部分文件当作完整
case。异常前已保存的候选不会因后续 case 失败而删除。

## 身份与完整费用

read_frozen 已补上实参协议绑定：实际传入的 resolved protocol 路径必须在
manifest 恰好出现一次，字节数和 SHA 必须对应实参。该检查防止同目录另一个
标记 frozen 的协议在不改变原 manifest 的情况下替换阈值或样本面板。
所有清单文件及父 inverse 还分别校验，运行后再核对来源。

入口时钟在 NumPy/SciPy 和本模块科学依赖导入前开始。公共数据/教师/QR、
B 与 S 的 SVD、投影、当前与验收 forward、全部逆尝试、拒绝候选、更新、
heldout 评价及科学文件保存均进入实际成本。每 case 结束的 closed ledger
和最终 root receipt 是完整费用依据；中途 snapshot 尚不包含正在执行的
保存阶段全部费用。最终费用 receipt 自身的序列化和解释器启动明确排除。

`inverse_completed` 统计物理逆已成功，`inverse_rejected` 还包括随后严格盒
失败；这两个计数不互斥。不能用二者相加等于 attempts 的错误规则审计它。
未观测 Brent 内部调用次数，协议也没有声称统计它。没有 BP 速度比较。

## 剩余资格步骤和结论范围

正式 frozen protocol 与清单需要再确认源身份，随后按预定方案运行一次并
独立复核全部保存结果。这里没有提前宣称十五 case 将通过。固定有限样本
的秩条件、保护容量、固定读出、原始两事件可逆域仍是本构造边界。该模型
不等于含 LayerNorm 的 HAR encoder，也不是动态因果密度网络或大模型训练
的替代资格。

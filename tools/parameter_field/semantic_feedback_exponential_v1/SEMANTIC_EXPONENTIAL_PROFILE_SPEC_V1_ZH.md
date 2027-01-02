# 指数语义反馈有限区间 profile v1：源码与首跑规格

## 1. 冻结范围

本包提供四项纯计算接口、独立 bytes writer/reader 和7组预设功能检查。
它对应 semantic-feedback-exponential-interval-v1，推理语义为
\(q_j(t,x)=\beta_j-(HB_j)^\top x/\lambda-\sigma^2t\|HB_j\|^2/(2\lambda^2)\)，
\(\lambda=\sigma^2/\nu,\ R=\sum_jp_jB_j,\ p=\operatorname{softmax}q\)。
forward 为 \(-\nu HR\)，BSDE driver 为0。
不调用 Gaussian density 的 field/fit 接口；不得混同 Gaussian 补偿 driver 族。

β 保存的是独立有理初始 logit 参数。
真实 \(\log a_j=\beta_j-\sigma^2T\|HB_j\|^2/(2\lambda^2)\)。
该 log a 一般不是另存的 dyadic 值，更不能把 β 当作未经重参数化的 log a。

本次只进行文本创作、源字节读回、哈希和 AST parse。
本包的模型 API、bytes API、fixtures、tests 均尚未由作者调用。
原指数依赖此前的测试不等于本包已通过功能验证。

## 2. 唯一数学依赖

冻结依赖路径：frozen_dependencies/gaussian_dyadic_reference.py。
SHA256：
8d5ea677bb5702757ca280c67c0668d3a067557803f972ab89ff263f57c1433c。

只使用它的公共 exp_negative_bounds、Budget 和 ReferenceRefusal。
代码动态引用该模块的公共函数，便于首跑观察器记录嵌套指数调用。
未修改依赖，不调用其 Gaussian gate、counts 或私有辅助函数。
指数实参是明确 Fraction，区间 [0,65536]，原192bit grid和原预算保持不变。
超范围、无法维持正归一分母或工作预算不足必须拒绝，不能降级成 libm 点值。

## 3. Field 与外部输入域

- K、V、d 均为1至8，训练 N 为1至16。
- H 是 d×V 的 tuple；B 是 K×V tuple；beta 是 K 项 tuple。
- H、beta、B、T、sigma、nu、delta、time、x、weights、box、c及阈值均要求显式 Fraction。
- 每个外部 Fraction 的 numerator 绝对值与 denominator 最多128bit。
- labels 和 p 要求精确 int，bool 不接受；其余数值也不接受 bool、int 或 float 自动转换。
- T、sigma、nu 为正；0<delta<1/V；1≤p≤53。
- B 每行精确和为1，逐项至少delta，分母整除 \(2^p\)。
- beta 不受 p-grid 约束；包括1/3这样的分数。
- time 位于[0,T]，box 是非负有理半径向量。
- weights 非负；即使为0，该行的 x/label/weight 仍需通过输入验证。
- 核心工作分数最多8192bit；临时交叉乘积最多16386bit。
- 不确定区间逐次向外舍入到192bit dyadic；精确点区间保持原分数。

父场与更新场必须共享 H、T、sigma、nu、delta、p及组件数。
这只绑定已给定 Field；本包不认证 encoder、样本来源、label真实性或任务身份。

## 4. 核心 public API

field_row(field,time,x,label=None,budget=None)：
返回 logits、p/R/Z/forward drift 的区间、可选同父 posterior 和已消耗预算。
无标签推理不需要 label；Z 使用成对 covariance，含符号与全部跨组件项。

parent_statistics(field,xs,labels,raw_weights,budget=None)：
从当前父场重算 raw counts、mean 梯度两块、L_star 和同一输入对象绑定。
W=0 的 status=zero_weight，mean 梯度与 L_star 为 null。
没有接收生产者自报的 counts、gradient 或“误差界”替代原行重算。

retention_bound(parent,candidate,box,c,budget=None)：
核验 cB 保留，计算实际参数变化的全时域盒域 logit oscillation Omega。
给出 \(c e^{-\Omega}\) 向外区间；可用1−Omega的有理下界加强。
只证明声明盒域上的点值保留，不能推出随机路径始终留在盒内。

verify_candidate(parent,candidate,xs,labels,raw_weights,box,c,minimum_retention,minimum_gain,budget=None)：
重算同父 mean gradient，计入梯度区间误差和 L_star 二次费用。
严格正下降下界达到 minimum_gain，且保留下界达到 minimum_retention，才 accepted。
返回的是 selected Field；函数不写磁盘、不改父对象、不自动部署。

可返回状态：

- accepted：两个门同时通过，selected=candidate。
- gain_requirement_not_proven：下降门未通过，selected=parent。
- retention_not_proven：下降门通过但保留未证，selected=parent。
- zero_weight_noop：mean 无定义，selected=parent。
- refused：明确输入/固定量/保留契约不合格，selected=parent。
- inconclusive_numeric：指数域、精度或预算无法完成，selected=parent。

已知拒绝保存原类型、message、code/category与已消耗预算。
不认识的实现异常仍抛出；首跑外层必须如实记录。
原字段 stored_bytes_authenticated 始终 false，不因验收正值而改变。

## 5. 实际保存表示与严格 reader

semantic_exponential_storage.py 独立于核心数值实现。
它只导入公开 Field/PROFILE，不调用核心私有验证或任何模型求值。
write_field_bytes(field,budget=None) 返回规范 JSON ASCII bytes及预算。
read_field_bytes(raw,budget=None) 独立解析并构造新的 Field，不调用 writer。

固定 schema 包含 format、profile、dimensions、p、H、beta、B、T、sigma、nu、delta。
通用有理数用既约 n/d 十进制字符串对；不得使用 JSON 浮点数。
B 的每项还必须有规范 binary64 hex，reader核对它表示的精确分数等于 q。
beta=1/3 必须作为1/3原样读回；不假称 β 的浮点转换精确。
规范要求有序 key、无额外空白、无转义、无重复 key、无额外字段。

独立存储边界：

- bytes最多65536；解析前预检深度≤12、token≤4096、字符串≤80。
- n/d每个十进制字符串最多40字符，归约前整数≤128bit。
- binary64 hex最多32字符，必须有限、规范且与q完全相等。
- 所有数组均按声明维度核对，随后再次核验 Field 的真实形状。
- StorageBudget默认200000、可设1至500000；每次拒绝保留已用计数。
- reader不认证生产者身份、数据真伪或外部存储来源；disk_readback_performed=false。
- 两端共享 Field/Fraction及有限语义检查；不是完全独立软件实现。

输出 bytes 可由首跑外层持久化；外层随后读取原 bytes、调用严格 reader，
再把 reader 返回的新 Field 交给 verify_candidate。
本包内测试实际走 bytes→reader→新对象→验收；没有把内存对象直接冒充磁盘回读。

## 6. 预设7组功能检查

测试参数均在首跑前冻结，任何失败应保留，不根据结果改选参数。

1. 非平凡 H=(-1,1) 的精确 x=0 场、Z、posterior、raw counts、共享梯度和 L_star。
2. 不等 HB 范数产生的负时间项；x=1 单行检查 B 的门控梯度不能遗漏。
3. 真实候选 bytes roundtrip 后验收；预期 gain=19223/5242880、Omega=1/64、父对象不变。
4. 逆向 β 的负下降、过高保留阈值与 cB 丢失应分别拒绝并选回 parent。
5. W=0 的 mean null/no-op；零权重不豁免非法 label。
6. 形状、grid、类型、bit、固定H、指数超域和低预算的原始拒绝及已用计数。
7. β=1/3 的真实分数读回、B hex一致性、重复key、非规范bytes、byte/depth/工作预算拒绝。

第3组的候选是预先手写的具体非零更新。
本包没有实现通用候选优化器，没有自动量化任意提议，也没有实现多轮训练。
7组均是小型函数检查，不使用真实质量样本、测试标签或 encoder 训练。

## 7. 首次执行调用计划

根代理先独立检查 SOURCE_FREEZE.json 中全部字节 SHA，再设置专用模块搜索路径。
首次导入必须命中本包核心/存储/fixtures/tests及冻结的唯一指数依赖。
根代理负责外层新目录、原始字节持久化/读回、审计账本、wall/CPU/RSS及 IO 时间。

建议观测 public API：

- 核心四个 public 函数，包括 verify 内嵌的 parent_statistics。
- 存储 write_field_bytes 和 read_field_bytes。
- 公共依赖 exp_negative_bounds 的全部嵌套调用、Budget 使用与原始异常。
- unittest 各组及全部子断言的终态。

每次真实尝试、原函数返回/异常应先有独立内存计数，再编码证据；
证据失败不能让已发生的原返回/异常从计数消失。
正常终态可一次持久化完整有界账本，硬中断缺失后缀只能报告unknown。
拒绝路径的预算不虚记为零；不把七组“计划”当作七组“通过”。

仅在根代理完成冻结后，基础命令形状为：

    PYTHONPATH=PACKAGE_DIR:PACKAGE_DIR/frozen_dependencies python -m unittest -v test_semantic_exponential_profile

这里 PACKAGE_DIR 必须替换为实际已核验目录；本文没有执行该命令。
外层观察器可使用等价的 unittest 加载，但不得改输入/预算/算法迎合输出。

## 8. 结论边界

有效验收证明的是给定精确样本与权重下，理想指数族 mean conditional NLL 下降，
并在声明时间/空间域上保留旧输出下界。
它不是 native 运行结果、生产数据真实性、PoN经济 credit 或全参数LLM最优性证明。
固定192bit参考与有限预算允许inconclusive，不能保证任意小epsilon或任意候选通过。
新source尚未运行；最终运行结论必须引用首跑产生的实际回执。

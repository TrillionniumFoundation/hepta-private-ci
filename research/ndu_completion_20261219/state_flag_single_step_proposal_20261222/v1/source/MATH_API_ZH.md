# Scalar-c 数学核 A：SOURCE ONLY

本组由 `interval_math.py` 和 `proposal_math.py` 构成。它只定义计算，不导入模型、NumPy、Torch，不读数据、不取随机数。当前交付只做字节与 AST 核验，尚无数值资格或提案结果。原 DESIGN / PLAN_DRAFT 保留原字节；执行入口和小型边界资格另组交付。

## 固定数值语义

`Interval(lo,hi)` 表示 `[lo/2^160,hi/2^160]`。整数 floor/ceil 包围精确有理输入和四则运算；除法要求除数整个区间严格为正。`exp` 固定 48 次非恒定 Taylor 项、10 次平方；`log` 固定 128 项 atanh 展开，正端点先缩放到 `[1,2)`，负缩放指数交换区间方向。没有自适应精度和 host exp/log 边界。

exp 的余项是 `2/(32^49*49!)`；log 的尾界是 `9/(4*257*3^257)`。后者针对真实 z≤1/3，不要求 dyadic 上端也≤1/3；多项式的区间包含性与真实点的余项界分别使用。`log` 首次调用缓存一次 log2，缓存不包含模型或随机状态。

`COUNTS` 记录实际算法调用和展开项数，不是机器指令或整数 limb 工作量。独立计时另记；整数操作、hash、读取和输出不能被列为免费。

## 固定树与提案

`cached(physical,actors,reward)` 消费单个输入的三族 physical / actor 原 F64 概率，以及 320 个旧 F64 reward 字值。每核用 Fraction 独立归一化为 P*；叶次序固定 S10/T100/TI100/I10/IT100。TI 使用 j 的新 token，IT 使用 i 后的 image 和 pit[i,j]。未调用旧 q52。

post-T T 槽及 post-I I 槽必须为零。320 叶精确质量和为1；直接完整叶指数矩与独立折叠 T-prefix 指数矩区间须相交。指数按本输入精确 reward 字值复用，最多37键，不能据浮点近似合并两回报。

`propose` 固定消费512条 Cached。若梯度区间含0，唯一提案为0。否则以 reward 的精确次序判断 Δ 的真实符号，计算所声明一侧区间的曲率上界，并与1/5取较小合法界。已知正的曲率分母若区间不能给出正下端，记录 unresolved、返回0；其他结构或算术异常仍失败，不能改成“可接受”。

向0 binary64 舍入先正确舍入有理数，再仅在超过有理上界时取一次 `nextafter(...,0)`；返回的非负步长必须不大于有理上界。负方向最后施加符号。不能重新择 c、改变精度或加入容差。

`reference` 逐叶形成连续 P*-anchored odds-tilt 区间，仅改变 T/TI 叶分配；`exact_law_ce` 对外部独立构造的精确 law 评分。二者都消费同一320个 reward 指数区间。`reference_tv_upper` 使用逐叶区间给 TV 上界，不将任意 batch 的 F64 actor 声称为解析 tilt。

## 未在本组完成的门

实际 model 的 baseline 逐位重放、两元素连续编辑、另算 logits 的额外成本、q+ exact counts/支持、P*/q+ 独立接受门、来源/运行时/真实退出均由后续源实现。本组没有 forward、实际参数变更或接受结论。

小型固定边界资格将覆盖 ±32、log 缩放和负指数、0/1 odds、正除数拒绝、向0舍入，并用不同 Fraction 级数路径包围参照。有限差分不参与 epsilon，也不作为严格误差界。

# 原 E6 的 147 参数直接编辑合同：独立审查

日期：2026-12-25。本审查不修改 v1/v2，不拟合候选，不读取其测试记录，也不根据任何测试结果选择参数。审查对象为新的 `head147/checkpoint_edit.py`、`terminal_teacher.py` 与 `E6_PRESERVING_TARGET_DERIVATION.zh.md`；文件身份记录另附。

## 1. 这是与新增 159 残差不同的参数类

原 E6 的最终层为 `w2[4,48]`、`b2[4]`。前三行分别输出 WAIT、READ、REPAIR 分数，第四行输出原 sigmoid decoder 的 logit。拟议域仅修改前三行及前三个 bias，共 $3(48+1)=147$ 个**原有参数**。

`w1`、`b1`、第四输出行、状态特征、转移表、confusion、原 posterior decoder 与动作 mask 均不变。新参数应写回原 checkpoint，并用原 Actor 执行；它不是额外挂接 `old_score + residual`。原 v1/v2 的 zero159 改变解析终端分数，不能充当这个参数类的零编辑。

实际 E6 的 w2/b2 全部有限且没有零参数；这是读取已固定 checkpoint 后的结构检查，不是泛化结论。编辑器仍应具有一般 signed-zero 正确性，不能依赖这个偶然情况。

## 2. 零编辑和保护区的准确含义

存在两个不同的身份合同：

- **参数与执行身份：** 不变参数的 F64 字必须一致；零编辑的原 Actor 输出与动作也必须一致。
- **完整文件身份：** 如果要求零编辑保持整个压缩 checkpoint 的字节，必须直接返回原始 gzip bytes。重新排序 JSON 或重新压缩，即使权重数值相同，也不是相同文件。

当前 `apply` 对零请求坐标不做加法；实际改动范数为零时直接返回原 raw bytes。非零保存参数通过 `protected` 保持其余语义字段，通过 `protected_words` 保持 4,177 个非编辑网络参数字。这里 4,177 加 147 正好是网络的 4,324 个参数。

一个非零请求可能被 F64 舍入完全吸收；此时正确回执是 `rounded_no_parameter_change`，不能把它计为成功编辑。当前实现对此有独立 mode。

## 3. 实数排序映射：完整条件和证明

固定一个非终止状态，令合法动作集为 $M$，原 Actor 的机器分数为 $s_a$。从合法 terminal 动作中按最大分数、最低索引打破平局，选

$$t=\operatorname{firstargmax}_{a\in M\cap\{0,4,5\}}s_a,\qquad m=s_t.$$

必须至少有一个合法 terminal；所有需要比较的分数均有限。把 $m$ 的实际 F64 字提升为精确实数，而不是用另一套 posterior 或代数表达式替换它。

teacher 只允许 $t$ 与合法 continuation 动作。令 $U_t$ 为使用 learned-law posterior 和原风险合同计算的 terminal 效用，当前 inclusive 调用价为所有动作共用的 $c_\lambda=1/100+\lambda$。取同一状态内**所有 continuation 共用的、有限且严格为正**的尺度 $A$：

$$V_\lambda(s)=\max\{U_t-c_\lambda,\ E[V_\lambda(s')\mid a]-c_\lambda\},$$
$$y_a=m+\frac{E[V_\lambda(s')\mid a]-U_t}{A}.$$

于是 continuation 与 terminal 的分数差，正比于对应 Bellman 值差；任意两个 continuation 的分数差也有同样排序。其他合法 terminal 的原分数不超过 $m$；与 $m$ 同分的 terminal 索引不小于 $t$。若 teacher 和部署都按最低索引处理平局，整体 first-argmax 与受限 teacher 相同。

条件缺一不可：不同动作使用不同尺度可以倒置两个 continuation 的排序；非正尺度不能保持优势符号；不同合法 mask、不同平局规则、不同 terminal decoder 也会改变结论。当前调用价能够抵消，是因为所有动作的当前调用费相同；若以后使用动作依赖调用价，公式必须增加相应成本差项。

`terminal_teacher.py` 当前取原 F64 terminal anchor、共用 `risk.terms` 的正尺度，并对每个状态以精确有理数检查 masked first-argmax，因此该实数合同在代码中有直接验收。

## 4. F64 first-argmax 必须另验

上述实数映射不自动传递到浮点结果。设 terminal 索引为 5，分数 $m=1$，continuation 索引为 1，其理想分数为 $1-2^{-54}$。实数 teacher 选择 terminal，但这个 continuation 分数舍入到 F64 的 1 后形成平局，最低索引规则选择 continuation 1。

对期望动作 $a^*$，实际机器分数 $\hat s$ 实现同一 first-argmax 的充要条件是：对所有其他合法 $j$，

$$\hat s_{a^*}>\hat s_j\quad(j<a^*),\qquad
\hat s_{a^*}\ge\hat s_j\quad(j>a^*).$$

若只有误差界 $|\hat s_j-s_j^*|\le\epsilon_j$，则对应的充分条件是把理想分数差与 $\epsilon_{a^*}+\epsilon_j$ 比较，低索引对手要求严格大于，高索引对手可使用大于等于。存在精确平局时，通常不能用统一的“足够小误差”代替实际排序验收。

Actor 返回分数不意味着已处理 mask。最终选择必须排除非法动作，并拒绝全 false mask 的终止状态；对全负无穷数组调用普通 argmax 会错误返回索引 0。

## 5. 真实参数差值和信任球

若保存字为 $w'_i=\operatorname{fl}(w_i+\delta_i)$，实际参数改动应定义为

$$\Delta_i=F(w'_i)-F(w_i),\qquad\sum_i\Delta_i^2\le R^2,$$

其中 $F$ 是把每一个 F64 字准确提升为有理数。不能先计算浮点 `w_new-w_old` 再提升：相减也会舍入。

已执行的一个标量反例为 $w=-2^{-55}$、请求 $\delta=1/2$、保存字 $w'=1/2$。实际差值为 $1/2+2^{-55}$，超过半径 $1/2$；浮点减法却给出 $1/2$，会错误通过半径检查。当前 `checkpoint_edit.apply` 直接减两个 Fraction，正确拒绝这种情况。

另需注意：已有 159 求解器的 `rational_certificate` 会先将候选项转成 float。若今后认证的是上述 exact realized differences，不能未经改造直接复用这个入口，因为两个 F64 字的精确差值不一定还可由一个 F64 字表示。应允许 Fraction 输入，并对冻结 Gram/RHS 所定义的同一个目标给证书。

## 6. 两种舍入误差不能混合

固定同一个 F64 hidden，令 $\phi=[h,1]$。设原机器输出为 $q_0$，计划增量为 $\delta$，真实保存差值为 $\Delta$。把旧、新矩阵乘加相对其精确实数结果的误差记为 $\epsilon_0,\epsilon_1$，则逐动作有精确恒等式

$$q_{\mathrm{new,machine}}
=q_0+\delta^\top\phi
 +(\Delta-\delta)^\top\phi+\epsilon_1-\epsilon_0.$$

因此有两层独立差异：保存参数时的加法舍入，以及重跑矩阵乘加时的运算误差变化。即使 $\Delta=\delta$，旧输出加残差仍不保证逐位等于原 Actor 的新输出。

第二个已执行反例使用 $w=(1/2,2^{-55})$、$h=(1,1)$、$\delta=(-1/2,0)$。参数加法完全准确，但“旧输出加残差”为 0，保存参数重跑得到 $2^{-55}$。当原 terminal 分数为 0 时，前者选择 STOP，后者选择 WAIT。

当实际 tanh hidden 经资格检查满足 $|h_i|\le1$ 时，$\|\phi\|_2\le7$，所以保存舍入项有 $|(\Delta-\delta)^\top\phi|\le7\|\Delta-\delta\|_2$ 的简单界；这并未给出 NumPy/BLAS 矩阵乘加的通用舍入保证。有限资格样本上可以用精确点积测量上述两项，但完整动作质量仍须跑保存后的原 Actor。

## 7. 共享表示的可实现性边界

正尺度映射只证明：若读出实现这些理想分数，就得到 teacher。它不证明 147 个共享参数能够实现所有状态上的分数或动作。

若两个状态的 49 维输入字完全相同，合法 mask 相同，且原固定 decoder 相同，那么这个参数类对它们必定作出同一动作。若目标动作不同，这是该参数类内的真正不可实现性；若只是数值目标不同但最优动作相同，则平方拟合不可能精确并不等于策略一定有损失。

原 E6 的 w1 累计费用列为零提示了需要检查的表示边界，但不能仅凭零列就断言所有费用信息都不可恢复，因为其他公开特征可能间接携带相关信息。必须用实际状态/特征碰撞或新的独立实验给证据，不能凭权重列名声称已定位缺陷。

另一个边界不需要从数据猜测。当前合法 terminal 为 STOP、SUBMIT_0、SUBMIT_1，其原分数是 $0,1-2p,2p-1$。对实际有限 F64 posterior $p\in[0,1]$，只要 $p\ne1/2$，至少一个 SUBMIT 分数严格正。因此任意 147 参数编辑都不能让该状态的 STOP 成为 argmax；deadline 时 continuation 不合法，更会强制选择原 posterior 指定方向。只有 $p=1/2$ 且所有合法 continuation 分数不高于 0 时，STOP 才由最低索引规则胜出。受限 teacher 正确尊重这个架构事实，但不是允许完整风险控制的全动作上界；该限制不能靠同域求解更精确而消失。

## 8. 已执行资格与当前结论

独立 `functional_fixtures.py` 已执行七组小型数值资格，结果 `FUNCTIONAL_FIXTURES.json`：请求被加法吸收、相同 delta 的计算顺序动作翻转、错误相减放行球、signed-zero 零编辑、F64 平局改变理想排序、合法 mask/首平局、共同正尺度条件。全部是合成数组；checkpoint/world 读取、训练、参数写入和候选选择均为零。

随后 `editor_edge_qualification.py` 直接调用被审编辑器，验证四个内存内合成 checkpoint 边界：带负零的零编辑保持整个 gzip bytes；精确范数超半径反例被实际 `BudgetError` 拒绝；非零请求被存储舍入吸收时返回原 bytes 和正确 mode；两坐标可表示修改只改变对应参数，精确范数为 $5/64$，保护区语义与网络词都相同。结果在 `EDITOR_EDGE_QUALIFICATION.json`。这一步未读取真实 checkpoint 或 world，未生成真实模型候选，未写生产参数；它验证编辑 API 而不是模型质量。

当前编辑器和 compiler 未见阻断性的合同错误。无论功能资格结果如何，本审计都不构成 147 参数模型质量改进、生产部署或六模块缺陷已修复的证据。

## 9. 真实 E6 资格结果的最终源/结果复核

实现工作线已完成一次冻结资格，CPU 0.461988959 秒：固定修改三个坐标，请求与真实保存改动的平方范数均为 $21/2^{40}$，远小于声明半径。原 checkpoint、零编辑、舍入吸收负控和回滚后的完整 gzip 身份均一致；非零编辑有独立文件身份，保护区相同。

我随后只读检查了资格 protocol、三份源码、依赖源码、原输入 world、实际 before/candidate/rolled-back 文件及结果的摘要绑定，全部通过，记录为 `QUALIFICATION_REVIEW_RESULT.json`。没有重跑或重选候选。

资格中有 **3 个已有训练状态、9 次原 Actor 预测**，覆盖原模型、零编辑和非零保存模型；零编辑的 q、belief、mass、bank、logit 逐位一致，非零编辑保留 encoder 与 terminal 输出词，continuation 输出确有改变。缓存 world 的原分数和合法 mask 也与当前原 Actor/状态接口直接核对。另有 **780 个增广状态的精确 teacher 分数映射检查**以及两步 mask/tie/价格算例。这两类证据不可混写成“780 个状态都执行了编辑后的 Actor”。

三个真实资格状态的最终动作均仍是 SUBMIT_1，因此该资格证明写回、保持与回滚功能，不能当作动作质量提升。实现工作线对受控测试文件实际执行了写前 snapshot、双端身份校验的 restore、fsync 和原子替换；这是强制失败情形的回滚资格，不是生产模型已经部署或经历线上故障的声明。

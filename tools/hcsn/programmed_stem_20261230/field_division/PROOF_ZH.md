# 作为状态映射的分裂与职责编辑

## 1. 对原文的限定

- [PFT 完整状态](https://github.com/TrillionniumFoundation/hepta-papers/blob/11f80de5622fc1f3bd87ad91bf796034c1f0508f/papers/LLM_theory/source/sections/02_framework.tex) 把变化的参数、优化器记忆和抽样上下文共同放入前向过程。[有限动作和价值](https://github.com/TrillionniumFoundation/hepta-papers/blob/11f80de5622fc1f3bd87ad91bf796034c1f0508f/papers/LLM_theory/source/sections/03_analysis.tex) 的回报依赖当前完整状态、动作和资源收费。本实现把动作限制为分裂、写入指定列、原样继续或拒绝切换。没有梯度或优化器动量。状态包括事件缓存、参数版本、动态状态、前端版本、职责与待决输出。使用完整状态和有限成本比较，这里没有求解一般 FBSDE。
- [主干 R17](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d055b89b582a6d303f315ab3dfe557a8c530f313/tools/parameter_field/RESEARCH_PROGRESS_R17_ZH.md) 的可观察子空间与 [顺序保护编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d055b89b582a6d303f315ab3dfe557a8c530f313/tools/hcsn/sequential_preserved_edit_20261227/preserved.py) 提供固定特征可解性背景。[同宽保护约束](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d055b89b582a6d303f315ab3dfe557a8c530f313/research/wsp_continuation_20261226_e044/root_theory/BELIEF_PROTECTED_REPRESENTATION.zh.md) 提醒保护有限锚点与保护整域函数不同。本例显式扩充类型输入，从设备约定推导已知线性同构。没有从少量输出反推父权重。
- [theta 正谱](https://github.com/TrillionniumFoundation/theta-theory/blob/e09ade455d8589dbdeefff417f08a198d4d91c6c/program/clock-audit-20261228-1173/geometry/reciprocal-mode-count.zh.md) 和 [历史与最小实现](https://github.com/TrillionniumFoundation/theta-theory/blob/e09ade455d8589dbdeefff417f08a198d4d91c6c/program/clock-and-generator-20261219/reciprocal-history-range-and-minimal-realization.md) 区分整条边界历史、当前投影和内部状态。这里用本地 27 个正衰减模式的实际更新，既不把有限模式当作精确无限谱，也不将该原文的渐近下界移植至本网络。
- [此前回放](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2310b12b4b9b8dcd1ba32f689fb7f238d7fa0173/tools/hcsn/programmed_stem_20261230/rehearsal_path/README_ZH.md) 检查有限模板上的首选保持。[两列编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2310b12b4b9b8dcd1ba32f689fb7f238d7fa0173/tools/hcsn/programmed_stem_20261230/intent_field/README_ZH.md) 和 [反馈验收](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2310b12b4b9b8dcd1ba32f689fb7f238d7fa0173/tools/hcsn/programmed_stem_20261230/pair_edit/README_ZH.md) 已展示旧类受损或新误接。这里不改变分类头，以揭示确定性输入同构能保护的范围。[既有四键接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2310b12b4b9b8dcd1ba32f689fb7f238d7fa0173/tools/hcsn/programmed_stem_20261230/cue_organ/README_ZH.md) 提供读出背景，本实验只重放 Python/NumPy 权重，不声称 HIA 或 Java 执行。

所有原文的提交、blob、文件摘要及实际依赖见 SOURCES.json。

## 2. 分裂前后的精确关系

每个事件只有一个可见类型 $r\in\{0,1,2\}$。旧输入为类型 0，类型 1 代表笔迹交换坐标轴，类型 2 代表光学转置。以互斥直和 $e_r\otimes x$ 编码。合法类型是外部协议给定的事实，不使用类别真值。父层在三种类型上的初始有效映射均为 $I$。这改变了输入签名，但限制到原类型 0 时与原特征入口一致。

令整数尺度 $Q=2^{24}$，$A=\lfloor Q/3\rfloor I$。分裂时每个类型块都设为

$$
W_{1r}=A,\qquad W_{2r}=QI-A.
$$

两个子细胞都参与同一个前激活。分化只改两个互不相交的块

$$
\Delta W_{11}=Q(P-I),\qquad \Delta W_{22}=Q(H-I).
$$

$P$ 交换笔迹坐标、速度、单位切向的两轴，并将差对角线乘以 $-1$。$H$ 交换光学特征的行和列两个八维组。两者都是自逆的有符号置换。两个编辑可以任意次序做，重复调用按不可变版本赋值，不累加。有效驱动为

$$
u=.6\,\frac{W_{1r}+W_{2r}}{Q}x .
$$

因此未改变职责的输入总和不变。遇到已校正职责的观察 $x=Pz$ 或 $x=Hz$ 时，送入同一个 HCSN 的驱动直接等于 $.6z$。负极性用相反驱动。本构造在非线性之前完成。没有两个分类结果可供挑选，只有一个特征流和一个事先固定的任务读出。无编辑分裂或只写另一职责都不能修正当前输入。若只需部署已知的输入同构，单矩阵重排同样有效，分裂的价值在于独立的写入区域与可核验的状态重新分布。

一般化到父映射 $M$ 和新域观测矩阵 $G$ 时，需要 $L G=M$。无额外约束下，存在解的充要条件是 $\ker G\subseteq\ker M$。必要性由代入零向量像得到。充分性由先在 $\operatorname{im}G$ 定义 $L(Gx)=Mx$，再线性扩张得到。固定受保护子空间 $S$ 时还须 $L|_S=M|_S$。两定义在 $S\cap\operatorname{im}G$ 上一致才可拼接。本例以互斥类型使不同职责的输入子空间交集为零。若两个职责都只能看到同一个未标记输入且所需结果不同，确定性函数无法同时满足。位于旧域内、能保持全部旧驱动的分裂方向恰为旧域上总和为零的扰动。给定其他块冻结和完整新块的目标作用，指定写入块的矩阵差唯一。这个结论不等于整个网络权重可辨识。

## 3. 任意合法历史与事务

记 $F_t$ 为固定驱动和时长下的父转移，包含两种极性的边界、就绪和每个 theta 模式。分裂映射 $J$ 把偶数通道分到第一子细胞，奇数通道逆序分到第二子细胞，沿同一排列重排每份状态。共享上下文保留上一帧差分前的边界特征、既有帧、类型履历、输入规格、冻结头标识及待决状态。按通道逆排列后再做跨通道标准化与头部运算。

在相同有效驱动、相同时长、相同初态、相同系数且内部转移逐通道独立时，

$$
\widetilde F_t(Js,x)=J F_t(s,x),\quad
\widetilde H(Js)=H(s).
$$

逐坐标的更新公式只依赖本坐标的驱动和对应状态。重新排序与逐坐标更新可交换。theta 增益只由该步时长与固定速率确定，沿相同排列迁移即可。帧按原顺序装回，差分所需旧值未丢，故上式成立。对历史长度归纳可得任意有限合法历史的函数保持。若不同坐标存在稠密耦合，必须同步共轭变换全部跨坐标矩阵，不能直接套用证明。实际读出限定每段 8 个事件、非退化向量。任意长度命题是对状态核的数学性质。

分裂可发生在任一已完成事件的边界。若新版本在**已消费过的每种类型**上有效矩阵完全一致，则用新版本重播该前缀会到达同一个状态。若已消费过发生改变的类型，程序保守拒绝热切换。可继续旧版本完成这一事务，或从受信任原始输入按新版本重新回放尚未提交的事务。见 verify.py 中实际回放。已形成待决预测时拒绝切换。这个充分条件不利用偶然输入上的等价。运行中的事件不可拆成两种版本。实现用返回新值的进程内运算，依赖可信调用者保留旧值和选择一个后继，没有持久化日志、并发提交或跨进程回滚保证。

保护范围是任意纯旧历史，以及按已声明同构还原后的混合历史。若此前发生的不同职责真正改变了共享状态，就不能再要求忽略这段变化后每个旧输出仍等同于未改权模型对同一串未解码字节的结果。若需要那种隔离，必须保留另一条历史状态或证明差异在以后永远不可见。

## 4. 离散算术与记忆反例

Q24 输入规格使用 $|x_i|\le Q$ 的整数。每个权重绝对值不超过 $2Q$，16 维单支点积绝对部分和至多 $32Q^2$，合计至多 $64Q^2=2^{54}$，适合有符号 int64。先加两支完整乘积再除以 $Q$。此处有效矩阵是 $Q$ 乘有符号置换，故整除无误差。若选择各半权重，输入最小整数 1 时两支先按最近偶舍入分别为零，丢失信号。若先更新两个非线性状态再相加，即使减掉重复基线也不满足可加性，实测反例最大差 0.0328144。

原生双精度规格先在整数域合并权重，再用等价的有符号置换作用于原特征，保留输入精度。数学等价独立于浮点后端。实际位级结果仅针对当前环境的有限回放。未对其他 BLAS、不同归约次序、非正规数或更换时钟做通用机器证明。浮点状态核、F32 嵌入和 Q24 读出是不同精度阶段。

对固定时长取 $g_j=1-\exp(-\lambda_j t)$，$c_s=\sum_j w_jg_j(1-g_j)^s$。只要有两个不同的有效衰减率，严格柯西不等式给出 $c_0c_2>c_1^2$。两步输入差 $(\delta,-\delta c_1/c_0)$ 使当前标量读出差为零，随后给相同输入会出现差 $\delta(c_2-c_1^2/c_0)$。实测分别约 $5.55\times10^{-17}$ 与 0.007738。这是正谱模块层的反例。对完整 HCSN 另做手填原型消融，见 VERIFY.json。

## 5. 任务价值与保护不等价

在每个已见样本上造一份正常和一份已知互换的虚拟任务。未分化模型对两份分别输出原值和互换值，正确标记下的分化模型两次都输出原值。设互换失败但正常正确的样本数为 $G$，相反的为 $L$。正确标记下净收益为 $G-L$。错误标记最多 $k$ 个时，最坏净收益恰为

$$
G-L-\min(2G,k).
$$

因为每个 $G$ 样本有两个可以各损失一分的位置，其他标错不会进一步降低收益。取任意足量的这些位置即达到下界。若每个任务的额外计算、同步和核查折算为 $c$ 个命中单位，还需扣 $2Nc$。这只是有限动作价值的可审计例子。标记错误并非实际观测，两个副本不独立，没有计量真实资源单位或长期价值。即使净收益为正，只需一个错误标记就可能破坏旧任务的逐项保护。

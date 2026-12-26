# 固定 η 的完整 belief 价值头：有限编译资格

## 新自由度与数据边界

本阶段将每个可观察控制节点的价值编译为若干 33 维 α 向量的最大值；不再把 continuation 强制写成原 Φ53 的单个线性 residual。它是新增 max-affine 架构/控制合同，不是原 159 参数球内成功修复。没有新的训练梯度、候选调参或未曝光数据。只用原开发世界固定第一项 `development_000`、原 E6、joint_task 源及固定 η。

η、λ=5、c=1/100 继承 risk159。终止调用也扣 c；累计费用原 F64 edge-fee 字的精确有理和。每根允许至多两次 continuation，随后只允许 STOP/PUT/CALL；标签仍是 tick6 符号，不把标签改为两步末端。

按原状态顺序固定三个根：初始状态、首个 pending 非空且 tick≤4、首个 broken 且 tick≤4。根费用选原增强键中该物理状态的最小费用。该规则覆盖延迟观测、failure 与 REPAIR，不按收益选根。CTMC 的 First-Passage/Reset 已在原 33 状态表中；REPAIR 是传感器控制动作，二者不混淆。

## 精确参考模型

保存 F64 posterior 和逐状态归一化世界边，不自动构成对任意 belief 线性的统一核。这里另定义可复核参考：E6 原 transition/confusion 每个 F64 字视为有理数，再逐行精确归一化；reliability/failure_probability 取原字精确值。归一化差异单独记账，不声称旧 F64 teacher 逐字等价。

legal/due/successor 从已 pin 的 joint_task 原 AST 白名单加载。READ 观察完成边界的当前隐藏状态；failure 独立于隐藏状态并改变 broken；REPAIR 清 broken；隐藏过程沿 checkpoint 表持续运行。使用的 successor/mask/edge-fee 与原世界核对；不把 Oracle._state 的零 charges 当作累计费。

## 编译与独立复核

不根据 belief 选择或拟合 α。终止动作给单个线性收益向量；continuation 对各可观察分支的子向量取笛卡尔积并回推。仅删除完全相同且同根动作的向量，保留 first-occurrence；不作近似支配剪枝。各动作单独保留向量组，最终按最小动作索引 strict `>` 选择。

每根复核 35 个固定 belief：33 个单纯形顶点、均匀分布、原历史在精确核下的 Bayes belief。独立方法显式归一化 posterior，逐动作递归，不使用 α 选择。两者全部 legal action 精确值、根最优动作及 STOP 基准下 A/ρ 归一化必须相等。顶点/均匀分布是构造输入，不声称可达或质量样本。

这里的独立性指共享核和原branch映射下的第二种归一化计算算法，不声称重新独立构造了一份环境。另逐belief用显式forward传播到tick6，与backward终点向量比较，检查目标时间与矩阵方向。

## 限额与证据

每节点最多4096向量，每根合计16384向量、4096节点；保存/返回Fraction分子/分母≤65536bit。CPU240/260秒、wall300秒、AS2GiB；无依赖安装。v1在任何plan/科学执行前因预判十进制系数出口过大而封存；v2保持科学域和全部精确检验，只改参数出口。

每向量保存33对精确外向Q48端点，lower/upper交错signed i64LE，528B。每根固定3片，每片≤5900向量，另16B头，故≤3,115,216B；小根必须输出有效count0空片。所有节点/动作向量完整保留，不选子集。三个meta各≤3MiB，另SUMMARY/RESULT各≤4MiB。14个科学工件总上界43,778,192B，无压缩，存储前后上界相同。缺片、形状/顺序/hash不符或数值越界拒绝整个根。

精确α保留确定顺序的规范Fraction二进制流SHA、num/den长度统计，逐系数检查端点包围；hash不是包含证明。完整精确值可从冻结input/source重建。35个belief精确Bayes相等检验仍实际执行，其值改存规范hash、外向Q48端点和显示摘要。超限或身份/语义不一致即失败，保留完成根和当前intent，不换根、不扩大预算。

优先正式 HeptaRuntime Colab；明确不能提交时，按授权同源同输入本地单核 fallback 并记平台差异。计数区分核构建、α回推、笛卡尔和、Bayes递归、dot、原successor和参数字节。0模型反传不等于无计算成本。

本阶段是实际 checkpoint 上的有限编译正确性资格，不是全177最优、总体NDU增益、三预算通过、独立确认或生产采用。扩大时域、压缩/量化α、HIA接线和事务发布分别设资格门。

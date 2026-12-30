# R358 正常 Colab 实际：独立已保存数据复核

## 结论

在冻结的八个合法有理点、一个解析内部点和六个拒绝输入范围内，未发现实际输出与数学目标、冻结输入、原始运输或资源合同不一致。独立保存数据检查器首次执行退出 0，**1,255 项检查全部通过**；本地 elapsed 0.10649346999707632 秒仅属于保存数据审核。

完整实际输入为 blob 8721afc24a9593e887e7529f7ce0dfa954de4994，1,387,623 B / ca0bbbbe433732a5c3ff21cc115cd1612aeab506babd34fe96dcde6da4958020；原 SOURCE 为 11157ae10ca150db4a264d82742b0ac78d666a8f，221,602 B / 4920fd9f5be09a59621461f873ea1e08e0b9209edffd51b9c75479dccfc82c4b。

检查器在唯一入口前封为 e98623f76a7ebb984b9eaccb5962a6edb55f5e74，37,282 B / 8dba4c13e114c3cf419a87ce640d4e8eee37013535a6eabcc289e7bdde16f09f，并全文读回。独立 REPORT 为 136,121 B / cde35f653b4e0c8ef35f81977bfbb2554aab630f055834c7f835941cdcc54146。

本次只运行独立标准库整数/Fraction 等式、不等式核验：0 候选导入，0 原 run_menu/evaluate，0 新 sqrt/isqrt/隐式根，0 LP 优化器，0 模型或采样，0 H/provider，0 普通 Git ref。对候选正文只做文本和 AST 结构读取。

## 1. 原运输与无损身份

原任务 ndu-r358-robust-gap-colab-282018-v1，账号 sunfo，adapter job fe087951-1a56-4410-92c9-68450fc9ed8d。正常计划明确 cpu、timeout120、public-ml-600s-work1g-art32m-v1。

| 原阶段 | H job | 原 fingerprint 十进制 |
|---|---|---|
| stage | 1a2c5cc101f-49c7-1e816 | 11181466824724933233 |
| plan | 1a2c5cc7d98-49c7-1e831 | 1611081998969453321 |
| execute | 1a2c5ce35c6-49c7-1e874 | 4210928562099259442 |
| collect | 1a2c5d63724-49c7-1ea21 | 15780585301060308852 |

整数直接解析原 MCP text 并保任意精度；不以 JavaScript Number 预览为身份。请求 executable/args/cwd/key/host 接回原 START。所有阶段 terminal 0、无 timeout/cancel/retry，完整 durable 双流；offset/hex/text/总长/EOF 和 status 全对齐。四原 stdout 分别 536、4,424、15,357、29,233 B，stderr 全空。

collect 原状态 COLLECTED，compute_succeeded=true；observation 同 adapter、stopped=true、submit_attempts=1；release effect confirmed 且 receipt phase=released。不是仅据 H 退出 0 推科学成功。

全部 **32 产物＋双流共 34 成员**一件不漏。三组物理文件读取逐件核正文、版本、size/hash；RESULT 三页固定 path/version/size，连续 0→65,536→131,072→139,037，chunk SHA/base64/EOF 全接合。原 atomic_snapshot=false 保留：是各文件独立固定身份，不是原子多文件快照。

原 RESULT 139,037 B / 29e688a90b44a49b3b11c03781a1b285838040dc88d9036c85e937ca5d33cb19；OWNER 24,231 B / 85408a8fe1375e3f94660b17509a8ed53adf736fff462158c3619d0de7380ab9；实际 stdout 3,175 B / 90b8d80ad4b12434912feeaeb1861128ad19f3ed542eea1a7ca616dcefc36972，stderr 为完整空流。

## 2. 部署、运行时、收口

ENTRY 90,659 B / c70658fe3646c6a84869f306d6fb9541623aca1eafc3946b6defefb778946281 的八个 literal 部署成员，逐字相同于冻结六 Python 文件、FIXTURES、FROZEN。只从 AST 提取 literal JSON，未执行 ENTRY。

七个冻结输入、FROZEN 自身的首末九字段 metadata/hash/路径全同；实际解释器亦全同：
/usr/bin/python3.13，6,536,120 B，
dc9c6efba6e3583b8a2570140928b5278d8d39858dfcfe3792ca39daba7e045f，
Python 3.13.18。正常 wrapper 实际为同解释器 -I -S -B 单 child，attempt=1；stdout 的 start、子 summary、exit 三行及其中子 stdout 2,234 B pin 完整接合。

complete_dynamic_runtime_closure=false 原样保留。源码/解释器首末身份不等于全部动态模块闭包。

30 个 intent/returned、RESULT、OWNER 的前缀和原 fsync/close/readback 记录一致。OWNER 自身 snapshot 排除自身写入及以后错误，最终身份由 stdout 补足，不要求递归 self-hash。原 shared IO/resource 帽满足。原 science Work=28,068，max_integer_bits=328，by_kind 总和相等；8/8 合法入口、6 拒绝、9 sqrt、8 概率线性 oracle、8 full-simplex oracle、27 claims 完整。

## 3. 实质数学复核

### 3.1 精确输入、完整协方差与费用

原 canonical 整数分数直接解析。p、w 的完整 simplex 质量、非负性和 P 可行性精确成立；没有浮点重归一化或重新拟合。

从保存的 Q、p、w 有理加乘核：
y_i=Q_i w，mu=Σp_i y_i，second=Σp_i y_i²，variance=second−mu²；
m_j=Σp_iQ_ij；
Σ_jk=Σp_i(Q_ij−m_j)(Q_ik−m_k)。

每个交叉项都与 Σp_iQ_ijQ_ik−m_jm_k 完全相同，wᵀΣw=variance；保存 exact_moments 与各 P160 区间包含这些精确量。BOX_13X4 的交叉项确有非零值，未替成 diagonal covariance。费用 c0+l·w+κ||w||²/2 逐项核同。

variance 非负交集恰是原下界与 0 的 max、原上界不变；依据是已核 p 可行性和方差恒等式，不是观察负数后任意钳值。

### 3.2 不重开方的平方见证

对每个保存 radicand 整数端点 a,b、sqrt 整数端点 l,u，核：
l²≤a·2^160<(l+1)²，
(u−1)²<b·2^160≤u²。
又核 radicand 包住精确 1+variance/delta。因此原 sqrt 区间确是外界；八个 variance sqrt 加一个 sqrt13 全部通过，审核从未调用 sqrt/isqrt。

用保存的正 r 区间和精确矩，独立验证：
F=mu−delta beta(r−1)−c，
∇wF=m−beta Σw/r−∇c，
∂p_iF=y_i−beta(y_i²−2mu y_i)/(2r)。
只检查这些式子在已保存 r 两端的有理界，不执行原 Interval 运算或产生新根。

### 3.3 原 LP 可行点与完整对偶

box-simplex 保存 LP 点先核概率 simplex 和所有上下界。对保存阈值 τ，独立计算显式对偶：
τ+Σ_i min((d_i−τ)lower_i,(d_i−τ)upper_i)，
核等于保存可行点的 d·p。这个原始—对偶等式证明本次线性最小值，未把一个 primal 可行值误当全局下界。segment 则核两个冻结端点线性值与 chosen 点；没有求新 LP。

weight 支撑核全部 d≤4 simplex 顶点。保存 GW=max(upper_a)−lower_a·w，GP=upper_d·p−min_P lower_d·q 的单侧方向、非负性及有理值均同。概率/权重非负性是这些替换的必要条件，已独立验证。

value 外界 [Flo−GP,Fhi+GW] 与同一真实对象的 regret≤GW+GP 全接合；原较宽的 Fhi−Flo+GW+GP 同时保留并核新界不宽。不能把此消去推广到两个不同 surrogate。

STOP 只取本固定菜单 rho=1、lambda=0、g=−1，明式为 −1+max(0,(F+1)/(1+delta))；逐件核 value/regret 和 slope 分母，不声称通用 inverse-H 已执行。

## 4. 八点与拒绝结果

| 保存实例 | 独立复核的实质结果 |
|---|---|
| SINGULAR_ZERO_GAP | covariance=[[1/4,−1/4], [−1/4,1/4]] 确属奇异；score=−1/2，GW=GP=0。没有 SPD 逆/正则化假设。 |
| SINGULAR_OFFCENTER | GW、GP 都严格正，score<−1/2；robust 外界仍包含已知鞍点值 −1/2。 |
| BETA_ZERO | score=−1/2，GW=0，GP=1/4，精确线性退化。 |
| CONSTANT_13X4 | 方差=0、真实值−3/4；保留有限 P160 外向宽度：GW=81/2^159、GP=69/2^160，未强行声明机器 gap 必须零。 |
| BOX_13X4 | 完整13×4、非零 cross covariance、费用/曲率和 box primal/dual 全接合；不宣称候选已是全局最优。 |
| INTERIOR_T0/T_HALF/T1 | mu=(−10+2t)/17，variance=(76t−4t²)/289；两端值−10/17，中点严格更低。解析最低值被三个 gap 外界包含。 |

解析内部点保存 sqrt13 支持 t*=(19−5sqrt13)/2、risk*=(26−10sqrt13)/17。独立以 Q(sqrt13) 两个有理系数核 t*²−19t*+9=0，并核未平方分支为正，0<t*<1，risk* 严格低于两端。不是仅比哈希或用“已passed”作结论。

六拒绝前件为错误 p 质量、负概率、空 box、错误 w 质量、负 beta、不支持 coupled P。固定输入本身逐项满足这些拒绝前件；原错误类型/消息和 interval_entry_count_unchanged 均核同。未删用例或改域。

## 5. 范围和保留

这只接受固定作者示例的实际记录，不扩称训练收益、真实多模态预测校准、任意 coupled P 的求解或全模型最优。没有新增故障注入；一次成功不能证明 OS/FS 失败仍一定能保存。原 Root21 joins 保留，本次检查不依赖其 passed 布尔。

独立审核文件：checker/arithmetic_check.py、transport_check.py、check.py 及 CHECKER_FREEZE。原输入首末 SHA 完全相同。检查器使用实际本地 Python 3.12.16，与云 Python3.13.18 不同；它只复核整数/Fraction 数据，不冒称同一执行镜像或重跑原科学代码。

本地 apply_patch 曾给两 scratch 输入额外追加一个 LF；在审核入口前先核去掉且仅去掉该 LF 后的长度/SHA 与 immutable 原件相等，再更正 scratch。Git/V8 原文未变。此事实不归于原候选错误。

随后工具运行时缓存重置，原输入、源码和 REPORT 均在本地持久文件保全；未重启审核。恢复 Git 检查器时首个只读 GET 返回 UNKNOWN，保留该响应，第二次同 blob GET 成功并与早先 pin 相同。打包调用被 runtime closed 中断而未得到 blob 定位，因此本交付重新封装已完成材料；不伪称那次收口已成功。首次审核工具 stdout/AST 摘要由可见工具 transcript 标记转录，完整报告本身是原始落盘文件。

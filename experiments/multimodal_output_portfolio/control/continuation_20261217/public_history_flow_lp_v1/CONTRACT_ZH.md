# 有界公开历史 flow LP：源码合同与独立验收设计
## 1. 固定范围
本候选落实 4ef0d8b8fd43e93c0803b8e4fe1d1bb6729f2717 的命题1–4，保持 eta=1、horizon<=2、同一固定生成器、原 terminal net R∈[-1,1] 与四个质量∈[0,1]。
新增 bounded_rational_lp.py、public_history_flow.py、public_floor_lp.py；只创建 Git blob、文本审阅，没有 AST、import、求解器、模型、H 或 ref 操作。
原 public_history_floor.py=35475f747f53b325c85425244e430ba74952095a、interval=e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40 原字不改。
原九例7f1a6cbba6fbff7af42633de11736c3156da924e、期望cbf2fc69dec02e4e041419304c9225a3e5072931不改；51/100是独立第十例。
不改变旧四臂、真实CE∧B、权重、κ、生产调用或提交权限。当前没有新数值结果或运行保证。
## 2. 输入、信息和 law
入口使用原 compile_input(raw, shared_budget) 完整返回；不复制或放宽 exact-key、root/chance正概率、完整无环forest、合法菜单、STOP完成、失败净值−1及byte history门。
内部公开键是完整(initial_bytes,(action,observation_bytes),...)元组；不以SHA相等代替原字相等，不把隐藏node ID/innovation添入actor信息。
行为随机源给定history须独立于latent及未来chance；这是输入契约，JSON/SHA格式不能证明。报告input_provenance_verified=false。
reference mass=root prior×沿途chance，省略动作概率；仅保留完整过去公开动作时，公共action因子才可约去。
公共桶d_h为reference mass之和，K=d_child/d_parent；每合法action所有公开child的K精确求和1。
终态逐latent先求exp(-(1+R))有向区间，再posterior加权；禁止先均值R后exp。FAIL概率、费用和质量全部保留。
fixed_initial只允许一个公开初态并归一其latent law；population用原root混合的总体四floor。分别初态下限须分别调用或另审扩展，不能用总体四行替代。
## 3. 矩阵和独立检查
每公共h有x_h，每合法(h,a)有u_ha；根x=d，子x=Ku，sum_a u=x；16u−x>=0，终态四质量sum q_hm x_h>=κ_m。
保留完整合法菜单、全部公共终态与四行；不近似pruning、不删FAIL、不对成功叶归一。
Matrix冻结；行是有序唯一非零(column,Fraction)元组；lower/upper来自原192bit exp包络。
verify_primal从原稀疏A/B重算所有等式、不等式和非负域，不用tableau residual。
verify_dual重算Aᵀv+Bᵀλ<=c^-、λ>=0和L=bᵀv+dᵀλ。
Farkas另要求Aᵀv+Bᵀλ<=0、λ>=0、bᵀv+dᵀλ>0；逐项验证后才可称连续不可行并推出整数子集不可行。
verify_flow还把primal转成原public group行为概率，在原latent forest递归四质量/partition两端/failure，必须与公共终态flow精确相等且终态总质量1。
matrix digest只绑定本次输入/矩阵，不赋予provenance或权限。
## 4. 两阶段有理 simplex 候选
标准化Bx>=d为Bx−s=d、s>=0；每行按RHS符号归一，再加artificial basic。Phase I精确最小化artificial总和。
入基选最小负reduced-cost列号；出基按精确最小ratio再basic列号，采用Bland退化规则。没有浮点optimizer。
Phase I正值须独立Farkas验证才算不可行；零值先核原primal，再把零artificial pivot出或删除非人工系数全零的冗余行。
Phase II最小化c^-。由行变换和原RHS sign提出v/λ，再独立核稀疏dual；primal.lower=dual.value=tableau.value全等才标optimal_lower_problem。
删冗余行保留完整原行变换列；surplus列仍参加Phase II，λ>=0真实受验。
每pivot完整生成新row/transform/RHS并过共享截止后才换state；中途资源异常不出版半个候选。
不支持的unbounded候选不能改称infeasible；内部不一致保持unknown_checked_state或外层失败。
## 5. 正计数、上界和 unknown
Hamilton只处理同历史已验证p。合法p>=1/16；16p下取整后余数给最大fractional parts，平手最小action ID。非法count0，合法count>=1，总和16逐项核。
实际TV=(r−sum_selected f)/16，核<=floor(K²/4)/(16K)；H步trajectory TV用1−(1−max_h TV_h)^H。
舍入后原evaluate完整latent/STOP/FAIL law重算四floor。没有floor让步或把κ截到1。
连续可行或Hamilton存在不表示整数floor可行；违规舍入仅诊断，不能成为U。
最多4个事前声明整数seed也须逐count/原law核floor；只是同域incumbent，不从eval/隐藏标签选参数。
整数incumbent的partition上端为U；已验证dual L与1/16较大值为离散下界，核0<Luse<=U<=1后才出版[Luse,U]。
原有向log给CE区间及log(U/Luse)界；变换耗尽保rational L/U、CE=null。没有incumbent时U=null。
## 6. 资源和失败
原parser输入4MiB/1024 latent nodes/128 groups、原位长4096、共享45秒/2,000,000计费work保持。
新小LP明确variables<=96、rows<=160、nonzero<=2048；tableau cells=m*(n+ge+2m+1)<=32768（含artificial和行变换）；LP分子/分母各<=2048bit。
两phase及cleanup合计最多256 pivots；所有算术/循环检查用同一原Budget。row/column/bit/work/time/cell/pivot超界是unknown_resource。
不承诺处理理论1664变量、实际8×73树；不拆解/删约束来过容量。
已独立核的Phase-I primal、dual、seed在后续耗尽可保留；没有完整Farkas不得称不可行，未完成LP不称最优。
模块无网络/子进程/文件写；后续wrapper由ROOT正常60秒/256MiB CPU入口运行，独立产物与总输出另封；本阶段没有可派发PROCESS。
每份结果保原1MiB上限。源级数学与实际运行/内存/耗时分账；当前没有CPU/RSS实测。
## 7. 冻结验收设计
九个原law/期望全字保持：检查连续结论、整数witness及独立解析partition，可对原2101个count表同law交叉核，标明是LP验证而非新增科学收益。
原3个不可行例须精确Farkas；6个可行例须独立primal/dual、原latent重算、正count与floor全部完成。解析exp用独立有理Taylor上下界，不用simplex自身目标作oracle。
第十例同旧interior_floor的generator而κ0=51/100：连续最优p_text49/100；Hamilton给8/16违规；预声明合法witness7/16、STOP9/16。
连续/离散partition差为(21/400)*(exp(-1)−exp(-2))>0；不要求整数gap等于连续gap或抹去舍入违规。
generic小LP覆盖min x,x>=2；负RHS等式−x=−1；零RHS/冗余行；x=0且x>=1的精确Farkas。
反例覆盖错primal、负λ、漏列/超列dual、同query改floor、bool/float、位长/行列/cell/pivot超界；有限停止只能unknown。
还须核hidden alias共享策略、observed separation、population/fixed_initial、FAIL不归一、K=1/2/5正count Hamilton。
以上为固定待编写/待运行验收条件，没有预填pass/求解值/计时/物理资源结果。

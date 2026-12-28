# 有界 ratio 策略 LP：独立数学、源码与封存同行审阅

## 结论与固定身份

**ADMIT_SOURCE_ONLY_FOR_FIXED_EXACT_RATIO_QUALIFICATION_WITH_C01**。冻结包与独立 RATIO-C01 更正一并使用时，所审范围内未发现阻止 B01–B09 固定纯代数资格执行的确定数学或源码缺陷。这不是实际资格成功、模型收益、共享 critic 实现性或部署批准。

| 原件 | 字节 | SHA256 |
|---|---:|---|
| 原 SOURCE_MANIFEST | 3710 | 4d8e6c125e72bcb54eb4294844e739684d8440df6c4a99362c3170e853fa7ce6 |
| 原 HANDOFF | 4114 | 6f837adf48176006bc7971c3e36416cff50aa4ff566f4352b99a01bcf1fe1e75 |
| 原 SOURCE_ORIGINALS.zip | 65927 | f07923dcb59169a234389ebfc54d559602504ed200651454b8a35a6bae066c47 |
| C01 正文 | 2327 | 6c6808b89b413a233191180862d3cea6ae110df3373f3c6ba8f9da8c9ef7258e |
| C01 HANDOFF | 579 | 81b8f5ea1c36b715e0de1e31f3b71793c229dc1a335665fda4551b9286143bc7 |
| C01 独立 manifest | 349 | c811dfe8e43a161bd4bb0971f3eb370707d173a0ac5d79866036232c804e226c |

原源码、证明、输入及资格矩阵均未改。执行时仍须使用原4d8e6c12源MF，不得将C01或本peer的MF当候选源MF。

本同行没有导入候选、调用 LP/资格/Fraction求解/整数幂/exp/log/模型/native/目标/H。仅运行本目录的标准库源码身份、AST和归档检查。以下组合数和分数结论是源码与手推，不是新实际实验。

## 实际读取范围

全文语义审阅五个新模块 ratio_faces、ratio_lp、realization、qualification、run_qualification，运行依赖 exact_policy_lp，以及 THEORY、INTERFACE、PROTOCOL、README、执行模板与完整 RUNNER_SOURCE_DIFF。原 critic、modal_finite_objective、gc_cells/gc_objective、旧 LP 证明/资格源码和 LR runner 的调用/保全关系亦已读取；旧资格结果仅作原件来源，不追认为本次执行。

24 payload加MF共25文件全部完整读字/核SHA；25 ZIP成员独立核 namespace、唯一性、长度、CRC、SHA和EOF。SOURCE_PACKET全部25份base64解码与磁盘/ZIP同字。12 Python仅AST，5新增模块638行。11份来源路径当前全部可读，逐字相等。原runner差分由实际旧/新全文重建后相等。C01的2成员ZIP及正文/MF/HANDOFF也完整核同；最后再读原源，前后未变。

独立元数据最终203项通过、exit0、约0.200秒。第一次本报告读取器错误要求ZIP必须带Unix regular类型位，遇C01标准成员0o600、未声明类型位而exit1；原工具返回/源码保留。修订读取器允许未声明类型位的普通成员，仍拒绝目录/符号链接/加密/非法路径，并完整验字节、CRC、EOF。此为metadata读取器修正，没有改作者门或重跑候选。

额外只读核GC routing调用：既有 gc_forward.py第142–143行明确 inverse_temperature=4.0；文件16439 B / 6d0f6b240a9d422ce5d228f3a091f36f8f72d11403b9a37b5b8ede4b1c086493，与其原manifest描述相等。此窄读不代表两个真实row具有相同features，也不扩成GC重审。

## 1. Ratio多面体、全部面和退化

有限R≥1、非负行和1及所有p_a≤Rp_b强制p_a>0；某坐标0会迫使全行0。因此R>1的活动对偶不漏非负面。R=1或k=1唯一uniform，源码先消去，不把退化ratio边当独立面。

R>1时，活动p_a=Rp_b迫使a全行最大、b全行最小：对任意j，p_j≤Rp_b=p_a，且p_a≤Rp_j给p_j≥p_b。多个活动边共享同一高/低值，不能产生额外中间ratio链。每个proper face由非空不交U/L及剩余M唯一表示：
p_U=Rt，p_L=t，t=(1−Σ_M p_j)/(R|U|+|L|)。
令middle=(R+1)t/2后归一可证明relative interior非空，维数为|M|；full face另列，维数k−1。

ratio_faces.py第27–51行与此对应。Affine base的middle暂为0可以不在面内；它只作仿射参数化。ratio_lp第35–41、122–124行仍对交点检查原行和、非负、全部ratio与质量，故middle的[t,Rt]门未丢。

proper d面数为C(k,d)(2^(k−d)−2)。k5的0/1/2/3/4维面数30/70/60/20/1；全为手推组合式，未执行枚举。

## 2. 完整切面枚举与113560上界

设v为cut polytope顶点、F为原积多面体包含v的最小面。v在F的relative interior；若活动质量法向在F上的秩小于D=dimF，就存在非零面内方向，使所有活动质量不变。足够小的正反扰动仍可行，违背顶点性。因此D≤g≤4，并可选D条独立质量行解出v。

源码遍历全部乘积面，跳过D>g，选D质量行解D×D系统；奇异组跳过，全部解再验原约束。退化重复点不漏最优。非空compact多面体有顶点；完整遍历无可行点才返回INFEASIBLE。

两行k5在D0..4的乘积面数为900/4200/8500/9600/6460，乘C(4,D)求和：
900+16800+51000+38400+6460=113560。
源码visited必须等于declared。该数量不是实测时间、实验次数，也没有继续沿用旧3003预算。

## 3. 对偶证书与退化覆盖

R>1的活动ratio只在high×low间，每行至多floor(k²/4)≤6。两行12加质量4至多16；最宽10变量/2行和需8条原不等式，C(16,8)=12870。较少动作/变量行更小；R1/k1固定行先从目标、质量右端精确扣除。

最优点法向锥给-c为等式法向自由组合及活动不等式法向非负组合。商去行和后可删除依赖支撑，再以零乘子补足活动满秩基，源码完整搜索包含它。解Mᵀμ=-c、检查不等式乘子非负、下界fixed_cost−μ·rhs的符号正确；原值与下界相等才返回OPTIMAL。

verify_solution从原问题及x重建原活动行，核可行性、π=x/w、原选中行、乘子符号、stationarity及原始/对偶等值，不重新优化。它证明supplied rational LP，不证明A/B来自真实模型。float证据被拒绝；stats不是证书替代物。

§11 envelope在稳定满秩/互补/可微及共同支持条件下符号正确：+λ(x·dB−dd)、−γx_b dR、+νdw；源码等式乘子为−ν。退化换面或changing-generator hard codec不由此解决。若以后开放已消去固定行的权重导数，须显式重建固定贡献，不能只读variable_rows乘子。

## 4. 区间包含、共享115词与C01

内问题用A_U/B_U/d_L/R_L，外问题用A_L/B_L/d_U/R_U。在x≥0、区间有序及1≤R_L≤R_real≤R_U时，P+⊆P_real⊆P−。外最小值L与内解上界U满足0<L≤opt_real≤U。内不可行只得unresolved，外不可行才排除真实可行性。源码方向/状态正确；不自行算exp/log或把F64点值当包含界。

同π的行用w加权A/B、组权重求和、R取最小值，全部指数目标/质量矩严格相等。这是强制同策略的代数合并。原§7同owner/features/support即同π遗漏独立参数alpha；m=(0,1/4)、alpha1=1与alpha2=2会给不同概率比。**C01已闭合**：须同alpha与完整routing上下文；collapse自身没有这些参数，caller先验义务不变。B05按共同alpha的合成反例理解，矩阵不变。

自由logits的span≤B与ratio≤e^B等价，不等于115词sigmoid网络可实现。有限raw、[-4,4]参数box、共享特征矩阵、support和alpha都另外限制。§8共同alpha下的行偏移/logit/共享FΘ=Z判据正确；F满行秩不保证box内解，单条右逆失败也不排除nullspace解。库没有实现此非线性拟合。

Problem当前是相同固定支持的矩形表；不同支持不能zero padding，因为有限R要求支持坐标正。给定有理features相等不自动验证F64原字、真实owner/frame/支持/温度。对真实actor采用必要性结论前必须逐项绑定。

## 5. 全图改进与根旧表反例

预算反向归纳成立于固定图、实际采用策略、law/费用/偏好、共同单调域及严格减少预算。每节点在旧continuation上改善，配合子节点不降和单调性才推出根不降。根旧表改善或全局单层质量门不代替逐节点条件。比较时重新按V计算π，不能继续称固定π证明。

同表Q误差≤ε通过normalized CE的正权1-Lipschitz给两策略比较最多2ε损失；实际采用策略的额外值误差δ只扣一次。这没有为当前critic补出实际ε。严格根改善还需相关child敏感度正，只有routing概率正不够。

B08手推：旧child矩3/8，新11/16，β20/21；旧continuation矩<1/2、新>11/16。旧root上界13/24，新下界31/48，真实成本增量>5/48；根旧表上却预测改善>1/48。失败源于后继策略同时变坏，不是C0单调性失效。未来资格只算两个预声明整数幂和有理界；同行未调用幂或任何数学函数。

## 6. 固定九组的源码/手推核对

| 组 | 预声明解析关系 | 公共调用 |
|---|---|---:|
| B01 | R2：(1/2,1/4,1/4)，成本7/4，独立witness | 3 |
| B02 | R1 uniform，成本2 | 2 |
| B03 | p0=3/8，三层(3/8,5/12,5/24)，成本11/6 | 2 |
| B04 | 跨行门9/16，策略(7/12,5/12)/(1/3,2/3)，成本49/144 | 2 |
| B05 | 自由4/3、同π3/2、比9/8，共同alpha条件 | 5 |
| B06 | 完整2×5、四质量门、成本2/3、113560系统 | 3 |
| B07 | R∈[2,3]：外5/4、内4/3、比16/15 | 2 |
| B08 | 根局部改善而全图变坏的有理幂证据 | 2 |
| B09 | R<1、floatR、第五门、反向R区间四拒绝 | 5 |

合计26request/22return/4预期异常/52帧/28布尔检查/9solve，primal共113703。B07内部两solve分别计入，但对外一个API返回。内部面/消元不逐项journal，完整公共返回带primal/dual/所选面/计数；保全范围已明确。

九组并未实际穷尽一般API所有分支，如不同R行的所有退化组合、新ratio不可行例；一般完整性依赖源码和证明。没有借旧14项LP结果扩大本次资格。同行未修改或扩大矩阵。

## 7. 资源、失败保全和成功门

main首行启动work480/close60/absolute540计时；work alarm先武装min(entry+540,now+60)不可延长硬截止，再抛异常。closing到期直接_exit124，正常print/flush及退出仍受同一timer。SIGXCPU默认终止、CPU450/480、AS512MiB。达到硬门只保证durable prefix，不能保证最终ZIP/receipt。

输出create-only。request在函数前、完整return/exception在外部语义断言前落盘；frame/control的fsync和目录同步均存在。B09保存真实完整非法输入，未用标签替代。Fraction字符串、tuple/list、测量F64词显式保全，不经过JS Number重新编码。

52×131072=6815744 B，小于8MiB journal门；每control≤512KiB，归档前≤16件，raw≤16MiB，ZIP_STORED≤20MiB，外receipt≤512KiB，总artifact≤20.5MiB。盘free≥64MiB，建议normal600秒。它们是拒绝/截止上限，不是已测峰值或成功耗时保证；并不保证任意256bit输入都在CPU内完成。

成功合取primary为空、closing_errors为空、资格passed、完整archive与26/22/4计数；工作结束先前亦核52帧。归档完整成员/CRC/SHA/EOF后fsync，再写不自引用receipt；源码前后全字核同。没有自动重试、阈值变更或补跑。

## 8. Root执行与后续真实接入边界

可以把原4d8e6c12源、独立C01及本peer作为固定纯代数入口的源码审阅依据。真实解释器、绝对source/output、source-sha、normal及资源由root补齐；当前模板授权/实际字段仍空，没有本peer伪造passed。Root唯一决定实际运行。

真实GC接入须先核实际端点/normal/reader、A/B/event/费用/支持/alpha来源，再形成合法区间。自由表、ratio表、同观测表只对应其声明策略类。提出共享owner后必须重读实际π和端点，不能用LP最优代替实现成功。当前无sampler/encoder/生成器训练/HIA移植；动作彩票不会自动省去已执行candidate成本，连续gain/clock属于另一个控制profile。


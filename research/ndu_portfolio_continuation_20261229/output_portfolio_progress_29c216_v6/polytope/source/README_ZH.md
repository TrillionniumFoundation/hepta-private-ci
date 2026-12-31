# 四维线性预算多面体：有限精确分配器

状态：SOURCE_ONLY_UNEXECUTED。两个可调用模块已经实现；未导入或运行任何候选/数学函数。MF冻结后由root审阅并接新的有界owner。旧70c41裸simplex源和原actual不改。

## 固定目标与五例

目标始终是 F(a)=r·a−aᵀdiag(R)a/2−β(√(1+||z0+La||²)−1)。R是严格正对角，L可全相关，z0可非零。K={Ea=e,Aa≤b}保留sum(a)=1和四个−a_i≤0，故是非空紧凸多面体。每例的有理reference逐条核全部原约束。

固定输入SHA绑定五例：K00为β0裸simplex回归（精确a=(3/4,1/4,0,0)、F=9/16）；K01增加a0≤1/8，上限使uniform不可行；K02使用两行相关L、非零z0与a0+a1≤5/8、a0≤3/8；K03含冗余等式2sum=2、重复比例紧不等式a2≤0和2a2≤0，另a0+a1=1/2；K04独立等式固定一个单点，并保留冗余2sum=2。不增加输入或事后删除不利案例。

uniform只有满足全部原E/A时才评估；否则保留所有等式残差、slack和INFEASIBLE，objective=null。reference始终是可行比较项。没有clip、归一化修补或把不可行uniform当可部署收益。

## 精确约束基

对全部原E行做有理行化简，保存forward与backward两方向变换，连同rhs；保存E的右逆及pivot列。独立reader不做行化简，只核这些原等式。冗余行不会被忽略。

对每个J按大小再字典序枚举，包含空J，|J|≤4−rank(E)。完整C=[E;A_J]和rhs保存于独立registry。若C相关，保存非零left_null且left_null·C=0；该基不求解。若独立，保存C的右逆，核C W=I，再解至多8阶的
[H Cᵀ;C 0](a,λ)=(r−τLᵀz0,e,b_J)，H=diag(R)+τLᵀL。
每个τ都列全registry对应的结果，不能只列通过基。

每个独立基保完整weights/等式λ/原索引μ、全部原约束slack、KKT原式残差、互补性、完整紧集、z、variance、标量方程和拒绝原因。μ未选索引严格为0；μ≥0和所有原slack≥0才通过。多个退化描述可同时通过，完整a必须精确相同；选择登记顺序第一个，不声称活动基唯一。任何非预期奇异求解都整体失败，不伪装成数学候选拒绝。

完整性来自多面体法锥：将活跃法向量投影到等式行空间的商空间，最小非负表示可取线性独立支撑，大小至多4−rank(E)。若还有线性依赖，可沿依赖向量调整非负系数直至一个为0，保持法向量且由等式乘子吸收等式方向，矛盾于最小性。因此完整枚举含唯一QP最优点的某个独立基，无LICQ或严格互补假设。R>0保证独立基KKT可逆和QP点唯一。

## τ、原目标与误差界

令aτ是同一固定K上的精确QP点，zτ=z0+Laτ。保留原多面体证明的VI：sτ=||zτ||非增、τsτ非减，并且
τ2²(1+s2²)−τ1²(1+s1²)≥τ2²−τ1²。
正β方程严格单调，唯一根在[β/(1+V),β]，V=max_i||z0+L e_i||²来自外层simplex；顶点不必在K里。β0直接解τ0，不求平方根。

最多64次有理中点；每次全QP结果及符号、前后括号保留。精确端点/中点根可提前结束；否则最后评估括号中点。搜索不调用sqrt/isqrt。

最终Q96向外根仅用于真实原F、梯度与误差界。对精确QP点，n=r−Raτ−τLᵀzτ是K法锥，真实梯度为n+(τ−β/√(1+||zτ||²))Lᵀzτ。η=min R>0。Q96共用乘子区间给δ上界，故
F*−F(aτ)≤δ²||Lᵀzτ||²/(2η)，
||aτ−a*||²≤2gap/η。
这是原F强凹和精确QP VI的结论；不能把它用于任意近似KKT点。源码没有近似KKT支路。optimal_value_interval=[原F下端,原F上端+gap]。目标gap≤1e−12；不足则BUDGET_HOLD，保持原值、point和所有搜索原件，不继续预算外搜索。

β0的value/gradient精确有理，root=null、risk_multiplier_interval=[0,0]；不人为造一个sqrt结果。非零β的每个可行candidate/reference/uniform分别保存完整radicand/Q96 floor/平方不等式。全部梯度共用一个风险乘子区间，signed Lᵀz逐坐标传播，不能独立挑不相容根再称精确梯度。

## 接口与独立性

producer：source/polytope_allocator.py::produce_registered(input_bytes, put, guard)。
put(name, complete_bytes)必须由owner独占写、fsync、完整读回；本库在调用前发布不可退款字节/name reservation。每个τ、registry和case单独保全，不等最后一次聚合。AllocationFailure保留完整当前prefix、已登记输出和可能尚未完成的pending_name/pending_bytes；owner不得只记录异常名字。

saved：saved/verify_polytope.py::verify_registered(input_bytes, read, file_names, guard)。
read返回完整原字。reader不import producer，不运行QP/行化简/bisection oracle/isqrt；它按全部原矩阵关系核秩、KKT、拒绝原因和唯一a，以独立展开的Gram矩核variance，核完整搜索轨迹和端点平方。报告的fraction操作数只核严格类型和范围，不声称独立重演了所有Python内部操作。

返回VERIFIED_SAVED_ARITHMETIC与ALL_GAP_TARGETS_MET/BUDGET_HOLD分开。source/runtime/H/云权限和生命周期准入仍在owner外层，不能由保存算术pass代填。

## 有界范围

五例最大QP调用269；基记录6112；独立KKT求解≤6112；Q96根≤12；每τ最多42基。成功最多281数学文件，库name帽288、单件1MiB、累计64MiB，失败不退款。每basis结果≤64KiB；registry≤256KiB、case/RESULT≤512KiB。Fraction值≤4096bit，生产者最多64000000次登记Fraction操作；reader解析相同word帽，dot点积的中间值另限65536bit，其他固定维数关系不冒称逐操作计数。所有达到帽的异常保留失败/HOLD范围，不宣称这些帽保证完成。

这是新的库预算，不能继承70c41的210文件/128MiB或旧owner总帽。失败prefix与可能的pending完整字节必须由新owner另有显式预留；本版本预留8MiB逻辑prefix和1MiB pending，再加source/input/logs/metadata。每基的byte cap检查之前先保存candidate_pending，因此当前完整结果不会因触及该cap而从failure context中消失。尚无新owner/normal actual，不把标准库AST通过称为数学实际通过。正式Colab需另核4MiB单文件和96MiB总artifact合同；8MiB逻辑prefix须无损分片，不能直接作为一个物理产物。


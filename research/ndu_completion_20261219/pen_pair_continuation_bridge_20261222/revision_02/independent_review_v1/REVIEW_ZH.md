# PEN 两阶段 continuation：独立数学与源码审阅

## 结论

对最终修订索引 **3dc9a08115461f3cc608b76941c17c2810ba6d8b** 的限定审阅，未见新的确定数学或正常固定路径源码阻断。发现的两项问题已经在执行前作最小修订：明确逐原子缺陷区间是有理外包而不保证最紧；将 complete=true 移至所有可能拒绝的计费操作之后。原包 caf13b3725d0d3ec31a8449036e74bf6c1c66a1a 保留。

本审全文读取原八个 payload，另全文核对 point、portfolio、pair policy、critic 四个生产/实验父源，并核新包的全部派生身份与差分。总计22个不同对象、213,247字节，首末完整读回一致。五个改动目标的10 hunks、+43/−21正反逐字重构相等。唯一运行源码改动是成功标记的2 hunks、+1/−1；四个固定诊断与算术依赖原字未改。

在有限DAG、固定外部utility、共同可行目录、完整联合原子、正仿射近似以及整盒缺陷上界条件下，主文定理4的E/L归纳成立。四个诊断的26条预期与5次API调用可由源码和有理手算得到；这不等于诊断已经运行。

候选诊断、PEN、拟合、H、宿主、Cargo、HIA调用和ref写入均为0。Root仍需执行唯一实际诊断并核完整返回。

## 1. 联合原子、支撑、时钟和物理资源

主文61–90行及reference39–95、109–132行使用同一个atom的child、p、weight、approx_weight、duration和cost。每动作的物理p精确和为1；p=0必须使两种运输权重都为0。物理正支即使utility权重为0，也必须通过逐分量资源和时钟门。

这只证明所提供有限表内部一致；不能证明表已经由真实PEN的完整过滤、外部时延、失败、reset和输出联合规律产生。该来源义务在主文和合同中明确保留，非线性driver的信息揭示顺序也没有被终点表替代。

同一child可由多个原子到达；资源检查仍按每个p>0支分别核，不先做风险加权平均。reference实现的是路径余额。主文命题3的条件期望promise依赖同一物理条件law的tower；本实现没有冒充已实现一般条件期望预算分配器。F4另用有理反例证明风险权重不能代替物理概率。

deadline是固定边界：所有状态time≤deadline，非终端要求time<deadline；每条p>0边满足parent.time+duration=child.time。失败或超时的terminal值必须来自完整原表，不能删除失败质量、条件化到成功，或由未提供的真实failure law补零。

## 2. 盒闭合、有限秩和共同目录

每条声明边都要求child.rank<parent.rank，rank∈[0,8]。即使duration为0也不能形成无限动作循环；rank0必须为固定terminal。该条件足以支持有限归纳，比“存在某个可终止动作”强。

资源无效动作先进入rejected_resources。对剩余每个动作，真实与近似仿射盒像都必须落入当前状态盒。两种运输系数非负，故取所有child的lo或hi给有效闭合界；terminal G和critic u也分别落在盒内。重复child不破坏这个正系数盒像检查。

incumbent、candidate、近似argmax和真表DP均使用同一admitted数组。资源筛除的候选不得继续参与值认证。F4a因此在五个较低秩值记录完成后，以candidate_resource_or_name拒绝。

同一state共享同一个策略选择。若抽象state尚不充分表示实际公共历史，此表不能被提升为所有历史策略的最优值。192个神经字没有被宣称自动充分；完整模型、预算、已付输出、时钟、过滤与必要信念仍是前提。

## 3. E/L归纳

设整盒上|B_a(v)−Bhat_a(v)|≤η_a，Bhat_a(v)=qhat_a+Σ what_aj v_j，且what_aj≥0。两策略使用相同固定G和可拼接目录。terminal取E=|u−G|、L=0。

由整盒界、三角不等式和低秩归纳：

|Vπ−u| ≤ ηπ + Σ whatπ |Vπ_child−u_child| + |Bhatπ(u)−u|
        ≤ ηπ + Σ whatπ E_child + ρ = E。

对candidate：

Vσ−Vπ ≥ Bhatσ(u)−u−ησ−E + Σ whatσ (Vσ_child−u_child)
       ≥ Bhatσ(u)−u−ησ−E + Σ whatσ (L_child−E_child)
       = A + Σ whatσ L_child = L。

所以L_root>0是同一固定算子的严格改善充分条件；L≤0只是未获证，不一般地表示真实变差。α=max_admitted Bhat_a(u)−Bhat_candidate(u)单列且非负，重写A的首项正确。TD residual、模型缺陷、actor gap没有互相替代。

实际B的单调性、完整过滤和目录条件在主文保留。对一般非线性stopped NDU，仅终点、时长与成本的联合边际仍不足；必须给完整B或相应盒上的已证η。当前有限有理实现没有获得任意y,z driver、无限时控制或神经全局最优保证。

## 4. 两项发现及修订闭合

### F1：重复child时，缺陷区间不保证tight

原reference36b49bf22dcf15d6f70f6bb64334883ba506d7e8的29–36行逐atom对差系数取端点。若child重复，不同项引用的是同一个continuation变量，端点未必能同时实现。

静态反例：child x∈[-1,1]，两atom物理p=(1/2,1/2)，真实w=(1,0)，近似what=(0,1)，offset同为0。实际B(x)=Bhat(x)=x，缺陷恒0；源码外包为[-2,2]，η=2。

它仍覆盖真缺陷，不破坏保守E/L下界。修订主文f39bcfd81b72707d5d0000c6baa8d53166c41db7第98、159行与作者静态说明，已明确为精确有理算术得到的逐atom外包、重复child时未必紧。未增加算法、诊断或预算。若未来要求最紧盒范围，应先按child汇总差系数；本包不作该新要求。

### F2：成功标记早于最后可拒绝比较

原reference173行先设置complete=true，随后summary中的positive(result.L)还调用计费R.cmp；catch未复位，源码顺序没有建立“末次计费拒绝也返回complete=false”的不变量。

修订reference **e7b441f29fd5fea4b29c52161eff146df3e5c66f** 将唯一complete=true移至summary和caps均成功构造之后。catch保留first_error、此前records/menus/work，不再可能继承该提前成功标记。这里是静态顺序修复；本审未观察到实际上限失败，也未执行动态触发输入。

完整REVISION_02.patch **c83474bc89d64c2d9d5757ea250ce8950152d0ea** 已独立正反重构。除上述成功标记外没有更改参考数值计算；proof两处文字、contract/plan/static的关联pin同步闭合。

## 5. 四个固定诊断的独立手算

| 诊断 | 关键有理预期 | API与失败范围 |
|---|---|---|
| F1 | root old=-3/4、candidate=-1/4、gain=L=1/2；root α=1/4、ρ=E=A=0；L子节点改善1/2，R子节点改善1/4 | 一次完成；6 states、6 actions、6 atoms；12资源分量检查 |
| F2 | R错误近似动作备份0、真值-1/2，统一缺陷1/2；root gain=L=-1/4；critic E=0、actor α=0仍不能改善 | 一次完成；仍6/6/6和12资源检查 |
| F3 | η5 moment同为1/2，归一reward期望1与4/3；相同边际下deadline moment为5/8和1，failure mass均1/2 | 无reference API；仅固定有理身份，不调用exp/log |
| F4 | 风险加权成本1/2，物理期望1，违反期望预算3/4；正支成本2违反路径预算3/2 | 三次指定拒绝，保留解析和已解前缀 |

F1的近似argmax为right；真实DP的left/right都为-1/4，按原first-in-menu tie选left。该例并不声称真实right严格更差。root候选并非局部近似greedy，但经child改善得到L=1/2，符合原递推。

F2中incumbent critic精确、近似actor gap为0，仍因surrogate固定偏置使真实策略变差。R的C动作缺陷区间恰为[-1/2,-1/2]；近似C备份0高于B的-1/4，但真C为-1/2。root的真实gain与L均为-1/4。

F3令a=ln(2)/5仅作为数学定义。有理参考没有计算ln或exp。常数reward a的moment为1/2；概率(1/3,2/3)作用于(0,2a)时moment也是1/2，但期望reward分别a与4a/3。第二对联合law的短/长时长为(1/2,3/2)，deadline=1；good短配对保留5/8，good长配对超时后moment为1，两者失败质量均1/2。

F4的三个确切错误：

- **F4a candidate_resource_or_name**：right第一支cost[3,0]+child预算[2,2]超过root[4,2]。保留5个已完成值记录、3个menu记录、14次资源比较，无summary。
- **F4b same_joint_duration_and_child_clock**：right duration改成1/2但child.time仍1，整个图的时钟预验拒绝；零值记录、零资源比较。
- **F4c zero_physical_mass_has_zero_transport**：right第一原子p=0而weight=approx_weight=1/4，在第二原子解析前拒绝；零值记录、零资源比较。

五次API解析结构分别为(6,6,6)、(6,6,6)、(6,6,7)、(6,6,6)、(6,6,6)，合计30 states/30 actions/31 atoms。资源检查合计38，menu记录9，完整或部分值记录17。F3有14个有理加权原子，F4再加4个，algebra atoms=18。

26个唯一字面check名字与计划顺序逐项一致，5个字面call名字和2完成/3指定拒绝预期一致。以上是独立静态手核，实际返回值和计费计数仍须Root唯一运行验证；没有把作者预期或本审手算写成actual。

## 6. 原PEN接口与费用

此次另外全文读取的四个来源：

| 源码 | blob | 字节 |
|---|---|---:|
| hcsn_pen_point.rs | b421c3b84f95dacabecfe573ca8bff83eb82b56d | 12,984 |
| hcsn_pen_portfolio.rs | ac26a4f90343f55a19e6464cd8050efc78c16121 | 11,860 |
| pen_pair_policy.rs | bec768fe6e5a72b8d1e4a72e1af6ad9e4a489484 | 9,969 |
| pen_pair_critic.py | 6c241e3130bb28a6cd6ced4d7a377ed2a72f62ad | 9,561 |

point emit_inner第288–309行只读四个神经数组，付24次sum/8 feature division和480次readout FMA，改变used/remaining、mode/stage和attempted_logits。teacher final_view是已付Emit后的关闭session，不能当成可恢复state。

只有在同一完整输入、模型、数值环境与相同逐child算子序列下，Emit前神经投影才可与teacher四数组逐字比较。逐child、同full_pass_limit且teacher成功的费用关系为：

used_pre + EMIT = teacher.used_post；
remaining_pre = teacher.remaining_post + EMIT。

不能把portfolio共享remaining直接拿去与一个teacher的private remaining比较。还应分别保留pointcount、raw input、decay/model_delta、spikes、mode/stage、paid状态与错误边界。

portfolio step第166–243行对Refine预留POINT及全部未付head，然后按真实child差量settle。两个66顺序在合法成功条件下可比较child神经/事件投影、模型账和最终paid logits；admitted_actions、外部时间、失败支撑与一般stopped operator不能自动合并。额外view、复制、比较和控制调用不包含在15模型单位里。

独立推得：

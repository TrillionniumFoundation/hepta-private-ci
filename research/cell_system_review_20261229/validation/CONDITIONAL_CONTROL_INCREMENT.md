# 条件解析 NDU 控制增量审计（固定 b7a9acca）

## 1. 结论、范围与身份

固定审计 `b7a9acca608d2fb1570ec8471cda3a765c05b5a0`，比较基点为 `1475073bd1d1262860d016f28a4cbc3aeee1d30d`。两点间新增恰好15文件，全部位于 `experiments/multimodal_output_portfolio/conditional_ndu_control_20261229/`。本审计只读取固定 Git blobs、保存 JSON 和 NPZ，没有导入科学源码、运行资格／comparison、重训或求解新实例，也不追随后续 main。

**实际进展是：限定模型的条件解析控制器已有数学推导及真实数值资格；与旧 actor／原 SLSQP 的后续比较尚未在这个固定发布包执行。** 资格原件保留84个标量晚期解、60个NDU配置、120次独立二维SLSQP及120个导数差分检查，均通过其已声明门限。`QUALIFICATION_ARTIFACT_MANIFEST.json` 明确为 `comparison_executed=false`，README也明确后续比较未执行；15文件中没有 `COMPARISON.json`、连续解封存或网格评分产物。[资格原件][qualification]、[发布清单][manifest]、[阶段说明][readme]

源freeze中的 `scientific_execution=false` 是运行前冻结状态，不能据它否定后续已有的资格回执；它与资格完成后artifact manifest明确保存的comparison未执行状态属于不同阶段。

有两个独立的证据边界必须随结论保留：

- **固定提交的源依赖闭合不足。** 源冻结列出19份科学源，固定b7a对象树只能读到其中14份；`residual_hcsn_replay_20261229/` 下5份绑定依赖缺失。资格入口也无条件检查它们，故仅凭固定提交不能直接重现该资格。
- **保存内容比“所有轨迹／完整梯度均留存”的宽表述少。** 实际保存全部60条冷启动轨迹及冷启动q/U/Z/晚期U；没有暖启动逐点轨迹，也没有完整20维梯度数组。完整梯度在实现中实际用于求值与gap，但这些原始数组没有进入本发布包。

上述缺口不抹掉已保存的成功执行记录，也不把尚未运行的comparison补算为成功。完整文件、源pin、Git blob、NPZ容器与数组身份见 [CONDITIONAL_CONTROL_IDENTITY.json](CONDITIONAL_CONTROL_IDENTITY.json)。

## 2. 解析归约真正成立的前提

模型是四个同质服务过程、两个决策时点和均匀目标标签。服务预算 `B∈[.25,2]`，截止概率 `delta∈[.2,.8]`，价格 `price∈[0,1]`；归一化服务曲线为 `g_B(t)=(1-exp(-alpha*t))/(1-exp(-alpha))`，`alpha=51B/160`。NDU driver严格固定为 `dt=.5, rho=.4, curvature=.15, beta=.3`，noise profile必须是complete。[条件控制源码][conditional]、[推导][theory]、[Profile与有限控制依赖][finite]

这些限制不是只写在文稿里：Profile检查预算、价格等范围；ConditionalController再检查固定driver、完整风险及截止概率范围；PolicyBatch检查完整协方差与严格单调门、`max(alpha)<log(2)`。在这个范围，`alpha≤.6375<log(2)`，`H'(U)≥1+dt*(rho-curvature)=9/8`。八事件概率的最小值为.05，充分单调因子的最坏平方为 `.3²*.5*19=.855<1`，所以每个事件坐标的根值权重严格为正。[依赖实现][policy]、[实际协方差与单调检查][finite]

完整创新是七维：截止、三个目标对比及三个交叉项。实现居中后计算实际协方差，解线性系统得到投影Z，不是以单一deadline投影替代完整风险。对该完整正交模型，实数恒等式是 `||Z||²=Var(Y)/dt`；资格的独立值计算在对称策略上使用两类事件值的方差，属于独立计算方式，不表示一般完整策略的风险只需一维。[有限控制依赖][finite]、[独立资格实现][qualify]

推导对这些限定条件的使用是实质性的：终端目标／非目标平方损失在允许服务区间严格凸，因此负损失严格凹；递增凹的H逆与凹的均值减风险算子，通过严格事件单调性逐层保留联合严格凹性。紧致凸的完整策略多面体上存在唯一最优。24种同时置换服务坐标和目标标签保持模型不变，故唯一最优对称；删去目标揭示后的非目标晚期服务严格改善损失并不增加成本。因此20维策略可归约为早期 `u*1`、晚期 `v*I4`，约束 `0≤u≤1/4, 0≤v≤1-4u`。[推导第2节][theory]

本审计未发现这条限定推导的具体代数反例。它依赖同质曲线、标签对称、固定风险门及短时域结构，不能推广成任意训练后的自然decoder、异质模态、一般离散动作或网络参数目标的解析最优性。

## 3. 闭式的是晚期份额；早期和未知U仍需求根

令 `c=exp(-alpha)`、`d=price*B`。固定u以后，所有晚期事件的共同价值单调影响根，晚期份额等价于最大化：

```text
ell_u(v) = -(g_B(u+v)-1)^2 - 3*g_B(u)^2 - d*v
z_star = (c + sqrt(c*c + 2*d*(1-c)^2/alpha)) / 2
t_star = clip(-log(z_star)/alpha, 0, 1)
v_star(u) = clip(t_star-u, 0, 1-4*u)
```

`target_total()` 的hypot表达式与上述正二次根一致；零成本显式取1，`d≥2alpha/(1-c)`显式取0。随后carry、zero-late、interior三分支的 `dv/du` 分别为−4、0、−1，符号与源码一致。部分最大化使用联合凹目标和联合凸可行域，而不是把任意多个凹函数的逐点最大值误判为凹。[源码][conditional]、[推导第3–4节][theory]

**辅助函数的代码准入比当前数值资格宽。** 独立调用 `target_total(alpha,cost)` 只检查有限 `0<alpha<log(2)` 和 `cost>=0`，没有profile对应的alpha下界。以 `alpha=1e-20, cost=1` 为例，沿源码的binary64路径，c与z可舍入为1，进而返回0；原始实数目标随alpha趋零约为 `1-cost/2=.5`。更小alpha还可能使 `2*cost/alpha` 在乘回小denominator之前溢出。这里是静态数值边界分析，本审计没有执行该新输入，也未更改源码。

因此hypot／expm1／log1p的使用不能认证整个 `(0,log2)` 准入域。实际NDU入口由Profile强制 `B∈[.25,2]`、`price∈[0,1]`，所以 `alpha∈[.0796875,.6375]`；上述极小alpha点不在其内。已有84标量资格只使用 `.0796875,.3,.6375` 三个alpha，完整60配置也属于预登记范围；应称为限定profile及已列标量点的资格，不称为独立辅助函数全准入域的数值闭合。

早期目标严格凹：先看两端单侧导数，选择下端点、上端点或唯一内部导数根。源码用Brent，`xtol=2e-13, rtol=8*eps, maxiter=60`；暖启动仅用一个可行u收紧符号括区，不能改变目标或门限。分支交界处晚期偏导为0，使沿最优晚期路径的一阶导数相接。

“解析归约”不等于完整U解析已知。每个policy求值仍通过原完整协方差求Z，分别解晚期U和根U。依赖求根器是有括区保护的Newton／中点迭代，检查 `abs(H residual)≤4e-14*(1+abs(U))`、最多65轮并拒绝非有限量。控制变量u的导数根、NDU的H根残差和完整策略的一阶gap是三种不同诊断。[PolicyBatch][policy]、[根求解器][finite]

当前资格有37个内部早期根、23个精确下端点，没有上端点解；最优晚期面为32个carry和28个interior。标量84例另外包含零late、成本阈值及更高成本边界；这些标量辅助点不把NDU Profile的price≤1扩大。

## 4. 完整策略最优性与浮点残差不能混写

实数凹目标的完整可行域支撑残差为 `Gamma=support_P(gradient F)-gradient F·q`，满足 `0≤F*−F(q)≤Gamma`。对对称策略，记 `a=F_u, b=F_v, s=1-4u-v`，完整支撑为 `max(0,a/4,b)`；三个面分解分别为：

| 支撑面 | 分解 |
|---|---|
| idle | `-a*u-b*v` |
| all-early | `a*s/4+(a/4-b)*v` |
| all-late | `b*s+(4*b-a)*u` |

`residual_parts()` 仍调用完整20维支撑，并保存对称支撑误差与策略对称误差；没有只凭二维导数停止就宣布完整策略最优。对应面上的分解非负依赖可行性和该支撑面选择，不是任意梯度／策略都可直接套用的无条件分解。[条件诊断源码][conditional]、[完整支撑实现][policy]

现有PolicyBatch的 `observed_root_budgeted_gap` 是原gap加上 `8*root_gradient_budget`。后者由已观测根／晚期H残差、根斜率下界等传播而来，源码明确限于exact-aggregation的根误差贡献；指数、对数、协方差、浮点聚合与所有舍入没有被区间包围。因此必须保留“实数策略损失定理”与“F64观测gap”的区别，不能因1e-13级数值就声称形式认证的精确最优。[PolicyBatch.evaluate][policy]

保存的冷／暖解中，根H绝对残差最大 `5.2534365746481626e-14`，晚期最大 `3.3861802251067274e-15`。前者不是违反4e-14相对规模门限的证据，因为实际门限乘以`1+abs(U)`。它们也不是控制变量导数根的绝对残差。

## 5. 实际资格内容、原始计数与数值

完整读取9353行QUALIFICATION JSON并静态聚合后，摘要与逐例原件一致：

| 检查 | 实际范围 | 最大保存误差／残差 |
|---|---|---:|
| 晚期闭式份额与独立标量Brent | 3个alpha×7个cost×4个early＝84例 | 8.881784197001252e-16 |
| 完整协方差值与独立两事件moment／Brent值 | 60配置 | 4.624078897563777e-14 |
| 独立二维SLSQP | 每配置2个预声明初值，共120次，120次success | 4.844458167951871e-13 |
| 分支导数与独立值的中心差分 | 每配置2位置，共120个 | 1.5230661176701688e-10 |
| 冷启动完整观测gap | 60解 | 1.6741273687446784e-13 |
| 冷／暖u差 | 60对，暖初值固定.075 | 5.079270337660091e-14 |

60配置精确对应预登记的3预算×4截止概率×5价格，顺序亦匹配。全部60行的passed可由其保存字段与源码门限重新判断为true；scalar误差字段与保存的formula／Brent差相同，stdout摘要与完整JSON对应字段相同。没有资格失败或被丢弃的failure字段。[协议][protocol]、[完整资格原件][qualification]

冷启动共338次PolicyBatch求值，暖启动共355次；这是资格中任意固定暖初值.075的计数，不能解释成actor暖启动已更快。每次PolicyBatch求值还含多个U根与Z计算，所以这些数不是全部标量根迭代数。此处120次独立SLSQP是资格参考，**不是后续比较计划中的148次旧actor强制refine**。

资格参考自行写出两类对称事件的值、方差惩罚与两个Brent根，不读取本求解器的U/Z；二维SLSQP用有限差分梯度、两个固定初值、maxiter80、ftol1e-12。其成功与数值一致性是有信息的独立算法对照，但全部仍是F64数学／数值资格，没有多精度或全浮点区间证书，更没有神经泛化意义。

这60配置运行的是冻结解析服务曲线与NDU求值器，不是再次调用upstream HCSN flow来复放296条旧actor策略；后者在comparison入口中仍是独立的前置证据，不能从本次资格数量推得。

实际运行回执：科学入口 `1.903956770998775s`，含启动子进程 `5.135811697997269s`，exit0、未超时；Python3.12.16，峰值RSS62856 KiB。资源JSON与回执一致记录CPU affinity `[0]`、相关库单线程、512MiB地址空间软／硬限及30秒deadline。provider是已授权本地隔离CPU；cloud busy为运行方的说明，本包没有云准入失败原件或job ID，不能称为Colab执行。launcher只给SHA256，未附其源码，本审计没有独立重演OS资源限制。[回执][receipt]

## 6. NPZ确实保存了什么

`CONDITIONAL_POLICIES.npz` 为3320 bytes，SHA256 `436ede6e401962959af89ee1a4754be6d81161a93e4bb302fa47084219c2aac6`。ZIP成员CRC检查通过；以`allow_pickle=False`只读解码，四个数组均为有限float64：

| 数组 | shape | 原始数组bytes | 对应证据 |
|---|---|---:|---|
| q | `[60,5,4]` | 9600 | 与逐例冷启动u/v生成的对称策略逐元素相同；最小份额0，最大预算超额0 |
| value | `[60]` | 480 | 与逐例cold.value逐元素相同；范围约[-.8215693161,-.1758427110] |
| z | `[60,7]` | 3360 | 保存完整七维投影结果 |
| late_value | `[60,4]` | 1920 | 四目标晚期U；目标间最大F64散差5.551115123125783e-17 |

最后一项数学上应对称，实际原件不是逐bit全相等，散差仅为上述浮点量级；没有把它伪报成完全相等。每个.npy成员及其C-order数组payload的SHA256均写入静态身份JSON。[NPZ][npz]、[静态身份](CONDITIONAL_CONTROL_IDENTITY.json)

`qualify.py` 只保存冷启动trace，60条合计338个cache点，长度与cold.policy_evaluations一致；warm只保存summary。NPZ没有gradient字段，JSON没有每个点完整5×4梯度，只含partial_u、partial_v、derivative、observed_gap等摘要。因此THEORY第4节“所有调用点、完整策略梯度均留存”不能无条件套到当前资格归档。实现算过完整梯度，不等于审计者已拿到完整梯度原件；本次没有为补这个缺口重新求值。[资格保存逻辑][qualify]、[理论留存表述][theory]

## 7. 源冻结的五项缺口与最小闭合路径

本发布清单的14个受列文件，加清单自身共15文件，全部bytes／SHA256与固定Git对象一致；源freeze的SHA也与报告、stdout、receipt及artifact manifest一致。但freeze.scientific_sources的19项中，固定b7a只含14项，缺少以下同一目录下的5项：

```text
experiments/multimodal_output_portfolio/residual_hcsn_replay_20261229/
  PRE_RUN_PROTOCOL.json
  SOURCE_FREEZE.json
  THEORY_ZH.md
  __init__.py
  replay.py
```

它们的预期完整SHA256已逐项保留在静态身份JSON中；本审计没有从后续提交寻找替代字节。6个新科学源／协议／证明和8个现有依赖均可核对，另外5个是“固定对象树缺失”，不是“已读取但哈希不符”。[源冻结][freeze]

`qualify.verify_freeze()` 在开始标量与NDU检查前遍历全部19项并直接read_bytes，因此这些虽属于后续replay依赖，也会阻断干净固定checkout的资格入口。成功回执只能说明当时运行环境具有其检查所需的匹配文件，不能由此认定发布树已自包含；本审计没有执行入口去制造第二次同义失败。[资格入口][qualify]

最小闭合方案是另行附上／发布这5份**与既有预期SHA匹配**的原件，并说明来源和关联；保持本次源freeze和资格原件身份不变。不能删除依赖检查、换成后来近似源码或把新的集合倒写成b7a已具备。即使补齐源码，comparison仍需真实all296 replay报告及其7个输入身份，再取得实际比较产物。本次只报告缺口，不修改清单或源。

## 8. comparison已有契约，尚无执行结论

`compare.py` 明确要求：当前freeze对应的qualification.all_passed；9个旧actor／评估产物哈希；all296实际HCSN replay通过且training_steps／actor_parameters_updated为0；replay源及upstream pins相等；replay精确消费7个旧输入。它并不只看一个无来源的passed布尔。[comparison入口][compare]、[协议][protocol]

| 后续项目 | 源码／协议计划范围 | 固定b7a执行证据 |
|---|---|---|
| 冷启动条件控制 | 24原训练＋36已观测开发＋1已知回归＝61配置 | 未提供 |
| actor-u暖启动 | 4个旧最终seed×37已观测点＝148 | 未提供 |
| 强制原refine | 同样148，trigger=-1，包括旧门未触发实例 | 未提供 |
| raw与只修正late诊断 | 4×61＝244 | 未提供 |
| K12/K24网格评分 | 冷／暖／SLSQP／late-only，连续解先封存 | 未提供 |

原36＋1点已是开发观测，不是新的持出。冷控制器确定性结果在seed轴广播只是对齐表格，不是4次独立重复。late-only只保持原u并换成条件最优v，实数值不会下降，但gap不保证单调改善；源码保留这些方向的原始结果，不预设sigmoid不能达到精确边界就是旧actor失败的主因。

比较计划先写连续决策NPZ与seal，再解析旧SCORED_POLICIES数值，量化用固定largest-remainder／carry规则，不新跑DP。之前的哈希核验会读取旧文件bytes，但没有用其oracle数值选择连续策略。量化后策略也不被称为离散网格精确最优。

未来比较的计时／资格门仍需分开：条件目标是1e-8；原refine保留40轮、ftol1e-12、gap目标1e-5。`nfev+2`与time覆盖refine内部求值及构造；comparison外层另一次验证求值、actor前向等不在该计数／计时中，不能直接当端到端性能优势。`slsqp_target_passed`单独记录，最终异常门不要求它为true，允许保留SLSQP质量失败；`execution_complete=true`也不等于所有竞争控制器都成功。[comparison实现][compare]、[原refine][assess]

截至固定b7a，不能报告新控制器已修复旧actor的质量失败、已胜原SLSQP、已解释全部31个未触发实例或已获得实测加速。可提升的是固定同质模型的控制方法与数值资格进度；不涉及新的参数学习、自然全模态解析控制、生产Cell采用或部署。

## 9. 关键固定身份

| 证据 | SHA256 |
|---|---|
| conditional.py | `151539fea1f98d26f59d0a1b8ba210fa4d921fbdf2ed59cbeb0807a63eb7c18e` |
| qualify.py | `9bcf6e54ff18b7fda42ec69f962be5047fbf7bf08b476556ce14463461d3d242` |
| compare.py | `c2e0c4a283e7a330904aac9cb21abe8df54991e3ccef3dc1b5944fba8e14acdb` |
| SOURCE_FREEZE.json | `09b7548a4f91ec9cb556973c24aaa4bee686862799bf2f4ee0f49c43a75f3ed7` |
| QUALIFICATION_ARTIFACT_MANIFEST.json | `d8318619a906e296946e0ee84755a83da24ad6651845c6106ad11e3a942eeee3` |
| QUALIFICATION.json | `ca12bb08c9a09ce8df017930e96dfbc03cd26b28db62fb096f38d1cb653a7742` |
| RUN_RECEIPT.json | `1c5439f17c4c59f6f4b24eb7fb52cf68b6cfc83adbac213ec35f4894b5394898` |

本增量只新增此报告及静态身份JSON；V3源码、测试、运行快照和其交付manifest保持冻结。没有新科学执行、源码修订、commit或push。

[conditional]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7a9acca608d2fb1570ec8471cda3a765c05b5a0/experiments/multimodal_output_portfolio/conditional_ndu_control_20261229/conditional.py
[theory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7a9acca608d2fb1570ec8471cda3a765c05b5a0/experiments/multimodal_output_portfolio/conditional_ndu_control_20261229/THEORY_ZH.md
[protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7a9acca608d2fb1570ec8471cda3a765c05b5a0/experiments/multimodal_output_portfolio/conditional_ndu_control_20261229/PRE_RUN_PROTOCOL.json
[qualify]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7a9acca608d2fb1570ec8471cda3a765c05b5a0/experiments/multimodal_output_portfolio/conditional_ndu_control_20261229/qualify.py
[compare]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7a9acca608d2fb1570ec8471cda3a765c05b5a0/experiments/multimodal_output_portfolio/conditional_ndu_control_20261229/compare.py
[freeze]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7a9acca608d2fb1570ec8471cda3a765c05b5a0/experiments/multimodal_output_portfolio/conditional_ndu_control_20261229/SOURCE_FREEZE.json
[manifest]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7a9acca608d2fb1570ec8471cda3a765c05b5a0/experiments/multimodal_output_portfolio/conditional_ndu_control_20261229/QUALIFICATION_ARTIFACT_MANIFEST.json
[qualification]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7a9acca608d2fb1570ec8471cda3a765c05b5a0/experiments/multimodal_output_portfolio/conditional_ndu_control_20261229/results_qualification_v1/QUALIFICATION.json
[receipt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7a9acca608d2fb1570ec8471cda3a765c05b5a0/experiments/multimodal_output_portfolio/conditional_ndu_control_20261229/results_qualification_v1/RUN_RECEIPT.json
[npz]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7a9acca608d2fb1570ec8471cda3a765c05b5a0/experiments/multimodal_output_portfolio/conditional_ndu_control_20261229/results_qualification_v1/CONDITIONAL_POLICIES.npz
[readme]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7a9acca608d2fb1570ec8471cda3a765c05b5a0/experiments/multimodal_output_portfolio/conditional_ndu_control_20261229/README_QUALIFICATION_ZH.md
[policy]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7a9acca608d2fb1570ec8471cda3a765c05b5a0/experiments/multimodal_output_portfolio/residual_controller_20261229/policy_residual.py
[finite]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7a9acca608d2fb1570ec8471cda3a765c05b5a0/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/finite_control.py
[assess]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7a9acca608d2fb1570ec8471cda3a765c05b5a0/experiments/multimodal_output_portfolio/residual_controller_20261229/assess.py

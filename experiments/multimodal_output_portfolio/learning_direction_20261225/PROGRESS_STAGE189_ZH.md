# 固定生成器的收益界、真实状态执行与下一轮动力学训练

记录时点：2026-12-25 16:23 UTC（纽约11:23）；CI引用16:19的独立观察。研究分支已推至`c4b52aa04fe5727d6eedbb8822279e817b35cd16`，通过双parent合并保留main至`2700b04b4dc93c32f2b9f32e1840a60ce7b58fe3`。以下是第二十一节之后的新证据；既有原始结果、费用、拒绝候选和失败均保留。连续研发仍在进行，全部原目标和二十小时要求均未宣称完成。

## 1. 固定生成器的所有已保留细化路径均低于自身Emit

新增分析只读取已有两组与64组输入的完整原件，不运行模型、不生成新上下文、不更新参数。66个不同输入形成136个输入—模型组合，每个组合保留21条终止路线，共2,856条。除136条直接Emit以外，**2,720条refinement路线在原固定收费下全部严格低于相应模型、相应输入的Emit。**

对路线p，净值为`s_p=T_p−λ(4+18 depth_p)`，其中`λ=1/2000`。若每条路线都有`s_p≤s_Emit`，则任何仅改变这些路线概率的自适应或随机策略都不可能超过Emit的外部entropic CE。这是逐路线支配推论，强于只发现一个已训练actor失败，但仅覆盖已保存输入、模型和有限路线；没有扩展为总体或所有生成器的不可能性。

64输入candidate2中，细化路线与自身Emit的最小净差为`0.008855595876930513`；逐路线不再被支配所需的最大费用阈值为`8.022451281638107e−6`，原价格`0.0005`约为它的62.3倍。该阈值只刻画至少一条路线的净值能否超过Emit，不是可实现反馈策略的总体盈亏平衡价格，也不用于改写原定价。

保留原floor约束时，两种refinement动作各至少1/16，根部至少1/8质量落到严格较差的路线。利用最小差δ可进一步给出

\[
\mathrm{CE}(\pi)\le\mathrm{CE}(\mathrm{Emit})-
\tfrac14\log\left(\tfrac78+\tfrac18e^{4\delta}\right).
\]

64输入candidate2的自身Emit pooled CE为`0.514595154188737`，该上界为`0.513448880356425`，仍有约`0.001146273832312`的差距。保存的F64 terminal字作为精确有理数处理；指数与对数使用90位Decimal，没有声称向外舍入或未舍入真实物理的误差证明。root核对原64输入归档全部120个成员及本次完整输出，没有重跑原科学计算。[完整公式、结果与原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/66dd32955e704dc299f596f3791633fb5b51a4fb/experiments/multimodal_output_portfolio/fixed_generator_path_dominance_20261225)。

该结果把下一步工作定位到真正改变生成动态、信息或读出能力。继续调同一生成器的路由，不能闭合这组数据上的Emit差距。

## 2. 新动力学实验保持根输出不变，只训练78个状态更新坐标

下一轮协议已经完成设计审读，源码正在实现；此记录时点尚未运行新上下文、梯度或训练。anchor固定为原始九参数块模型，训练范围仅为`body[:68]`与两组五维`driver_raw`，合计78坐标。encoder、双head、adapter、其余body、actor、创新概率核与偏好核均固定。冻结参数不删除它们对后继状态的输入导数，完整VJP仍保留。

根部encoded5、400初态、readout、head、输出概率及原核值要求逐F64字保持相同。静态Emit单独实现，只做一次初始化和两个head，实际费用3；动态政策继续支付原4/22/40路径费用。这样可以区分直接输出改进和同一直接输出基础上的额外计算净收益。

协议预先固定16拟合、32选择、64评价合成上下文及不同种子；最多32次完整梯度更新、每次12个固定回溯步长。所有提案、拒绝、费用与完整参数身份保留。选择先检查相对实际静态Emit的外部CE非劣，再在合格候选中按递归NDU选取；Emit始终是候选，评价前封存选择。有限线搜索不被称为全局最优或KKT完成。既有517个确认输入仍未用于这一轮。

原fixture的三角函数head和encoder在理想实数下具有低秩结构；这尚不是F64零误差秩证明或新训练必然失败的结论。若冻结head限制可达输出，新实验将据实暴露限制，不能由此否定一般Hepta架构。

## 3. 不确定条件律的动态风险承诺已完成首次有限资格

二事件区间不确定律的robust实现已完整冻结并首次运行。24组case/cap、334个完整策略、428个预算选择、1,574个节点和15,626组端点配置全部通过；56项拒绝覆盖核前准入、极稀有概率下溢和资源限制。断言前日志1,724行，一次执行、零重试。root从保存的Fraction结果重新核对全部策略节点与预算选择，未调用原科学模块。[完整理论、源与首次结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4941e781f31fa6b7e9a41227479f8521141b6168/experiments/multimodal_output_portfolio/ndu_robust_promised_risk_20261225)。

实现区分名义零概率与不确定集合中实际可能的事件；最大路径成本覆盖整个可能支持。逐节点矩形集合可以保守；对同一个未知目标不能默许每个节点重新选择互不兼容的隐藏law。最坏情况矩较低，也不自动意味着相对每一条law自己的baseline都非劣。

为处理后者，新增固定隐藏law的向量承诺证明：请求开始时选定隐藏law，后续不切换；只在公开历史上选择同一政策。每条law保存自己的剩余矩，条件化时保留完整联合似然。逐坐标不高于同law基线，才能推出所有固定混合的非劣；仅比较最大坐标不够。证明、接口和独立审查已推`f3baf44a`，尚无该向量接口的可调用实现或真实law覆盖保证。[固定law向量证明](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f3baf44ad8bdf0c20ccc6b871ad0e44c33f883ac/experiments/multimodal_output_portfolio/fixed_law_vector_promise_20261225)。

## 4. Prepared400首次验证已完成；Tree400补上实际比较次数

Prepared400六项新增Rust测试通过，旧350项被过滤。56次原生请求与56次独立NumPy请求对比53,368个连续坐标，最大对称缩放误差`3.798476924587045e−15`；路线、深度、费用、token、u8图像与身份精确一致。每次只初始化一次，然后消费同一私有400状态，执行0/16/32个tick与一次paired head。root独立重算保存数组；一次读取器分母实现错误及修正也保留，不被说成科学模型重跑。[结果和原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c4b52aa04fe5727d6eedbb8822279e817b35cd16/experiments/multimodal_output_portfolio/native_prepared400_20261225/results/first_v1)。

Prepared400的树比较次数仍由调用者声明。新增Tree400将有界树、模型身份、root15 profile与实际账本绑定到不可变owner：最多31节点、4次有限F64比较，拒绝循环、共享节点、不可达节点或身份不符。finish自行遍历和计数，不接收调用者给出的路线或比较次数；成功费用`3+16d+k≤39`。进入的模型调用、成功调用、失败与状态回滚分别记录，回滚不退还实际已付工作。

Tree400全部23个源/协议成员及清单已冻结并推至`35aaceb3`，root和独立代理均完成源码审读。新9项Rust测试与16原生/16NumPy请求矩阵已排定，等待成本窗口释放后首次执行。此时源码冻结不等于新测试已通过。[完整冻结源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/35aaceb31bf2afe4f7becd5b1f09d19a3db36d47/experiments/multimodal_output_portfolio/native_bounded_tree400_20261225)。

## 5. 硬件成本实验已通过首次测试与构建

成本源、输入、依赖、协议与两份独立审查已在`02e16b07`完整冻结。计划比较同机单线程下的完整Rust API与Python批量1模型/codec，并保留独立释放成本；Rust encoder/carry/actor/head各阶段独立计时仍是另一项未实现工作，不把整个API时间冒称阶段分解。

固定首次资格含5,632次模型调用；正式矩阵含两次warmup和20次测量，所有顺序、输入、原模型和错误保留规则预先固定。它不训练模型、不访问CE或隐藏标签、不重定价旧实验。执行前已保留共享clone缺失promisor对象、未物化外围文件与PATH缺少nextest的原始失败，均发生在新模型测量之前。

一次性完整预检确认18,326个index项中13,131实际存在，5,195缺失在外围目录；196包Cargo metadata通过，675个本地manifest/声明target/路径依赖必需文件全部存在且逐身份核验。实际装配绑定物理快照与冻结overlay，不声称完整c85 Git树同一。随后两项新增测试2/2通过，release build完成，Cargo.lock未变；新binary为3,850,032字节，SHA256 `8d643a988913711302057ef186487c72a880257079182a5527745a3feca598f0`。首次模型资格与测量正继续执行，尚无硬件时延结果或加速结论。[冻结源和协议](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/02e16b07c2dd2975e479b181087aaad8f6d1d0c6/experiments/multimodal_output_portfolio/hardware_cost_20261225)。

## 6. 并行自然四模态结果已完成，强copy基线仍领先

并行提交`54959a5d`新增完整本地首次执行。root已完整阅读公开结果和执行wrapper，独立审读继续核查选择链与原件索引。执行使用单独声明的ROG本地CPU profile，科学core仍为`a20f39b0`；不标成Colab。prepare产生两套梯度、六个提案，train和eval分别完成八候选×八情景、64棵actual树和56棵soft树。

训练选择为`memory_anchor`。六个梯度候选虽都提高pooled CE，却全部违反预先固定的逐模态平均质量非劣条件，因而全部拒绝；没有放宽`1e−12`容差或在eval后改选。eval CE为：legacy `0.235809521118`，memory anchor `0.555139888050`，六更新约`0.55837–0.55886`，独立低费用input-copy基线`0.730211124380`。因此本轮推进了可见内容保留和实际codec接线，但动态反馈净效用仍低于copy。

这16个自然情景两侧此前都用于开发，本轮没有新增encoder调用，六更新各是从同一anchor出发的一步；soft目标是entropic特例而非400状态非熵隐式根。它关闭既有自然memory执行缺口，不构成新留出集、自然语义生成能力或基础模型规模证据。[完整结果与选择封存](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54959a5d61c4f460e338b8e4d9b8fe9af2f740ed/experiments/multimodal_output_portfolio/natural_local_execution_20261225_418/RESULTS_ZH.md)。

独立只读核查确认本地4 MiB单文件限制与80 MiB journal上限没有冲突：后者是20个最多4 MiB的分片总量。prepare journal为29,960,192字节，train/eval分别71,469,568和71,467,008字节；最大分片均4,194,304字节，三阶段exit0。该检查不重新读取媒体或运行模型。

另一并行恢复版本保留全部118,100个有限floor政策、66,260个可行候选及84条实际lazy路线。选中常量floor顶点CE约`0.5132899809861702`、平均抽象工作6.53125，改善旧随机actor却仍低于自身Emit。新恢复导出、运行代码、数组和耗时与丢失旧原件明确区分。root已读结果与恢复范围，尚未独立复算所有118,100行或325数组。[恢复结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f2a8e11a1ccb1fcbb25c561d0cd15ae75a4779e/experiments/multimodal_output_portfolio/weighted_floor_constrained_recovery_v2_20261225/RESULTS_ZH.md)。

## 7. 连续时间NDU需要新的尺度合同

root已读并行连续尺度审计和其公开资格。相同h=1核至少对应三种不同缩放极限：二次Z风险、保留tanh²(Z)风险、风险消失。固定正Emit floor使每步强制停止概率不随h下降，物理剩余时间趋零；固定每步费用同样不能直接成为有限运行费率。公开567配置/精度的数值资格支持声明的一步展开，不代替多步收敛证明。[连续尺度审计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f7ce7811323d3bdbda9a6b543797e54e430558c8/experiments/multimodal_output_portfolio/ndu_continuum_audit_20261225_418)。

root另行推导保留tanh²(Z)的B族方案：父状态率固定、p∈[ε,1−ε]、运行费hℓ，并用匹配的一阶零均值二点扩散。保守条件`h≤(ε/(2α_max))²`保证备份单调、sup范数非扩张；有限时域界为`G+(T−t)(α_max+L)`。在障碍连续、动作/插值一致、边界合同与比较原理成立时，才由单调稳定一致性得到相应viscosity解的条件收敛。

新证明给出每步误差δ的累积界`e_T+Nδ`，以及统一Bellman residual与真实greedy缺口控制的策略差界`2e_T+N(2δ+ε)`。训练平均残差不能替代统一界，固定F64容差不保证h→0收敛。独审发现的障碍连续性和预算费用率非负两项假设已补齐，并通过窄范围复核。实际400状态连续尺度、预算退化边界比较原理与神经参数全局最优仍需建立。tanh²不是全局凸函数，不能由此推出Merton闭式权重。该新证明此时尚无对应新数值执行。

## 8. HIA、主仓、CI与资源的最新边界

原两个HIA整数核的1,024次native和1,024次VM结果保持原状。并行`baf272ce`又加入cap40常量floor actor v2：完整256个u8的baseline/candidate合计512 native、512 VM，非法码用标量拒绝值，预算转移保持4/22/40。v1 trap接口超时和未知实际子调用数保留。root已读完整报告，未独立重读全部native原件；它没有执行400浮点模型或证明真实随机桶均匀，也不构成加速。[新标量核范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/baf272cea0b63584f0c320d73be73a5e47ae9929/experiments/multimodal_output_portfolio/hia_floor_actor_20261225/README_ZH.md)。

main新增五提交共74文件（73新增、README加六行）已原样合入；独立审读25文件、其余49仅核对目录元数据，九个tree身份重算。真实Pythia固定六任务直接编辑0/6，同257坐标BP为1/6；八状态同一READ标量上解析与margin64 BP均8/8。Q48最大margin仅覆盖单轴与八行；两条law下任意正q都使secondary退化的结果保留。[增量审读及原样合并对象](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c4b52aa04fe5727d6eedbb8822279e817b35cd16/experiments/multimodal_output_portfolio/main_increment_2700_audit_20261225)。

16:19 UTC时PR8806保持open/draft，211 commits、1,498 changed files，head为c4b52aa0、base为2700b04b；九项check全部queued，mergeable=true而状态blocked。没有把可合并或排队当作CI成功。15:56的正常资源发现仍为Colab 0/3 ready（AUTH_KEYRING_LOCKED）、Kaggle 0/3 ready（HTTP_ERROR），没有分配或启动云科学任务；本地推进未被冒称解决认证。

当前开放的关键工作是：固定Emit下的真实生成动态收益、可校准且保持同目标联合语义的条件律、真实成本进入重新冻结的控制问题、向量风险接口和400状态执行接线、普通产品入口、独立未见数据与基础模型规模。每项新闭合均对应具体合同和完整结果，源码数量、单次小资格或累计计算秒数不能替代原目标。

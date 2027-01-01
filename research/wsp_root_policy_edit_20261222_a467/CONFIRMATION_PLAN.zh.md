# 未执行的新确认方案：1024个分层成对根

状态：尚未获取新熵或生成新确认世界。固定开发输入的本地、Colab与ROG资源资格已经启动并留存独立账本；它们不是确认样本。5个候选及E6/R3模型已经序列化冻结在CONFIRMATION_MODELS.json；不得在确认后更换模型、增加alpha或追加样本。正式执行还须冻结完整源码/协议并完成独立审核。

## 目标、样本单位与信息边界

目标是固定checkpoint条件下，原采样器IID/OOD各半的期望表现。两个域各512个根，共1024个独立128位seed驱动的提案；每个根同时评价全部模型和两种law。样本单位是根，不是DAG状态、路径、终点支付或两个law。重复物理signature仍保留，独立性来自独立seed提案；实际唯一signature数另行报告。

沿用恢复的原generate_schedules中6个choice调用及原PCG64、公开特征、law和Actor AST。每个公开世界包含长度6的duration/drive/reliability/read_price/read_delay数组及一个prior_distance。IID域duration为{.25,.5}，drive为{-1,0,1}，reliability为{.65,.85}，price为{.03,.12}，delay为{1,2}，latency=.025、repair=.03、failure=.08。OOD对应duration{.25,.75,1.5}、reliability{.55,.95}、price{.01,.18}、latency=.04、repair=.05、failure=.16，其余集合相同。prior_distance为{.125,.375,.75}，deadline=target=6，initial_budget=3。

名义Cartesian支持数为IID 36,691,771,392、OOD 417,942,208,512。固定4496条已暴露signature中分别2448/2048条落在两域，剔除后名义支持数36,691,768,944 / 417,942,206,464。实际推断目标是均匀128位seed经原PCG64提案函数推送、再条件于不在固定历史集的分布；不声称已证明每个物理Cartesian元素等概率。历史集只提供signature排重，不读取任何历史确认收益。

一次获取并耐久保存原131072字节熵带，4096个slot/域，取各域前512个未命中固定历史集的提案。历史集在抽样期间不加入同批新signature。若带耗尽、任一源/模型身份失配或任一根缺失，则本次确认不完整；不重抽或填满一个看起来有利的子集。所有1024公开世界先落盘，再生成全部两law图并封存全局manifest，之后才允许任何候选Actor forward。

## 比较对象与能力差别

七个神经网络对象为E6、R3、已冻结的4组直接编辑胜者和1组真实Adam胜者。主要直接对象为anchor_occupancy；其他直接组为预定次级消融。所有新候选保持E6的解析core、H48、Belief和4,324参数容量，只有147参数可编辑；R3是原历史参考，其core checkpoint不同。Adam为相同147支持、目标和半径的真实训练对照，不能替代此前全MLP BP结果。

另外评价C_own：在固定learned图上用完整解析DP得到的canonical期望收益最优策略，并在两law下复用该策略。独立law另计算C_independent最优值作为特权oracle上界。二者使用完整图/后验和按世界规划能力，不是同容量神经模型，也不称NDU风险目标的全局最优。所有候选相对E6/R3/C的根收益、负根比例、最差根及安全门失败完整保留。

## 效用、尾风险与NDU区域

R为真实Call/Put二元支付(+1/-1)减所有路径费用；STOP支付为负路径费用。定义loss L=-R，CVaR95是最差5%损失的平均，下降更好。每世界CVaR平均与等权混合世界支付分布的pooled CVaR分别报告；主风险指标为后者。

有限样本NDU比较定义为Delta J(gamma,c)=Delta mean(R)-gamma*Delta pooled CVaR95(L)-c*Delta mean(calls)，gamma,c非负。路径费用已计入R；额外调用价格c只作用于期望调用数，不被悄悄加入尾风险随机变量。报告直接-BP在两law下同时为正的完整系数半平面交集。仅表示这组冻结候选的比较，不等于未知生产价格下准入或全参数全局最优。

## 样本量的事前依据

使用原开发IID72/OOD72的成对方差，避免把177的不同混合比例当成确认分布。CONFIRMATION_DESIGN.json保存全部估计及代码。8个标量区间Bonferroni规划下，主-E6 own平均收益的512/1024半宽为.008340/.005898，independent为.008206/.005802；若真实效应为.01，规划功效分别约.707/.971与.725/.976。以.006均值半宽为规划精度需990/958根，故固定1024上限。

这是使用开发估计的正态规划，不是总体方差保证。开发集合曾用于选择，效果估计可能乐观。主-BP在同144根上的均值约-.001036/-.000895，1024规划半宽仍约.002317/.002233，不能承诺辨认这一级别的纯均值差异。风险与调用分量也可能无法确定NDU正区域；空区域/UNKNOWN是合法结果，不因结果继续加样。

## 八项预定推断与保守边界

八项为：两law的主直接-E6 mean差，以及两law各自的主直接-BP三维(mean、pooled CVaR95、calls)差。其他候选及R3/C为预定次级描述性比较，不把次级的最优观测结果升级为主结论。

计划采用20,000次固定seed的world成对、IID/OOD分层bootstrap；两law和全部模型共享同一次根重采样。每次必须从重采样的完整条件支付PMF重新混合并计算pooled CVaR，不能仅重采样每世界CVaR或固定开发eta代理。seed固定为202612220901，分块处理，记录次数与实际成本。八项标量区间按Bonferroni .05家族水平给出；同时可显示两law各三维相关性，但任何更窄的共同区域须在运行前另行冻结其构造，不能事后挑选区间方法。

主要系数区域使用八项区间的矩形：L_mean-gamma*U_risk-c*U_calls>0，并取两law交集。它可能为空。bootstrap覆盖依赖大样本/重采样条件，是近似推断；原子分位点切换与Monte Carlo分位误差要报告，不能称严格有限样本95%证明。

尾概率为.003125，20,000次重采样每侧期望62.5个order statistics。另对16个端点给联合99%的条件Monte Carlo分位带：下尾使用1-based ranks37至92，上尾19909至19964，来自Binomial(20000,.003125)尾部，不以正态近似替代。本次NDU矩形采用这些带的外端点；同时报告原percentile区间。95%是bootstrap目标家族水平，99%是另一个条件Monte Carlo陈述，两者不能混写成有限样本95%保证。保存重采样int32 little-endian索引流的SHA、NumPy版本、PCG64 seed和格式，不必保存81.92MB原始索引文件。

另给独立根有界Hoeffding区间：R在保守[-3,1]内，成对收益差范围[-4,4]；含终点calls在[1,7]，差范围[-6,6]。范围由BOUNDS_AND_PREFIX.zh.md的原AST费用/最多6次Continuation证明，不从样本极值猜测。均值使用逐根Fraction的10^-18外包，半径以log(320)<6与整数开方向外包住w*sqrt(3/n)，再按八项家族报告。CVaR差的无条件保守范围为[-4,4]，可能无信息。严格有界结果与bootstrap近似结果分列；没有前者正下界就不声称有限样本保证的总体收益提升。

## 资源资格、批次和失败边界

先尝试HeptaRuntime Colab/Kaggle。材料ZIP实际1,454,571字节，开发资格包778,517字节，均通过身份及8MiB输入检查；包含冻结E6/R3/5候选、原源码闭包264700字节、known4496、协议和评价器。tomas原Colab请求已正常plan/allocate/bind，但run仍RECONCILIATION_REQUIRED，不能称云科学资格通过。Kaggle三账号当前HTTP_ERROR。原请求仅原身份inspect/collect及正式恢复；不换key重放unknown。

事前资格族为固定开发largest32中的8/16/32根，门为CPU<=36、wall<=48、RSS<=768MiB、结果<=3MiB且两阶段完整身份通过。本地16通过；32评价42.706953 CPU秒而被余量门拒绝。因此冻结16根批次，不能依据确认结果升降批或替换世界。

独立HeptaRuntime ROG单核资格使用Python3.14.4、NumPy2.3.5，同一固定16开发包：图生成2.257819 CPU/2.253227 wall秒，完整七模型评价4.569851 CPU/4.578139 wall秒，12,774状态、89,418 original Actor.predict、32 C最优DP及225完整精确PMF，与本地所有动作/根PMF逐字一致。最初ROG generation launch_unknown已经官方retire_unobserved施加未来fence；其历史执行与成本仍unknown，明确保留。成功generation是登记的新资格epoch，未重放原请求。

正式确认采用一个受HeptaRuntime管理的ROG协调器，顺序启动64个生成child，封存全部1024图的hash屏障，再启动64个评价child及一个统计child。每个child单核、CPU软45/硬46秒、wall60秒、AS1GiB、文件4MiB；逻辑批次输入<=8MiB。批次结果和账本独占创建并fsync。任何缺失、非零退出或超预算均终止本epoch，不重试、补样、换候选或挑子集；管理连接中断只查询原durable job。协调器避免128次SSH逐任务控制面开销，未增加全局预算。

ROG固定16资格的生成+完整评价合计6.827670 CPU秒，简单乘64约437CPU秒；这只是基于较大状态开发夹具的预算参考，不保证新世界代价或覆盖控制面/统计。开发144的20,000重采样实现实际约1.16CPU秒，80,000次混合PMF尾部重算，并以Fraction核验点估计与首个重采样；最大观察误差2.92e-16，不把有限检查称作通用浮点误差证明。正式计算核心还通过均衡开发16的完整coordinator流程：7.100845 aggregate CPU / 7.146288 wall秒，生成、评价与统计三个child全部完成，0新世界/熵/参数更新。

预计全部新图约36.8MiB，新的确认阶段设64MiB写入前总文件字节准入检查；它不是操作系统目录quota。单文件另有4MiB RLIMIT_FSIZE。不修改已经冻结的开发32MiB准入检查。全局CPU预算3600秒、wall预算7200秒，分阶段/任务实测记账，失败留完整凭据。确认预算用于有意义的推断，不延时凑20小时。原生hia、路由生产接入和成本/风险owner binding由其他线独立验收；本方案不把研究验证当作生产部署。

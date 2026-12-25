# 第一开发世界的完整 global-eta 解析策略实验

这是 full-horizon v3 全12例验收后的新阶段。只使用原第一开发世界、E6学习到的核、原初始 prior，以及原完整费用增广396节点和437边。没有新世界、Actor前向、训练梯度、checkpoint更新或留出数据读取。新256、外部fresh512和fresh2 512均不用于选择。

## 完整概率闭包与原状态机

沿原 joint_task 的完整 state+fee 身份构建控制图，从root0真实prior传播一次33维归一化belief。每条边由同一exact row-normalized checkpoint核和原branch emission得到；零概率分支保留零质量语义。任意路径合并到同一完整节点时，其33维posterior必须严格相等，否则实验拒绝这一Markov闭包。相同tick和完整posterior可缓存预测，不按scalar p合并。

节点保存终止deadline正类概率和全部合法动作的条件分支概率。新的标量Bellman使用该完整概率闭包，避免每个η重复矩阵传播。参考核是原F64参数字的精确有理行归一化；没有宣称它与旧F64数值路径逐字同law。

## 全阈值目标及确定性规则

固定gamma=1/4、alpha=19/20、hinge multiplier=5、含终止调用cost=1/100。终止收益为STOP的−f以及Call/Put的±1−f。原图92种fee产生276个精确且不同的loss端点η，按Fraction严格升序全部计算。对每个η，Bellman最大化 E[R−5 max(−R−η,0)−cN]，然后减gamma*η。每个节点固定0至5严格大于tie规则，阈值之间同值选择最小η。

对任意固定策略，其CVaR变分式在终局loss原子取得最小值。因此J等于这些η中最大支持目标；有限集合中policy与η的最大化可以交换。这证明完成全部276个精确定价后的最大值是该单世界、原可观察状态图、任意合法策略的无约束J最优值。若有η未完成，只能保留部分搜索下界，不能宣告全局最优。

在新扫描前，旧η=84307385024375687/72057594037927936必须复现v3 root0历史prior的全部5个动作Fraction哈希、Q48端点和原严格action。扫描结果全部持久化后才选择；最终策略枚举完整root联合(reward,inclusive calls) PMF，直接重算mean、CVaR、calls、J并与全η最大值精确相等。

## 预先固定对照、评价与预算

四策略为原E6保存的396动作、原固定η解析teacher、全η解析teacher、全STOP。E6动作绑定旧已验证原Actor输出、同396个fee keys及同世界SHA，不再调用Actor。每个策略都保留完整动作向量和SHA，不能只导出有利动作。

四策略先全部冻结，再读取原world内的independent conditional law。secondary采用已保存F64条件概率的逐行精确归一化和旧terminal posterior字，不重新推算hidden independent core，也不将它称为同一个精确learned核。策略只由learned law设计，independent仅评价。这一边界不受旧世界已经曝光影响。

当前验收是mean不降、CVaR不升、calls不增以及J严格提高，即三硬预算加一个NDU接受门。对每law单独相对E6判断；无约束J最优并不保证满足三硬预算。本实验不声称三预算占用LP已解，也不将单世界结果推广到177世界pooled质量或部署提升。

scalar_oracle支持已明确单位的非负拉格朗日价格：mean权重1+u、hinge权重(gamma+v)/(1−alpha)、call权重c+w。可选资源成本z*k仅是未来接口，本轮固定z=0，不虚构生产价格。生产计算价格仍unknown。

## 持久化、限额与失败

唯一新request为wsp25-7b12-global-eta-real-v1。原private CPU600 profile保持不变；内部单核CPU soft500/hard520秒、wall540秒、AS2GiB、每文件4MiB，不安装依赖。NumPy仅允许已资格的2.3.5或2.4.6。每个新阶段前保存intent和未知工作上界；每个η完成后按固定两片写出精确eta/score、完整策略和累计计数。失败保留已写部分及未完成范围，不能以provider成功替代science completed。

固定18个科学工件，另由router自动加入两份attestation。闭包最多833个标量，固定4片每片209行；eta固定2片每片138行；8份PMF各至多54原子；另4个JSON各限1MiB。所有Fraction出口的num/den均限65536bits，fee/eta/reward限128bits。PMF用一个公分母和逐原子正整数权重表示，公分母亦限65536bits。

科学文件上界26,059,236字节；另预留2×64KiB attestations和2×8MiB日志，总42,967,524字节，小于64MiB收取界。单文件最大3,426,157字节，小于4MiB。任何实际编码越界立即失败，不删原子、阈值或控制节点以凑限额。源核内原Compiler的Fraction守卫和共同分母守卫继承；标量DP内部没有逐临时对象监测，不将出口限界误称全部中间对象均测得限界。

公开源码、合同、全输入hash、完整计数、聚合结果；原世界、模型、条件概率、全部策略和PMF只留授权私有证据。

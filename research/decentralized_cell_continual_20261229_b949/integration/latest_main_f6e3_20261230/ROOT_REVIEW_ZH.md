# main f6e3c95 增量审计与有限belief源冻结

基底31c959d1f5e25e6bd8399aba1e321dad7fbd489d；目标f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc。29提交、60个added研究文件。60原件完整取得，按原Git blob保存。生产代码和依赖锁不在本次main差量。

## 四份数学正文

1. PHYSICAL_KERNEL_TRANSFER_V1：物理核与预测核不同；旧轨迹不识别新核零覆盖分支。条件TV迁移需正事件质量，联合误差小不推出稀有条件误差小。已知密度比、结构耦合与估计权重的风险分开；自归一化权重不补齐覆盖。
2. ENCODER_HCSN_VALUE_TRANSFER_V1：受控lumpability/共轭须保留动作、费用、时钟、终值和联合核；参数距离小不控制不连续分区后TV。值域、βM≤1、ρ>λ成立后，child误差、核TV与费用误差可递归传播。严格净收益仍须新值下界高于旧值上界并计全部成本。
3. BELIEF_MASS_ADJOINT_V2：qv(m/q)消去显式1/q形式，不自动解决联合极限。移动窄峰反例说明逐点连续不足，m与参数共同变化需联合连续或统一Lipschitz控制。原点方向导数一般非线性，adjoint仍需完整链式关系。
4. CTMC_UNIFORMIZATION_TRANSFER_V1：合法有限生成元、冻结率和固定时间下，保留Poisson尾质量给合法随机核/TV界。导数尾P(N≥J)与核尾P(N≥J+1)不同。Q=0不代表方向D导数为零；虚拟自环不增加物理决策。公式没有识别实际HCSN物理核。

以上为固定公式和前提的手工复核，无自然覆盖率或HCSN参数实测。

## 活动源码

逐段读取V2 freezer、10件qualification Python、3件原core Python，共14件，以及协议/合同。core以Fraction先验全部动作核行归一再算联合质量；零支持实际观察不推进状态。typed记录保持bool/float/list区别。独立参考用整数公共分母/gcd，不导入core/Fraction，另与手工答案比较。

全部输入先fsync，全部候选输出先封存，再执行8参考；P07只一次update。V2保留首个异常、在最终保存前后检查持久deadline，要求exit0和终态门同时成立。外层资源与实际收费仍需具体运输，不以Python计数代替。

## 真正执行的metadata

既有ROOT_QUALIFICATION_DELTA_REVIEW_V2明确允许metadata阶段。根恢复并核43原件、354947字节，原freezer实际运行一次：Python3.12.16、-I -B、exit0、0.5142576119999376秒、stderr0。实际25件AST（含历史）、43件源身份、相对导入/导出和唯一core.update调用点通过。五组行数336/290/359/394/374通过原门。

四个原输出已逐件回读，SOURCE_FREEZE_V2 SHA为2b1a24363ef39d49be046b4e9a3e0388d740b3a8e0aa361f1109e16d32bce201。candidate imports/fixture constructions/update/integer reference/scientific runs均0。旧DRAFT、V1 BLOCKED、缺两件旧metadata记录均保持原字节；新输出记录新事实。

freezer只验证review身份/对象形式，不授权科学。具体transport/environment/literal allowlist/RUN及原Runtime-only唯一科学路径仍待完成。本次关闭原件落地、AST/导入和portable freeze三个源码准备阻塞；未将其写成28/28、自然校准、真实encoder或权重训练完成。

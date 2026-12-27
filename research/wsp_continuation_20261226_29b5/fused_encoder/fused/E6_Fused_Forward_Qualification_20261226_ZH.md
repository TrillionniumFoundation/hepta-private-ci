# 共享表示、原形状输出头：真实 E6 资格与成本

日期：2026-12-26。结论：在固定的8个已见世界、全部70个可见状态上，E6/Direct/Adam三种完整预测与独立原NumpyPolicy逐字相同。相同三模型输出工作量下，编码器及表示重算由三次降为一次；本次ROG测得计算CPU从1.727278341秒降为.737657504秒，2.3416倍、减少57.29%。这是观察到的工程节省，不是新质量留出结论，也不是整个FOSD系统端到端加速比。

## 实现

fused_forward.py保留原始表示、85维输入到48维tanh隐藏层，以及三个独立的4×48 F64 matvec+bias。没有用affine delta替代真实head，没有将三头堆成12×48 GEMM，没有跨调用缓存结果。三个输出各自保持q、belief、mass、bank、logit完整字段及独立列表。

入口校验同一原Policy类、renewal家族、所有非前三head行/bias的工件内容相同、encoder和belief行存储字相同、数组只读。实际资格另绑定完整原Actor源码、checkpoint身份、数值控制及输入不变。输出阶段每个head仍计算其原sigmoid/terminal scores；无需假设这些数值近似相同。

helper SHA：6309a6424812cb69ba012d930eb7c7ddbe3ceb6e35ec017cfcb7f980eb816d12，2509字节。
runner SHA：7ee17a44d5c0cbc4f6efac173e97ee062f4790604b1815f671fd3eadffd20397，13553字节。

## 固定数据和比较

使用第三轮保留states相对文件路径字典序前8个：iid/0000至iid/0007。读取其全部70状态与对应public proposals，没有读独立truth表、旧PMF数值或熵内容。没有按效果筛状态，没有新世界、PMF或权重更新；此任务不把单向锥9词新候选混入原三模型。

先执行一遍每方法的功能比较，再各两遍warmup；计时块固定full/fused/fused/full，每块128遍完整70状态，合计每方法256遍。每方法每状态都输出同样的E6/Direct/Adam三模型，不跨调用缓存结果。计时同时排除完整字节比较，验证时间单列。

原完整predict未改；本轮原class源码中的两个无条件matmul分别是encoder和head。full encoder次数由实际成功predict返回与这段固定源码绑定；没有把它冒称为硬件BLAS入口跟踪。

| 固定计时工作量 | 三次原完整forward | 一次共享表示+三个原head |
|---|---:|---:|
| 状态组 |17,920|17,920|
| 完整模型预测 |53,760|53,760|
| 表示/encoder计算 |53,760|17,920|
| 4×48 head计算 |53,760|53,760|
| 计算CPU |1.727278341s|.737657504s|
| 计算wall |1.727884482s|.737788823s|
| 另列输出验证CPU |.694756150s|.613460180s|
| 每三模型状态组CPU |96.3883μs|41.1639μs|

两个full块CPU分别.870349457/.856928884秒，两个fused块.366335406/.371322098秒；并非挑最快的一次。两端计时均包含各自计数与输出构造的实际Python开销，不作事后扣除。

完整资格加warmup/计时总计：原完整predict54,390次，共享表示18,130组、54,390份fused输出；功能比较210个模型状态对；总108,570次完整输出比较，0字差。每次比较53个F64存储字（其中3个q重复，因此50个独立值）。后续大量重复是同70状态，不能称108,570个独立样本。所有块输出摘要相同。

## 环境与成本

ROG Python3.14.4、NumPy2.3.5；六类线程环境变量固定1。ReadOnlyFenv前后控制一致；threadpoolctl在该环境不可用，所以未声称独立枚举了底层线程池。

完整子进程CPU4.063671秒，user4.047637、system.016034，wall4.100908211秒，最大RSS44,804KiB；包含import、功能资格、warmup、计时及字节比较。内部CPU4.018411619秒。没有调用新GPU资源。

RESULT.public.json：8473字节，SHA6aa0150c6d2265f5510f0fa9ce6bdceb5bc114f88df1aee2c2bcf34fe155afc3。
PROTOCOL.public.json：5707字节，SHA40806a0624312d15463d765e6ffe30c5c7322e04dafbe49b5be905c9b3a6b2d6。
FUSED_PROCESS_COST.private.json：280字节，SHA8cb776ef3bf3122f9cf42536b45874bfdf0ba41c3012c50daefee5033e013216。
私有逐状态原/full输出已保存在WORD_OBSERVATIONS.private.json.gz；未放入公共包。

## 能支持及不能支持的结论

此资格为WSP的多候选评估消除了可重复的表示工作，并在当前原NumpyPolicy/F64环境保留逐字输出。基于三个模型共同表示和同形状head的代码路径可以作为下一步在线整合基础。

尚未证明任意BLAS、硬件、输入和布局都逐字相同，也未测量完整FOSD守卫接入后的端到端成本。当前predict_all接口总是输出三模型；在线父先行逻辑在父terminal时原本跳过候选，接入时需要保留这一行为，不能机械把本组三输出比值套用到每条在线策略。

这次不新增质量声明，不改变第三轮42个总体统计门失败的记录，也不把辅助计算节省自动等同于完整NDU目标已优化。

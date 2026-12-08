# exact learner 扩展：六项机制检查通过

按 TEST-ALLOCATION-v1 固定的源码执行一次六项 unittest，全部PASS，完整stdout/stderr在TEST-RESULT-v1。一个实际测试process CPU 0.147005 s，外层记录process CPU 0.00127355 s，完整等待wall 0.148976881 s。测试内标注的0.080 s仅为 unittest tests区间，不代替启动/导入成本。未重新执行旧14/23工具、未申请新cohort、未调用神经forward；独立科学N为0。

测试读取了已封存的完整原ARTIFACT-14和14个原public body。新增两窗口后probe支持4、stage支持2、总支持6；已识别token仍4、兼容mapping仍24。完整source bytes与原checkpoint一致，旧checkpoint没有被原地改写。JSON往返恢复重新推导整个v3状态，并验证返回窗口副本不共享传入state的可变列表。

明确标记的测试反例验证：同版本有效格式的矛盾观测被保留且使假说集合为空，空状态恢复仍为INCONSISTENT_UNKNOWN；不同context/revision的token解释隔离；同context ID被改revision拒绝；summary被改、窗口缺原body、append静默删旧source/window拒绝；相同source ID的不同原字节保留为冲突，不能贡献stage信用；不正确窗口保留诊断但不缩集合。反例不是新环境输出。

这是既有精确learner的派生规则扩展和进程内机制验证；实际新独立child冷恢复、native当前Memory借用、Artifact采用与下一任务使用仍待下一阶段接线。本阶段没有将新增事实数称作映射收益或Hepta体系收益。原七文件public源码逐SHA与原Artifact identity核对，全部保持原字节。

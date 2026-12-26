# 固定softmax decoder：追加验证协议

本轮在阶段1双面板冻结后独立进行，不改变任何原linear/minimax结论。新decoder固定T=1；编辑前和编辑后的头都使用同一温度。没有query校准、温度搜索或选头。

先核查定理与机器实现，再恢复全部27组×两种保护×六种区间×两种编辑器，共648个既定head。输入缓存固定SHA 11d2881fcade00b5e11876a920f1fb42d50bcf9d67d733d549ee20dc8a06f052。恢复过程沿用主面板的严格编辑tol=1e-8/inner_tol=1e-11与target-only tol=1e-10、原两个预算和ridge=.25；查询准确率逐条必须重现冻结主记录。原更新缺少全量权重存档，因此重建成本全计，头另存私有缓存供以后复用。

decoder仅取得logits。query标签只用于编辑和decoder计算完成后的NLL/Brier/hits；不进入任何更新、概率计算或选择。报告每个既定条件的before、target-only、strict三类head的query与原跨域保留NLL/Brier/正确数。标签相关计算与编辑函数分离。另核查实际support概率、所有query概率、概率argmax舍入差异，以及prior锚的logits/概率漂移；无保护条件也如实保留漂移。

分类决策保留原logits argmax；概率数组自身argmax的FP差异作为独立诊断。概率行和绝对容差1e-12，保护概率误差与原logits漂移及FP舍入分别报告。所有质量升降和失败均保存。

完整运行固定CPU4、BLAS与Torch各1线程。成本分为旧head恢复、decoder、标签指标、准备/因子及完整墙钟；不把缓存或本轮额外恢复成本藏掉。该验证没有新训练或模型选择，不能称新的算法、NLL必然改善、全局NDU收益、BP替代或生产采用。27组query仍重叠，统计为重复曝光。

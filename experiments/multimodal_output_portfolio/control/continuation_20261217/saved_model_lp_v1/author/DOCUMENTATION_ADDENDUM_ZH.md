# 两处文字限定（不改源码、INPUT 或 PROCESS）

对应 author DELIVERY 21ca73fc31338e259d2e519990c8b0cf0f16b7eb。旧文件保留；本附录接受独立 peer 的两点精化。

1. THEORY 第3节对旧 γ 的简称应准确读作
   γ_old=ceil_pow2(max(tbar0,max|A|))，零情形取1。
   新 γ_LP=ceil_pow2(tbar0) 的定义和所有源码不变。此前“max(原t0,最大A元素)”不是旧源的逐字公式。

2. RECEPTION 的“无候选时保留旧primal upper和零weakdual”不能当作所有无候选出口的固定断言。源码的 dual_available 独立于 candidate eligibility：如仍有完整有限 marginal 且选项准入通过，可构成非零的合法弱对偶，即便该次结果没有可导出的候选。缺少合格 marginal 时才采用全零权重。接收器必须按真实谓词、完整原件和精确公式重建，不能由“无候选”直接强填零 dual。

两项均为文档范围修正；没有新数值、没有改变96行、48方向、预算或候选选择，没有执行程序。

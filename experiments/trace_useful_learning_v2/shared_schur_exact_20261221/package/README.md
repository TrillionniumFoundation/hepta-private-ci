# Shared-Schur 精确复用证据

唯一科学事件exit0：4个21维公共分解、12个RHS，恢复原四Cell全部16面的完整有理与binary64结果；选面仍3/3/2/3。0新native/目标/特征/旧大面重拟合。

首先读RESULTS_20261221_ZH.md，包含实际完成度、原字核验、工作计数、成本及范围。
- 原freeze07971b2f42d11441295924a54aaab42c561ac5bde13724b52091e8781d0e22c1。
- 科学job1a29e295a70-d253-afb9，exit0，21287/21287检查。
- 独立只读job1a29e2caba1-d253-b00a，exit0，429/429检查，122输出/6495463B。
- 原输入包manifest8a44f2651088dad16db47c81368fb810fc4c12898d7c5e0941eb5e6ba106d581不改。
- CPU1.684292132s/wall1.8256205648649484s，不从单次旧/新计时宣称稳定速度比或BP优势。
- 原96-forward不重跑；数据为既有曝光设计及任务，不是新独立验证。
- 未触发失败元数据边界在主报告§4明确；冻结v1原字保留。

frozen-candidate包含完整源/输入/runtime/真实输出；execution目录已存在，launcher按合同拒绝重复执行。只读解析归档不执行代码。online-theory是数学推导及独审，不是已实现在线训练。

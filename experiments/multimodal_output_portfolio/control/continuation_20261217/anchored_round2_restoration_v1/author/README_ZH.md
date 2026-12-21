# 第二个 anchored 恢复轮（只静态准备）

新锚是独立接收的上一轮half/index1，checkpoint d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b。原theta0仍677d…，原96κ不变；17项仍未通过，thetaF=null。

本轮只做一次fresh48 VJP、完整2304收缩、同一LP和三λ真实端点。没有旧梯度/Gram复用，没有eval或目标双臂，没有自动续轮。三新源仅更新具体锚、真实接收schema/index/来源与历史比较；norm/LP/forward/codec核心数值算法和全部资源限制保持。

INPUT已具体绑定完整normal RESULT/PARAMETERS/RATIONAL/STRUCTURE；ROOT正式接收42e44bf0795ce7676421c8d5e733faa2bffb031a。15件stage是14源码加INPUT，共437279B。三新源码158478B可从Git逐字运输，11旧源码253082B按INPUT.origin_path完整复制；所有数据直接只读既有路径，避免不必要复制约20MB。ROOT_STAGE为另行审阅的metadata，不执行科学。

只有ROOT可按PROCESS唯一request执行。源码/合同在本作者侧0执行/AST/import/H/ref。所有阴性、partial、未知和失败前缀保留；正常exit0仅说明完整固定菜单，不等于可行thetaF。

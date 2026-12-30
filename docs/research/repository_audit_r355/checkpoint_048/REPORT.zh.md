# 固定85f审计 checkpoint048

新增全文B4调度器1337行及B5日志恢复模型1493行，包含19项原测试正文；测试均未运行。当前438新全文＋385精确继承＝823/29670，hepta/src 575/917，余342。

B4五维整数预留、完整回滚和过期/围栏拒绝均有具体实现；B5也有真实的状态重建逻辑。但B4完全在内存中，B5的fsync witness由模型自行写入常量，adapter_calls只是计数，均未产生物理持久化或外部执行证据。

逐件notes列出后继移植前需处理的具体边界：B4队列清空后subject_order重复累积、rebind后的旧hold缺少模型内释放入口；B5 replay若干分支与live API的前驱/attempt约束不一致，以及未设全量解析帽。它们按local qualification模型缺口记录，不冒称已部署事故，不作密码学弱点研究。

原合同、来源GET、完整notes、累计ledger与V4组装器均封存。0H/编译/测试/模型/普通ref。

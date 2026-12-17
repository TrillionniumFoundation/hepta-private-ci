# 上游当前实现与实际 CI 的范围复核

观测时间：2026-12-17 23:00–23:12 UTC（纽约18:00–18:12）。这是先前全树清点/关键域源码审阅的增量复核，不把全部12586文件的清点称为逐行验证。

| 仓库 | 本次固定 main | 实际观测 |
| --- | --- | --- |
| hepta-private-ci | 67a1b2ad50ae25c87a956fc859de7487fde573db | 已审关键控制/多模态源与当前PR分支；本次无新main差异 |
| Hepta | 189e32e281e98b6de471a3b02a2bea3e0d7e300c | 相比dc7c2d68440cc030426054e19665b6f20a85290a只有selected proof workflow branch过滤改为main，未改变本研究冻结的实现源 |
| hepta-runtime | 2df89bbe46897e5de35e67a1c95d46047f260afc | audited run50156245395/job154666833543实际success，绑定Hepta21328c9acefd6edc105cf92106026b15758ca11c |

## Runtime实际通过内容

从原完整job log读取：108个source/import/receipt控制通过；source-only cold 11/11（原180秒+3秒清理合同）；language1330/1330；Typed installed pipeline3项与Agent/worker3项；native integration的117个列示检查全部true。完整原log及原native summary行附存。本次只读取日志和原job steps，没有独立下载Runtime上传ZIP或据此补造每个原receipt。

这些证据覆盖绑定的Hepta21328c9+Runtime2df组合：实际stdio MCP、SSH worker、对象、native lease、adopt/replay/rollback、部分typed/Core/ARM64目标合同。hosted ARM64目标对象/证明不能写成Mac/Android原机执行；本研究170op选择器没有因此自动获得Runtime共享worker准入。

当前源码默认catalog已为12工具并含hia_slot_status，旧C703族11工具保留。会话工具表未暴露hia_slot_status，源码合入与当前部署仍分别记账。v5模块化编译器、跨模块ABI与工作区开发有源码进展，但完整产品模块冷启动、全部后端自举、F64超越函数/tensor/GPU训练未由本次日志闭合。

## Hepta选定证明的实际范围

run50167588185/job154706837384实际success。29个source controls和7个原件拒绝检查通过；固定x+y原规格与两个实际Core变异拒绝保留；named translation每正向28定理、model bridge每正向96定理的原结果通过。

root从原job日志重组4646849字节帧载荷，逐块offset与全SHA一致，解析出96件原文件共3472881字节，所有bytes/SHA及重算Git身份一致，missing=[]。本目录永久附存三个完整qualification、实际targets、process records、安装与commit原件，共16件；全部96件的hash清单另附。其余原文件已在本次读取核验但未重复放进此目录。

这套新证明仍是两个u32输入、literal/wrapping add/sub/return的选定Lean语义和翻译/模型连接。它不包含本研究u64 multiply、stable sort、compare/select、173op rational selector，更不证明ELF/ISA/ABI/加载镜像、循环、多借用、浮点或tensor。原报告明确native performed=false。故不能借此放宽既有64操作机器证明profile。

## 对输出portfolio目标的影响

HIA已经可承担小型预算/选择/准入核心的原生实现；本研究原生比较另有独立run与固定oracle。训练端仍需要真实encoder/生成器、外部质量、联合law和可验证的action-value producer。把上述CI成功写成自然全模态模型的训练收益或全局最优没有依据。

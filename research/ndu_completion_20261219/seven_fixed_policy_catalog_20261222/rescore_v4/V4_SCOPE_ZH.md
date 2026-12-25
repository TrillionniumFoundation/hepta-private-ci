# source_v4：实际 1887 文件边界的有限后继

## 已闭合失败与本次目标

原 source_v3 / run_v1 保留。Root 实际 H 1a2ad604d8e-d253-269ef（digest df3a449b7aeb3cb76b317894b4f090baac0d7c886804ffd400585ac5f268a847）exit1，complete/durable/terminal 与双 EOF 成立。完整 RESULT 为 840467 B / 370684cbe27caf4723fa4379bad1515c419afcab2ca81f88acf89713f9a02236，immutable blob 4eb2de61444ca06c90e88f45ddb44bf1c91cacf0，正常 ref 25ac45bff9b8135134f9339b3612cdd681df75d0。

完整原文显示：9个布局/模块例全部通过；18件preflight完成；首次loaded快照含1977模块、1858 file records、1853去重module文件、61映射文件、18显式preflight，联合1887。原 FILE_CAP=1280 拒绝后该快照 files 仍空、complete=false；七端点 attempted/completed 都为空，训练/逆向/RNG/root-log和评分部分账均为零。未发生新的数值结果。

本次完整原件已再读并核SHA；ACTUAL_FAILURE_V3.json提取只含安全计数、原错误和pin，不改写原文的大整数纳秒。对历史1064 file-backed模块名逐项比较，当前新增419个sympy、318个torch、51个mpmath文件名，以及其余明确模块名；这解释旧1055文件规模不能代表此调用集合，不把它推成安装者/系统变更的因果结论。

## 最小改动

1. rescore_runtime.py：FILE_CAP2048，CALL_CAP16384，OPEN_CAP4100，最多8个原Reader分片；每片512 file opens不变。MODULE_CAP4096、MAP_CAP1MiB、单文件512MiB、全runtime预约2GiB不变。
2. before成功末端增17行完整after预约，在评分前拒绝不足预算。原after所有真实读取、metadata/SHA/模块/maps首末相等门保持。
3. run_rescore.py只改source_v4、run_v4、revision4以及RESULT单件6MiB；其他单件4MiB、总写8MiB、64KiB失败余量与原readback均不变。
4. 新AUTH_v4与source4幂等键；RESCORE_PLAN/freeze/MF/map/request精确相接。其余20运行payload原字节，25科学输入/119批与9例未改。

两Python合计7 hunks、27增7删；RUNTIME_V4_DELTA.patch与ENTRY_V4_DELTA.patch可从原v3精确双向重构。没有不变库重写，也没有额外模型/探针/资格框架。

## 文件与调用预算证明

令每个成功快照的联合文件数为N≤2048，preflight文件数K=18且显式包含于该联合。preflight K次与before其余N−K次合为N；after再完整N次。因此文件打开最多4096，另四maps，总4100；8×512个原Reader槽恰覆盖。实际v3 N=1887，对应3774 file opens、总3778，留下161个联合文件余量；新枚举超2048仍拒绝，不能删除记录过门。

保留原每文件预算函数：
- bytes(b)=b+min(2^20,b+1)+1；
- calls(b)=ceil(b/2^20)+2。

若全流程预约字节≤2GiB、文件读取次数R≤4096，则计划调用数≤floor(Σb/2^20)+3R+4≤2048+12288+4=14340<16384。任何单512-file分片的同型界≤2048+1536=3584<旧Reader8192。原Reader每实例1024 opens/8192 calls/2GiB源和门完全不动；共享ReaderBook在实际open/read前预扣，异常短读仍同时受原局部门和全局16384/2GiB门，计划界不代替实际计量。

before完全读取后取得真实pin.bytes。新增预算用**当前已预约账**加每个文件的上述两个原式，加剩余2×(MAP_CAP+1)字节、2 calls、N+2 opens；保存complete_after_reservation，然后同时核字节/调用/open/分片容量。不能只加Σb，不能将这份前瞻字段算已付费用。若实际全集不能容纳2GiB，两轮无法认证，必须在任何模型评分前拒绝。后续文件变动/短读仍由原实际前置门和最后完整相等门拒绝。

## 输出边界及未决事实

两个完整快照都保留全部module与文件身份；原失败仅一个未哈希snapshot的module表已约0.60MB，补全双份1887文件身份及119批工作账会增加RESULT。故仅RESULT上限由4MiB改为6MiB；总写仍8MiB，不删除证据、不把超帽写入后再通过。named读仍192次/32MiB，每次exact bytes+1预扣，单件16MiB可覆盖新RESULT；正常130次读的结构不变。后继消费者必须显式锁新RESULT界，不把旧4MiB工具沿用后称可用。

原失败没有1887个完整文件size之和，本文不捏造它，也不声称v4将来一定通过。第一次完整快照与after预算门是本轮实际可执行的容量认证。时间H300/工作240/收尾280秒，内存2GiB/CPU200，七列7546context/119batches/4877975872线性MAC/2414720叶exp/262699248metric ticks都不变；0训练、0AD、0选择。

作者只进行原文阅读、JSON/整数预算与literal差分、immutable blob写入/全文回读；未运行Python、AST、模型、H、宿主写入或Git ref。v4实际身份与结果保持null。所有旧失败保留，Root审核后独占一次新请求。

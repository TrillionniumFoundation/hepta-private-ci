# HIA Q16 固定 64 词：V2 准备包

本包为待审、未派发的独立正常实验。V1 的真实 E_HIA_BUDGET 失败和59件原证据保留在已发布 commit a46b331a28f2a36e59de23737007b7a6052767a1；原交付树 a382f909cdc0c0bc352f8d3f936f76cfa30be880 不变。

## 可执行对象与顺序

RUN_NATIVE64_V2.js 定义唯一协调入口 runQ16Native64V2(rt)，没有顶层调用。REQUEST_SEQUENCE_V2.json 是固定六请求模板。执行者须先完整核 SOURCE_FREEZE_V2.json、两份 JavaScript 及六份数据的原字节，完成审阅后才构造函数并调用一次。rt.files 的六个键是 Core、workload、literal oracle、objective、cost policy 和 REQUEST_SEQUENCE_V2.json；rt.tools/load/store/notify 使用正常 functions 环境。协调函数不能通过清空 q16_native64_v2_actual_state 重启。

context 创建后只连续执行必要正常链：context、candidate、core verify、emit、encoding verify、evaluate，以及三个必要小 JSON 的身份读回。所有 accepted/unknown 只沿原 key/完整参数或原 host/job 观察。工具连接不稳定时保持未派发，不能先开300秒 context 再整理源码。

CHECK_RETAINED_V2.js 是另一纯 JSON 验收函数，不参与 context 内计算。主链终态后才把完整已收原件交给它；它不执行 Core、VM 或 native。完整收取按协议16MiB/512页/64件上限人工驱动，主协调函数只实现 critical-read 子集，不声称已实现一个独立通用归档服务。超限保留未收 ref，不重跑。

## 科学边界

仍使用原42 source op、2函数、1 export、固定64词。四个原 artifact 复用；同一实际 shared artifact 同时作为 baseline/candidate。预算仍300秒总wall、10秒native、256MiB，计划128 VM与128 native入口调用，无warmup，0模型/0adopt。有限观察及同实现encoding重导出不升级为全输入机器语义证明，也不比较优化加速。

本包只进行了 JavaScript 语法编译和元数据/字节身份核对，未调用两个函数、H、Core或native。所有 source/result 的 branch/ref 发布由 Root 处理。现阶段剩余条件是 Root/独立peer静态准入、正常服务连接和一次执行的实际终态；不预报成功。

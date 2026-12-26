# Joint 一轮训练：跨文件执行契约与记录容量静审

审查对象是不可变 packet `6cf915bfae1b11905febb8907138763e649f71d9`，science manifest `53bc2826bb9ed8f0eb13dd98e74acb7ce85742f6aebacc190cdf593186944141`，executor manifest `194b123bad6d22fc4ddd85dd02d7d15e71e11f41ff12471d882b2a73cfa31ab2`。本审查读取原文并计算源清单及有限调用数，没有导入任务模块、重跑 AST、恢复 C、读取 bank、运行模型或改变 Git ref。审查者也是本候选实现作者，因此这份是完整自审补充，不替代 ndu_theory 的独立数学审查。

## 结论与范围

所读固定候选未发现 schema、源身份或正常成功路径的 capture 数量阻断。65,536 上限足以容纳本固定正常路径：Phase I 至多 52,667，Phase II 至多 52,827，至少剩余 12,709。此结论不承诺 3 GiB 字节、1200 秒工作预算、内存或数值门必然通过；任何首次真实失败仍必须保留并停止。

## Schema、清单和实际入口

53 个科学目录成员和 6 个执行目录成员全部重新核对 UTF-8 大小与 SHA。所有平铺名称通过原 natural400_identity.sources 的同一名称格式；科学清单列 52 个 payload，加自身为 53，小于 64 成员界，总源码小于 1 MiB。

PROTOCOL 的 `hepta.natural400.one-update-training-protocol.v1` 与 run_first_training 的唯一 schema 检查逐字相同，没有 pilot 曾出现的 .v2/.v1 组合漂移。PLAN_FIXED 的 source_manifest 是实际 53bc2826…，其 resources、pure_case_names、expected_calls、expected_measured、expected_bank_reads、bank manifest、operator key、output name、automatic_retry 均与 PROTOCOL 相同。执行器清单包含这个 PLAN 的新身份。

outer 先允许原 source 根下唯一 execution 目录，按清单把科学源码单独复制到新输出/source；child 从该快照启动，输出为同一父目录/science，因此 child 的无额外目录身份门与 sibling-output 门相符。outer 使用 -I -S -B，child 使用 -I -B 且正常 site；四个线程变量、无字节码模式、锁定 Python/NumPy、normal job identity、单 affinity、nice15、CPU/AS/FSIZE 与协议相同。

source 中原 physical/core/objective/terminal/codec/adapter 等 28 个源保持 47 包原字；adapter 对原文件长度/SHA 与 driver 身份的检查不会因本次新包而失配。恢复器只用已独审的 cdf7668c 完整名称谓词，仍拒绝缺失和多重精确匹配。原失败与 separate selector 名称资格是独立来源门。

## 42 棵新树和 6400 ticks

| 阶段 | dynamic N2 | static N2 | static N8 |
|---|---:|---:|---:|
| 初始 C owner 与兼容门 | 4 | 4 | 1 |
| 三个固定试步 | 12 | 12 | 0 |
| 选择落盘后的开发评估 | 4 | 4 | 1 |
| 合计 | 20 | 20 | 2 |

每棵 dynamic 树有 21 个节点、5 个非终端节点、每非终端 4 条实际物理边，故每棵 20 条边；每边 16 tick。由此得到 400 rollouts、6400 batched forward ticks、12800 example ticks。节点总数为 20×21+20+2=442，complete head example 数为 20×21×2+20×2+2×8=896；tree examples 是 96。innovation evaluate 每棵 dynamic 为 5×2=10 次，合计 200。

四个 N2 proposal VJP 各覆盖 21 head/readout、10 innovation、20 edge 和唯一 initial/input reverse，故分别 84、84、40、80、4、4。未调用旧资格树。

正常实际 hard emission 共 896 行，antithetic proposal 额外 336 行，因此 compose/score_leaf 各 1232；4 模态 serialize 4928；compose 内 decode4928、hard score 再 decode4928、观察 admit64、target decode64，共9984。conditional_actual 为896+336=1232。实际 dynamic objective 的 C0 forward 为200，四个 proposal objective 另40；Phase II reverse40，Phase I reverse0。

## 所有 capture 的有限上界

令 U 为 Bank.identities 中最终不同文件名个数。两 split 的 _take 次数固定为观察64、embedding16、encoder record64、vector64、target64，共272，因此 U≤272。没有读取 bank 来假定其不同名字数量；重复名字只减少 postcheck 次数。

| 来源 | Phase I | Phase II | 源码依据 |
|---|---:|---:|---|
| 每次实际调用 request/return | 50,738 | 50,818 | Meter.call；只有6400个 q_step 省略独立 request capture |
| Recovery admission 回调 | 13 | 13 | 10个 get、outer/normal各1、gate最终1 |
| 两个 split 的恢复回调 | 12 | 12 | 每 split 5个 capture展开＋1个恢复返回 |
| Bank 全部回调 | 806+2U | 806+2U | manifest2、_take544、memory128、observations2、target decode128、postcheck2+2U |
| C0 request/return 回调 | 480 | 560 | 240 forward×2；Phase II另40reverse×2 |
| 主要证据 snapshots | 74 | 74 | 下表逐调用点 |
| 合计 | 52123+2U | 52283+2U | U≤272 |
| 完整正常路径上界 | 52,667 | 52,827 | 均小于65,536 |

74个主要 snapshots 的组成：六纯组6、两次N8生成2、十次四batch生成10、两次N8 score2、十次四batch score10、30个array comparison30、两个compatibility总结2、proposal四项4、study的观察/phase/三trial/choice/eval共7、最终计数矩阵1。

没有遗漏 checkpoint 的捕获：六次完整 checkpoint 本来就在 Meter.call 28569/28609 次角色中，其另存 NPZ 不再产生 Store capture。原 C 回调与 C0/bank callbacks 走 snapshot，但不进入 major 列表，已在单独行计数。

## 总帧数与封口元数据

Store.capture 的 completed_call 已在同一同步帧中，没有额外 acknowledgement event。正常 events 是：每实际调用一个 call_intent，六纯组事件，十个全八行生成事件，74个 major readback事件，两个 finish事件。Phase I/II events分别28661/28701；加capture后的总帧上界81328/81528，小于200000。

所有 case/phase/operation 都是源中的固定ASCII标签或0..3等有限索引，保守取长度64/16/32；返回capture标签18字符；最大 Meter serial 为30618。按每个 complete_return_index 项191字节、28609项和4096字节封套，保守上界5,468,415B，小于8MiB event metadata界。不能按JSON字符串键顺序推执行顺序，真实整数ID和原frame顺序仍保留。

## 尚待实际验证

六个新纯组、修复后原C恢复、初值N8/N2相容性、三试步、训练/部署选择、开发评估和完整归档尚不因本审查获得“通过”状态。原 fullchain overall FAILED 保持原义；实际数值通过由独立 readonly audit及finalizer资格连接。历史 B 不取旧885/Gram值，也不替换为pilot编辑owner。字节、耗时、错误消息及底层I/O不由有限capture数量证明。

# 原生数值资格、当前模型与证据边界：追加记录 V5

本次追加到证据 PR7336，保留父提交 `81851d6d3fc7bb64388cc73c844bfeaa63c090f7` 的全部文件。原四条 CI 均已通过；新增提交需要跟踪自己的原始 CI，不能继承旧提交的结论。以下数值分别来自真实后缀运行、原始记录独立审计和 pocket4 的新只读观测。原训练成本、失败和未知终态继续保留。

## 已完成的实际验证

| 项目 | 本次结论 | 范围 |
| --- | --- | --- |
| Laya 原生 scorer3 | 固定 5b426868 源码的三条原 CI、一次实际数值对照及独立记录审计通过 | 同一冻结缓存前缀上的父／编辑 split 后缀；不是完整 encoder 或质量提升 |
| NDU 精确条件编译器 | 原 ELF 的 32 固定案例、64 个有序进程及独立审计通过；原完整 CI 两 lane 通过 | 声明的有限原子模型，不提供真实模型价值头、参数编辑权或全局经济最优证明 |
| GGN 实际头部 | checkpoint、缓存 W0、选定 7/32 编辑头与原生产源码完成字节和语义绑定 | 新 Rust 原生头部事务正在实现，本次归档不冒认新 native forward |
| pocket4 当前候选 | 完整读取 9988B 最新候选 adapter、219353B manifest 及 9572B 配置父 adapter | 新观测中训练作业 RUNNING=0；服务进程存活不等于正在优化 |
| 公开 reader／BM25 | 官方固定代码和 ARC 数据身份已冻结；保留两次依赖求解失败与全部原日志 | 尚无新推理分数、成功依赖锁或同等质量加速结论 |

## Laya：保留真实 split 运算与舍入

[原实际结果](laya_native_scorer3/actual_v1/RESULT.json)、[原数值 checker](laya_native_scorer3/actual_v1/INDEPENDENT_NUMERIC_RESULT.json)与[根复核](laya_native_scorer3/ROOT_ACTUAL_REVIEW_V1.json)记录四个预先冻结的输出门。每组为512行、7个logit，容差均为1e-5。

| 对照 | 最大绝对误差 | argmax 一致 |
| --- | ---: | ---: |
| Rust 编辑／PyTorch 编辑 | 8.344650268554688e-6 | 512/512 |
| Rust 父／原缓存 | 8.58306884765625e-6 | 512/512 |
| Rust 父／PyTorch 父 | 8.106231689453125e-6 | 512/512 |
| PyTorch 父／原缓存 | 1.430511474609375e-6 | 512/512 |

原 checker 比较43008个标量误差。独立审计核对190项原记录、两份各143384B输出和20个record的原字节摘要，未再运行一次前向或数值checker。全部五份argmax向量相同，这不能证明正确率提升。实际mask全部为true，false-slot与全mask行没有在本次真实输入中出现；旧纯控制与本次实际覆盖必须分别表述。中间inner阶段最大误差4.57763671875e-5只作诊断，原协议未设该阶段的误差门，没有事后松门。

两个科学子进程、一个checker均退出0并完成reap。完整inner窗口3.5582069149秒，外层wait4包含的CPU为2.387097秒，峰值RSS为868851712B；不能将含子进程成本与各子进程成本再次相加。执行没有encoder、标签解码、梯度或参数写入。Rust保留 `base(x)+linear(linear(x,A),B)` 的实际顺序，不能用合并矩阵数学相等替代split浮点一致性。

## NDU：精确数学诊断与实际入口分开资格

[实际记录与完整355文件原归档](../ndu_native_first_parity_v1/HANDOFF_V1.json)复用了原632056B编译器，不重新编译或重跑32例。32个固定输入产生64个进程；14个数学案例和18个拒绝案例的类型字段、缺失字段及精确值均符合预注册。30个stdout字节完全相等；f26/f28仅有事先声明的拒绝原因分类差异。numeric负零、字符串负零、大于u64与80-bit边界等保持原案例解释。

这只能说明有界有限条件编译器正确处理声明的输入。所有真实source-law、observer、共享head、checkpoint编辑、全局最优与效果授权仍为false，tensor输出仍UNAVAILABLE。原外层preflight失败、7项只读Git诊断、0-job workflow失败及原review遗漏都在history中保留。诊断能够解释新鲜runner上256MiB失败、2GiB成功，不能补造旧helper未保存的stderr。

新增[PR187](https://github.com/TrillionniumFoundation/hepta-runtime/pull/187)只读 `weight_conditional_compile` 已经有固定源码与独立审阅；7个真实stdio调用另有固定计划，需要新源码绑定的可执行物和实际运行。不能把旧32例或旧ELF当作新增路由的实际资格。

## GGN：实际参数、原缓存和生产代码形成对应

[布局绑定](ggn_native_head_layout_v1/LAYOUT_BINDING_V1.json)检查原3262764B safetensors容器，`out.1.weight` 为F32[256,96]，绝对字节区间[3111084,3209388)。原缓存W0为[96,256]，只作F32词布局转置即可与父头完全相等。选定头共24576个有限F32词，81390个字节改变；转置往返逐字节精确。本次绑定没有再次评分或改写原checkpoint。

[生产源审阅](ggn_native_head_layout_v1/PRODUCER_LINEAGE_REVIEW_V1.json)及九份原源码保留了数据划分、仅训练集音频标准化、`net.out[1]` pre-hook、原行顺序、actor隔离和同一编辑W同时用于AV与全部72个文本类的语义。原GGN质量函数使用F32 cross-entropy与F32均值；RLS模块中的double log-softmax属于另一统计，不能移用。原缓存与PyTorch全模型差异为零的记录是历史记录，没有在本轮重跑encoder。

已完成的7/32缩步修复仍是17个历史通过阶段加1个新修复阶段。它恢复原DEV四项门，保护集损失9/504个正确数；没有形成18个新盲测。留出集当前类正确数仍比父模型少1/96，对BP也没有全面优势。新原生事务将核固定packet、实际容器、同源完整scores与精确inverse，当前源开发不能替代未来实际数值验收。

## pocket4：当前候选和训练状态的新证据

[新只读快照](../status/pocket4_refresh_v6/SNAPSHOT_REVIEW_V6.json)、[完整当前manifest](../status/pocket4_refresh_v6/CURRENT_CANDIDATE_MANIFEST.json)及[字节分析](../status/pocket4_refresh_v6/ADAPTER_BYTE_COMPARISON_V1.json)保留每项观测时间，不把多个读取视为原子快照。

09:45 UTC附近的调度状态为 `HOLD_NEW_TRAINING_FORWARD_WINDOW`，ADMITTED=0、RUNNING=0、COMPLETED=114、FAILED=2。内存可用7003443200B，低于8589934592B门；另有训练与前向观察窗口不能完整容纳的阻断。资源归因只是有预算的局部观测，不能归因到某个浏览器或服务。较早的新源状态为 `HOLD_NEW_FUSION_WINDOW`，24个输入全部不可用，最新源报价仍标记2026-11-04T04:59:12.990Z。未改变服务、交易、数据或资源门。

当前候选8fe51f35…创建于2026-11-04T22:17:07.075Z，adapter SHA256为94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0。六个张量共2379个参数：PRICE共有2313个参数词，其中2214个改变，分别为1536、8、669、1，全部与manifest吻合；ACT新增两个张量共66词。IEEE754指数位检查未发现NaN或Inf。父模型没有ACT的A/B，不能把新增A的全部词当作相对父模型的已验证更新数。

ACT标签在原训练配置中明确是20个ACT_correct与20个ESCALATE_wrong。它们不是Call/Put收益通道，也不是自然分布执行成功概率或交易权限。PRICE用32个独立训练行做64步、128次呈现，ACT用40行做80步、160次呈现；114个完成作业都不能累加成连续优化，因为每作业重置优化器。原候选训练墙钟100.903780579秒，ACT记录另含26.224687004秒、20次encoder与80次head调用；这些是原训练的组成成本，不与整段墙钟重复相加。

原训练记录的raw Brier从0.9836789630降到0.9829791058。训练内校准后的child Brier为0.7949825827，拟合先验为0.7950361604，仅差0.00005357768，二者都是9/32命中。该结果没有独立留出或未来效果。原NDU utility值为−0.2492727675且authorization_effect=NONE；它不是已实现利润。

配置父adapter仍是Laya后缀实验使用的9572B SHA52adec4b…对象。当前最新候选改变了scorer1、scorer3并增加ACT，因此旧缓存前缀数值资格不能自动扩展到它的完整模型。当前候选仍明确要求独立未来评估。

## 最新公开方法的复现状态与成本

公开代码固定为[effl-lab/Weight-Space-Programming的c3324efa](https://github.com/effl-lab/Weight-Space-Programming/tree/c3324efa7e8aeec9ff7b7303094799b67a20793b)。只选择原先冻结的一个reader与配对stemmed BM25，不从多变体中再择高分者。[官方ARC准备记录](../released_reader_pair_v1/DATA_HANDOFF_V2.json)保存固定revision的四份Parquet和两份metadata；这一步没有解码题目或推理。官方历史缓存没有原数据摘要，后续必须标记为新冻结复现，不能冒认同一历史缓存。

[两次依赖求解的完整历史](../released_reader_pair_v1/dependency_history_v1/HANDOFF_V1.json)保留V1完整2421574B调试日志超限与V2完整下载过程中120秒超时。两个child均明确reap，累计墙钟132.360938678秒、CPU3.030265秒；没有成功lock、安装、reader推理或GPT writer。V2留下的完整pandas wheel已与官方摘要吻合，pyarrow partial没有被当作完整wheel。后续分离官方metadata冻结、完整下载与离线求解，使用原6个固定要求和26项已安装约束。正在继续的补全任务不计入本次已完成科学结果。

## 归档完整性与未关闭事项

[表示映射](M5_ORIGINAL_REPRESENTATION.json)解释10个新增无损base64载体；Laya已有表示映射继续原样保留。载体解码后必须同时匹配原长度与SHA256。没有改动CI、allowlist、资格阈值或原始实验数据。所有已知失败、历史held已使用的事实和UNKNOWN状态均保留。

仍需完成GGN原生事务实际质量验收、PR187真实MCP入口资格、公开reader／BM25数值复现。Qwen原质量提交UNKNOWN/403、原未知终端、独立新市场数据和权威执行终态仍有各自边界。当前模型没有可直接定位为专用Belief、Continuation-Q、NDU头的一组参数；新增有限编译器也不创造缺失观察信息。不能据此宣称通用电路理解、全局NDU最优、生产部署、实时利润改善、同等质量加速或所有blocker闭合。

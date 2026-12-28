# 精确 f607 离线准备与首次联合编译原件

离线运输已实际成功。PREPARE真实H0，62个导入对象、693个对象类型/存在性、原315字节commit、strict fsck、exact HEAD/root tree、48件既有post-fmt文件前后读取和17件新候选源码均保留。原提交身份、parent、时区与浅历史边界保持，未重试旧网络fetch。

CALLER真实H0，原验证器扫描6,677件Rust文件并返回PASS_HEPTA_CALLER_CLOSED_SET。TEST随后在cargo test --no-run阶段以101退出；完整73,151 B stderr包含两个测试模块的67条E0659宏导入歧义。断言测试未执行，FIX/FMT/CAPTURE没有派发。因此本目录不是新联合候选的正常门通过证明。

## 源与运输

SOURCE_V3分片精确重建e7c4213…的1,463,665 B原冻结。EXACT_GIT_TRANSPORT.compact分片保留38e8af2…的完整JSON内容；按DELIVERY说明恢复2空格缩进和末尾LF，可重建1,270,849 B原运输包。它包含官方API/patch原件、13树、48文件清单、原commit和631既有边界。

Root先完成对象序列化、原件和来源接合，再完整审阅新准备器及六固定条件请求。源级核验不算Rust测试。首个Root边界比对曾把运输清单省略的描述paths误当必需身份字段；纠正为type+sha精确投影后继续，原审阅错误保留，未由此派H或改候选。

## 三个真实阶段

| 阶段 | job id | 结果 |
|---|---|---|
| PREPARE | 1a2bb6fc8de-49c7-4d98 | exit0；175,565 B stdout，stderr0 |
| CALLER | 1a2bb71fe19-49c7-4dec | exit0；17,851 B stdout，stderr0 |
| TEST | 1a2bb767874-49c7-4e89 | 编译exit101；stdout0，73,151 B stderr |

ACTUAL_PREFIX完整保留59成员：三个原请求、MCP start/status、完整双流、分页元数据、34件准备阶段远端原文件、原源差分和编译诊断。Root按原MCP文本无损核u64身份及阶段、流、对象、源码与文件分片，没有重跑任何H。

PREPARE原记录20.228秒只描述本次运输；不是Rust测试或模型性能。fsck的dangling a09提示与exit0原样保留，不删掉该浅边界。旧V2网络失败仍在相邻combined_prepare_v2_failure目录。

## 后继范围

编译诊断已用于两测试各一条显式pretty_assertions::assert_eq导入的最小修复。修复使用独立新key并保留首次失败；它的正常门资格由后继实际记录决定，不能借本目录或旧348测试提前宣布通过。共享episode账户和HIA宿主接合是另外的源码继任，没有混入这次17件候选。

本目录只关闭精确对象运输问题，并保存真实编译失败。自然多模态训练、全局私有预算、真实费用/完成时钟与GitHub外部runner问题各自保留其验收边界。

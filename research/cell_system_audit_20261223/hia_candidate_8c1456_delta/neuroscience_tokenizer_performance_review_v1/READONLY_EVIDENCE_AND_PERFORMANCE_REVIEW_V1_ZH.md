# HIA tokenizer 修复：执行归属与 14 次 count 耗时独立只读审阅

结论：86 项 Rust 包测试及5个真实 Rust↔Python interop情形的原执行归属一致。positive的2,992,941,902ns是7个payload各经两个trait、共14次顺序count的累计墙钟区间。它超过1秒，性能字段必须保留false；这不撤销功能断言，也不提供实际Memory消费或生产模型绑定资格。后两项原字段仍为false。

本审0导入、0probe/benchmark、0编译/测试/native/model、0正式数据读取、0产品或Git refs修改。后续定位/优化只是待另行授权的候选，不扩大当前两文件PR。

## 1. 原执行归属

| 阶段 | 原h job | 核对结果 |
|---|---|---|
| context-compiler完整包测试 | 1a2a7cb5d22-d253-1b722 | exit0；86/86、0skip，retries0/threads1，一个test binary |
| example实际构建 | 1a2a7cd3ee1-d253-1b77d | exit0；精确目标fresh=false，build-finished success=true |
| 固定interop | 1a2a7ce681e-d253-1b7b5 | exit0；1positive及asset/manifest/producer/runtime四修改拒绝，5情形0skip |

三作业request/started/exit/exit.witness的job/nonce一致，witness SHA与实际exit原件相符；两流大小匹配、未截断，complete/durable、无cancel/timeout。没有新执行补证。

原完整stderr35,198B/e6548c161b847d8af0719e1655c6c47c9ff6dd727f28c4bd156015818ed09ad7与JUnit18,235B/9e95ae454c108379d7b33291122a841be3c1d892eaed08e0533f1d5d8a8ac854均绑定UUID0cf24241-eb51-42ce-a788-cb889154f1d3。逐名/顺序核86条PASS、86唯一testcase、86个单例原libtest结果。编译21.97s与suite2.914s是日志原量，不能称完整CPU成本。

构建stdout56,706B/52268d970127bea4d30af73c88b09dc49257f08d5d99a4d1116ef437c83b9a55的compiler-artifact指向同worktree示例：opt_level0、debuginfo0、debug_assertions/overflow_checks=true、default features、fresh=false。不是借旧同名ELF。

Interop完整stdout5,785B/816a3cfb9d673f5dc90c82bdff4fa77437928bf456cc7006baf9ebe8aedbf278，五情形均returncode0/functional/checked_close/leader_reaped/group_absent。positive核wrong-attempt、三非法payload和close后拒绝；四修改发生于真实prepare成功之后。

ELF从原build输出、after_build/after_interop元数据、interop自报SHA到保留副本均为1,917,912B/2ce16e9469535448e4607cbcc7b6b6f67c0dce6258bf619971323fe8e76ea018。独立file_info确认保留副本0600/单链接，是字节保全，不是新执行；原Cargo输出nlink2与副本nlink1分别保留。

小observer回执的after_test/after_build/after_interop/final均报10,970路径、2,532,905B/60c5783ff6c1e360245f326fa8664d4820f55f7de9602b15839f093f4f4406f5、无差异/越界。本审未再运行全树observer。另独立核当前两文件：generation_tokenizer.rs24,095B/311d32284e1418157cc592267baeeb55f4072353806f0bef1a49254a74d67bfa；test_generation_tokenizer_manifest.py8,712B/c46171055a3f30d05304a9519d282b8cd090964d2781f682d4a549bf610b4a29，均与tested inputs相同。完整diff仅producer pin修正和同仓source-pin回归，没有性能修改。

## 2. 2.992941902秒的准确语义

精确计时出口为examples/generation_tokenizer_interoperability.rs的burst_started/elapsed。prepare、外部identity/readiness/attempt/expiry检查先完成；循环内每个case依次count_tokens和count_final_request_tokens、核oracle，再构造payload SHA/JSON观测。计时在三非法payload、末次readiness/expiry及close之前结束。

所以它包含14次完整trait count、身份检查/IPC/真实tokenizers encode/返回核对及循环开销，不含冷准备、四修改情形、fixture建立或h整体开销。prepared_outside_memory_window_ns=481,649,469是另一prepare区间。源码在prepare中已建立同一个固定worker及tokenizer；14次count复用它，不能归因为14次冷启动/重载。

payload字节数[2,1,1,8,6,1204,52]，两trait各得[1,1,1,3,6,602,47]tokens。总时长/14约213.782ms，仅为含循环开销的摊销值；原件没有逐次latency、p95或最坏值。

burst<1s只是诊断字段：Rust没有以其assert，Python driver也没有将其作为功能成功条件。因此false须如实保留，但不转写为原功能失败。

每次count_complete单独建立一秒硬ceiling，并在所有核对后拒绝晚返回；worker.request再截到原30秒session绝对期限。14次成功说明它们分别通过原门，不表示14次共享一个一秒预算。本例未实例化实际Memory owner/lease，因此不能据此宣称实际一秒Memory窗口合格；也不能仅凭总和>1s推导某一次count超时。

这是实际tokenizers/0.22.1二进制与显式synthetic-causal-bpe词表，provider/model是qualification标签，不是生产host真实模型许可或计费profile。actual_memory_consumer_qualified与production_model_binding_qualified两项false保持。

h supervisor start→exit分别25,367/6,616/8,818ms，仅原控制跨度，不是全CPU/RSS或科学成本。2.993s嵌在8.818s内，不能相加。prepare+burst也不覆盖其他readiness/拒绝/关闭/fixture。

## 3. 源码确定的重复工作

Rust count_complete在worker.request前后各verify_host_inputs；每轮完整重读并哈希python、producer、manifest三个文件，检查祖先非symlink、独立regular descriptor、前后dev/ino/mode/nlink/uid/gid/len/mtime/ctime、原deadline。read_pinned_observed先分块扩充Vec，再Digest32::of_bytes遍历完整缓冲。

Python count_tokens在encode前后各_verify_inputs；PhysicalInputs.verify完整重读/哈希全部原文件，并由runtime_inventory遍历核目录/文件集合和身份。fixture custody为32文件：producer/manifest/helper/pins四项、三资产、25运行时文件。

故positive内文件内容复核访问数为14×2×(Rust3+Python32)=980，另28次runtime_inventory；不包括准备/额外readiness/拒绝调用和每文件多次stat。

仅两个大子集：Rust侧Python ELF7,477,160B×28=209,360,480B；Python侧25运行时合10,578,023B×28=296,184,644B；合计至少505,545,124B完整读取/哈希。还未加其他producer/manifest/helper/pins/资产/payload。两trait的payload总量仅2,548B。

这是按成功源码路径与原文件大小推导的逻辑工作量，不是实测磁盘I/O、cache miss、CPU周期或时间比例。页缓存不能被用来假定这些应用层工作不存在。

## 4. 瓶颈假设的证据与空白

| 假设 | 源码/原件支持 | 尚未测量 |
|---|---|---|
| H1完整文件复核占主要固定成本 | 980次访问、至少505.5MB逻辑读取/哈希，双层前后检查真实存在 | 每层读/哈希/stat耗时比例、缓存命中；不能宣布已证明主因 |
| H2 debug构建放大Rust校验开销 | 实际opt_level0；Digest32调用既有sha2；Vec保存后再哈希 | 优化profile的真实速度/同语义，不承诺release自动达标 |
| H3目录/descriptor检查与IPC等待 | 反复路径检查、独占同worker顺序IPC、无进展时2ms poll sleep | syscall/调度占比；2ms常量不能直接换算总等待时间 |
| H4 encode/返回构造占比 | whole-payload真实encode和JSON/ids摘要 | 原件无encode分段；人工小词表不能外推生产长payload |

优先核H1/H2，因为工作量证据具体；目前不能唯一归因为Rust、Python或磁盘。

## 5. 下一步定位方案，仅待授权

最小下一步是固定同7payload/两个trait/同owner/profile/CPU100和原期限的一次分段观察，保留旧结果；不反复跑到快，不先扩模型/词表/数据。新诊断源码/ELF/输出都需独立冻结与root授权。

先只分Rust四段：pre host verify、worker exchange、post host verify、Count::validate及循环余量。最多14条有界内存记录，原计时及close后再落盘并列明开销；不向被视为错误的worker stderr或严格JSON wire塞字段。插桩导致原deadline失败仍保留，不能续期。

仅若exchange明显占主导，再另审最小生产者分段，区分Python pre-verify/encode/receipt/post-verify；它们嵌在exchange内，不能重复加总。保留原schema/stream cap/完整stderr规则，不借旧资格自动授权新旁路。

同时记录wall与实际可得的进程/线程CPU、编译profile、quota、完整字节/调用数。缓存状态只记实际可观察事实，不清page cache、不调系统电源；未知不写成warm/cold。完整owner期限、四修改拒绝和完整payload语义是比较前提。

## 6. 保留合同的最小改进候选

A：Rust verify-only路径采用流式完整验证，使用已有Digest32Builder对每块更新，减少python ELF整Vec分配与后续内存遍历。仍保留每块deadline/cancel、maximum+1拒绝、NOFOLLOW/NONBLOCK、全物理身份、前后descriptor/path和完整SHA；prepare确实要compile的producer字节仍保留。不能直接换成缺失逐块期限检查的封装。

B：Python verify-only也可用固定缓冲完整哈希，减少每次构造整个.so字节串；逐文件完整读/SHA/原物理身份和runtime_inventory全部保持。此举降低复制/分配，不减少505.5MB哈希工作，未证明可达1秒。

C：只有等待占比实测显著才考虑同owned worker的readiness-driven有界等待；仍排空两流、核原deadline、完整请求先于回复、原leader未reap前清理。不能把并行count混入当前try_lock独占语义。

独立优化profile比较会有新ELF/资格/构建成本，不能替换当前opt_level0原结果，也不建议为当前两文件PR修改Cargo默认配置。

不能以调宽1秒/续期30秒worker或Memory lease解决；不能仅凭mtime/inode或一次hash缓存省去完整验证；不能把片段token相加（原ab=1而a+b=2）；不能删第二trait真实调用；没有额外不可变资产保证时不能把所有热路径复核搬到准备期。这些都会改变现有合同。

## 7. 结论边界与原件索引

86 tests、5 interop情形、positive14成功trait count是三个不同统计层，不合并成91个同类模型实验。性能false不掩盖、不转作功能false。尚缺实际Memory原窗口消费、生产模型/profile许可、生产payload性能、完整系统成本和七谱系/LEARN/RSI收益。

精确源码锚点：generation_tokenizer_interoperability.rs::main；generation_tokenizer.rs::{count_complete,verify_host_inputs,read_pinned_observed,start_worker}；generation_tokenizer_worker.rs::{request,exchange_inner,assert_ready}；generation_tokenizer_artifact.py::{PhysicalInputs.verify,GenerationTokenizerArtifactOwnerV1.count_tokens,_verify_inputs,serve}；exact_tokenizer_artifact.py::_encode_complete_payload；hepta-types/src/digest.rs::Digest32Builder。

同目录REVIEW_INPUTS_V1.json保留所有完整绝对路径/SHA、原h控制归属、逐86条核对与源码覆盖范围。原件未修改，产品两文件PR未扩大。

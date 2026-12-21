# B31 逐文件完整阅读语义索引

固定 9b849；50 文件。源完整身份与区间由 SOURCE_IDENTITIES / READ_SEGMENTS 核验。本表只整理已经完成的阅读笔记，不新增执行或路径信用。

## codex-rs/hepta-cognitive-types/src/contract_tests.rs

Git `231644843679376d5a6c60c1f10284c76d3d3cee`；25076 字节；734 行；test_or_test_support_source。

17个类型合同回归定义：多模态span单位/asset范围/上下文绑定、canonical wire与既有golden互操作、recall/replay计数、Q16 plasticity delta、生命周期和proposal不得自行激活。全部HNMF/NDU/outcome字段来自人工fixture。

- 20–241：显式构造span/event/engram/outcome/plasticity/topology fixture；production_activation_allowed=false和QualificationRequired保留。
- 244–429：span单位、asset、JSON pointer与wire兼容、生命周期identity、canonical字节及预算上限。
- 431–516：12个已注册合同golden接口互操作和set顺序稳定；非密码强度或硬度评估。
- 519–677：proposal不自行activate，recall弃权/修订、Q16增量、cross-modal绑定、replay来源计数精确一致。
- 679–734：原有固定decoder smoke和12合同roundtrip定义；未执行，也未分析利用。

产品范围：modality/ndu_state_digest/utility_delta等类型存在，但此测试文件不实现encoder、NDU数值优化或训练消费者；手工plasticity proposal不是已应用权重。

限制：仅完整静态阅读，不执行decoder、hash、测试或科学计算。 测试golden只能支持功能/格式互操作，不作密码保护强度结论。

## codex-rs/hepta-cognitive-types/src/lib_tests.rs

Git `d075bf40ec289ea8c62b98d725d1fbfe92f0774c`；3107 字节；111 行；test_or_test_support_source。

六个旧memory类型回归定义：canonical snapshot、无authority、后续revision predecessor、citation身份唯一、固定golden兼容及重复record拒绝。

- 28–52：人工memory记录与snapshot顺序稳定、authority-free。
- 54–111：修订/引用/重复约束及既有golden接口兼容。

产品范围：文本记忆元数据和identity，非模型weights snapshot或训练。

限制：未执行测试或研究hash数学性质。

## codex-rs/hepta-cognitive-types/src/memory_inventory_v14_tests.rs

Git `e48044f6bd8568ee20165201620efc29fc84aefe`；3507 字节；96 行；test_or_test_support_source。

两项V14正常fallback合同回归定义。显式SourceEvidence可携semantic/procedure和bounded interpreter结果，无cell artifacts；旧V1仍要求参数artifact，不能借fallback自称ModelPrediction。

- 6–70：人工源证据的三类operation往返；V1、ModelPrediction或虚构cell artifact声明必须拒绝。
- 72–96：typed policy仍有效；Abstain必须Null/空source/None prediction，不暴露partial evidence。

产品范围：明确把source fallback和model prediction分开。函数名actual bounded interpreter仅测试拟调用，未证明本轮真实模型或训练已运行。

限制：未执行interpreter/JSON测试；没有新模型分数或parameterartifact。

## codex-rs/hepta-cognitive-types/src/memory_inventory_values_tests.rs

Git `2008770ae6061b110b3de2745493ebef37bf4857`；3802 字节；136 行；test_or_test_support_source。

三个小型确定整数程序/typed value回归定义，核负数floor halve、pack0、Stop消耗预算、BudgetStop/MissingStop不返回值、固定4opcode和typed字段。

- 3–45：-3 halve为-2与pack0精确trace fixture。
- 47–108：Stop需第四步，预算用尽只留trace无值；未Stop同样无值。
- 110–136：旧profile/多余字段/错误程序长度与无hold值合同保持。

产品范围：固定整数inventory interpreter回归，不是NDU solver或模型forward训练。

限制：未执行程序、测试或数值实验。

## codex-rs/hepta-compiled-use/examples/compiled_use_runner.rs

Git `6ad2b3750063ea1b340aac3108a235a6bc36a9a5`；1833 字节；51 行；example_source。

51行本地proposal-only smoke示例，手工click参数经verifier/queue后交给DenyByDefaultSandbox，预期NotConfigured而非执行点击。

- 1–5：作者明确未来product需独立sandbox实现和capability grant。
- 18–51：手工grant/frame与本地队列，只有默认拒绝才返回示例Ok。

产品范围：action ABI提案演示，没有模型/encoder/HIA/NDU，也没有已实现系统点击消费者。

限制：未运行示例/GUI/工具或授予任何capability。

## codex-rs/hepta-compiled-use/src/action.rs

Git `561a353c2d765c7355858143c1448d552c46bac4`；13021 字节；389 行；implementation_candidate。

固定256字节、版本1的五类typed UI action数据ABI。编码/解码核显式形状、长度、UTF8、geometry、canonical padding及既有digest绑定；帧中没有代码或指针。

- 8–85：ABI常量、五个action/capability位与well-formed grant数据合同。
- 87–239：action参数对称encode/decode，text非空且≤160字节、capture面积有界，普通整数/UTF8数据。
- 241–343：generation/sequence非零、固定frame字段与长度、padding和一致性检查。
- 346–389：既有Digest32调用域与typed错误；不研究hash弱点。

产品范围：只是action数据schema；不能由存在CaptureRegion推导视觉encoder/模型，也无实际OS执行。

限制：未执行decoder/工具/测试或密码分析。 能力grant来源与真实sandbox消费须由owner外部合同提供，不能在此自行授权。

## codex-rs/hepta-compiled-use/src/lib.rs

Git `55063afc0621cd48470d570c96d00f51eff799a2`；10322 字节；303 行；implementation_candidate。

完整proposal-only数据平面scaffold：最多64个有序typed action提案，authority DENY_ALL；队列1024上限，push/batch先完整校验/checked_add再提交；pop以旧verifier与owner fresh verifier共同核对，拒绝保留head。实际sandbox只有NotConfigured默认实现。

- 1–9：作者明确无机器码、可执行内存、OS/browser调用；forbid unsafe。
- 32–145：提案必须连续sequence并无authority，VerifiedAction内部字段私有；control plane须提供当前grant。
- 147–218：SharedMemoryQueue只是进程私有VecDeque fixed frames，非已实现OS共享内存；batch错误保持队列和next sequence。
- 220–265：owner fresh mask与旧mask都要允许、generation/digest一致；不替代sandbox final-use授权。
- 267–303：仅trait边界和DenyByDefaultSandbox；tests在cfg(test)下接入。

产品范围：能力是提案/队列/合同，不是已部署computer-use executor；无数值encoder、模型head、NDU solver或HIA native调用。

限制：只静态审阅功能与错误原子性，不实现权限绕过或运行OS操作。

## codex-rs/hepta-compiled-use/src/tests.rs

Git `9518578fc561023614fb449b153214bc5d4207c8`；7985 字节；264 行；test_or_test_support_source。

11个纯typed正常功能回归定义，核固定ABI往返、容量/sequence、拒绝不移除head、fresh与旧grant交集、batch全有全无、overflow保状态、proposal-only与默认sandbox拒绝。

- 32–151：排队顺序、错误保head与当前/旧grant共同约束。
- 153–202：晚失败、容量、空/过大batch与sequencechecked_add均不改变已有prefix。
- 204–264：既有typed参数/帧一致性、proposal无authority，sandbox NotConfigured。

产品范围：不把proposal测试的Ok当外部执行成功；没有模型或训练。

限制：未执行codec/测试/GUI或任何攻击流程。

## codex-rs/hepta-control-plane/examples/cart_closed_loop.rs

Git `f94bee6d273caf8819ebd4ffcbdb994845db27a2`；3072 字节；81 行；example_source。

81行有界software-in-loop示例，默认1000/上限10000步，synthetic direct state→固定cart controller→typed simulator dispatch→CSV状态trace。源明确不宣称wall-clock/HIL/物理安全或learning efficacy。

- 1–2：软件仿真范围的显式限定。
- 23–53：步数边界、synthetic profile/initial state、controller构造。
- 54–81：每步typed sensor/command/dispatch，authority DENY_ALL，打印终态观测摘要并flush。

产品范围：固定控制律/仿真数据消费，不是学习型encoder、NDU/HJB求解或真实机器人驱动。

限制：未执行仿真/CSV/科学计算；source中的1000步不是本轮结果。

## codex-rs/hepta-control-plane/src/embodiment/cart_tests.rs

Git `701ab61ee96ab1ae58767ccdd40bd20b6a5fb6a9`；13913 字节；452 行；test_or_test_support_source。

11个synthetic cart回归定义，核显式Euler Q24 golden对照、量化刹停与有理参考差异、命令绑定、校准/代次/时序、饱和与stop latch、正常错误原子性及本地reflex特例。

- 19–95：1000步预期与f64参考；明确量化brake需51步、有理Euler50步，未把二者混为exact相等。
- 97–314：拒绝的外部command/controller请求不改状态，valid emergency保持latch。
- 316–389：外部dispatch和每个binding字段校验，错误保plant；只审正常typed功能。
- 391–452：外部tick overflow原子拒绝，本地emergency reflex仍latch是显式不同合同；成功brake不能被tracking解除。

产品范围：仿真固定控制律，不是学习型控制、encoder或NDU/portfolio训练；源码golden数值不是本轮实际实验结果。

限制：未执行仿真、测试或故障复现，不作物理系统安全保证。

## codex-rs/hepta-control-plane/src/embodiment/timing_tests.rs

Git `58531ff3e113f7e2905ae43c47403cd6ba3763da`；1269 字节；51 行；test_or_test_support_source。

两个纯整数固定优先级响应时间回归定义，包含blocking/higher-priority interference和u128大的deadline miss报告。

- 3–34：人工task表预期300/2700ns与deadline2500ns拒绝。
- 36–51：两个u64MAX之和由u128报告，非runtime采样。

产品范围：解析调度公式的类型测试，不是实际设备延迟、NDU时间尺度或云资源可用性证明。

限制：未执行计算或计时测试。

## codex-rs/hepta-control-plane/src/organ_extension_lifecycle_tests.rs

Git `32f54e14972694e1fa756767a4de72e85cbcabc1`；16462 字节；511 行；test_or_test_support_source。

7个in-process组件生命周期回归定义：同一reviewed factory registry添加/替换/退出第41个read-only组件，回调故障隔离、旧generation拒绝、候选构造失败保留原服务，以及owner snapshot/migrate/rollback的不确定状态保留。

- 1–89：文件明确仅进程内执行，40/41节点同一process/host，不是sandbox或持久恢复证明。
- 262–369：真实字节reverse/uppercase回调和129次代次变更；工厂/启动失败不替换，图/实现身份/代次校验先于工厂。
- 371–410：旧stop panic阻止cutover，Drop不再次调用已失败stop。
- 412–511：迁移失败后仅成功rollback才恢复前代；snapshot或rollback不确定则全体quarantine，不能借普通dispatch恢复。

产品范围：这是可执行read-only组件的生命周期契约测试，处理固定字节转换；没有encoder、数值head、NDU训练或权重checkpoint加载。

限制：只读源，未执行测试。 原脚本明确不是production activation或durable recovery声明。

## codex-rs/hepta-control-plane/src/organ_graph_tests.rs

Git `32a4b3ee8e38299e9cf1efc1fc3d31137ddc9181`；5023 字节；140 行；test_or_test_support_source。

4个小图fixture回归定义，分别验证initialization、runtime feedback、fallback和failure-domain的独立不变量；含typed port、scope收缩、中央认知不成为同步本地安全依赖及generation匹配。

- 17–74：3节点和固定evidence摘要构造，feedback的稳定性/扰动字段是fixture身份，不是实际稳定性计算。
- 76–140：四种图关系的环/端口/代次/回退及profile绑定校验保持分离。

产品范围：这些图准入测试给组件接线提供合同，但不执行多模态forward或NDU，固定摘要不能替代已验证数值模型或控制稳定性。

限制：未执行测试或尝试绕过图准入。

## codex-rs/hepta-control-plane/src/organ_hierarchy_tests.rs

Git `5299a81b53d8f98206fb44c2e81f3b33eeeed809`；29016 字节；825 行；test_or_test_support_source。

16个CNS层级运行合同回归定义，编译图准入后构造明确catalog、system/organ/driver路由，实际marker字节回调，验证声明顺序规范化、替换/退出后的旧route失效及失败cleanup和inactive-only恢复。

- 84–113：固定V2图编码/准入和独立catalog生成host，非仅snapshot provenance。
- 235–486：启动顺序、双target输出、route全部层级绑定、独立driver/manifest、partial failure保留quarantine，拒绝直接fallback。
- 553–696：正常read-only generation替换和候选start失败保留前代route与回调状态。
- 698–825：前代stop失败保留身份但禁dispatch；already-started候选不作successor；普通replace与显式inactive recovery区分。

产品范围：CNS/organ/driver是控制面执行路由，测试Driver仅附加固定marker；图身份、snapshot摘要和generation不是模型数值权重checkpoint。

限制：全部只读，16个回归没有在本批运行。 DENY_ALL回调不证明生产多模态质量、云端可用性或全局NDU求解。

## codex-rs/hepta-control-plane/src/organ_registry_lifecycle_tests.rs

Git `5763fe1e7040cebeb297e20f962f1e85b51241c2`；19773 字节；608 行；test_or_test_support_source。

9个compiled-in read-only registry生命周期回归定义，精确计数工厂/Drop/stop调用，健康40→41组件替换及清理双故障保全；显式保留既有owner migration路径panic兼容语义。

- 1–23：声明不资格化owner migration、durable recovery或production activation，thread-local探针仅测试观察。
- 296–501：正常替换及故障时原代次/状态保留；未准入图与quarantined前代不会调用候选工厂；stop不重试。
- 537–577：原owner路径start panic仍向上传播；snapshot一次、migrate/rollback零，原serving host保持，不能概括为所有路径都捕获panic。
- 579–608：旧stop与新cleanup错误同时返回且各stop只一次，失败后dispatch拒绝。

产品范围：registry把reviewed固定字节回调接入控制面，不加载模型head或优化NDU；此处generation变化不是神经参数训练。

限制：只读源码，没有运行panic注入/回归或修改生命周期规则。

## codex-rs/hepta-control-plane/src/organ_registry_tests.rs

Git `d0379e41674eace845650969564f4ac184650b31`；6902 字节；221 行；test_or_test_support_source。

5个registry选择/绑定回归定义，superset只实例化选定handler，同一reviewed driver可创建不同organ实例，每项绑定与身份完整验证后才调用factory。

- 61–117：测试handler固定返回[1]，工厂身份来自显式fixture。
- 119–221：覆盖选中集、重复/未知绑定、handler身份漂移、共享实现与逐绑定实现摘要一致性。

产品范围：实现摘要是注册表身份合同，不能代替训练后权重或真实forward数值验收。

限制：普通接口静态核验；未执行测试、不评估密码学强度。

## codex-rs/hepta-control-plane/src/organ_wire_tests.rs

Git `fe54df27024b1a7de858b1905598621fc77d9bb7`；16461 字节；454 行；test_or_test_support_source。

9个V2 compiled-body wire/host互操作回归定义：完整图往返后可构造真实进程内host，仍需独立manifest、placement、protocol registry及逐字段投影相等，所有delivery DENY_ALL。

- 29–121：固定fixture evidence明确无physical qualification，BodyGraph来源摘要与完整graph摘要分开。
- 162–207：roundtrip→registered host→start→大写字节回调，未准入前无callbacks。
- 209–412：现有防御性parser/投影/placement/manifest回归；只核普通绑定与完整性接口，不运行异常输入或开展密码分析。
- 414–454：canonical protocol registry admission与profile版本必须在host构造前一致。

产品范围：V2 wire搬运的是控制图与handler绑定，固定Echo不是模型forward，snapshot_digest不承担数值权重。

限制：只静态阅读全文；没有运行decoder、异常输入、hash强度分析或本批测试。

## codex-rs/hepta-control-plane/src/scope_lane_wal_tests.rs

Git `2607bbb6966c41e3baf33d01f5163e9459563b2a`；10861 字节；288 行；test_or_test_support_source。

9个scope lane内存/文件WAL回归定义：独立scope sequence、owner和generation fence、幂等receipt、完整frame回放、torn-tail修复及poisoned writer只能冷开恢复；Unix文件属性另有条件测试。

- 31–103：scope owner envelope和数据完整性往返，重复receipt不追加物理frame。
- 105–217：正常中断写恢复与64条双scope回放，poisoned句柄连旧重复也不能ack，必须重新open验证。
- 219–288：现有Unix普通文件/权限合同和torn-tail后续append保留前驱，不把未提交尾部当成功。

产品范围：WAL保存scope消息与所有者元数据；不包含encoder状态、训练optimizer或数值参数checkpoint。

限制：只读既有回归源码；未运行文件故障流程或密码学分析。

## codex-rs/hepta-control-plane/tests/runtime_retirement_dependencies.rs

Git `f05f2e0dc0e161124a504695fc7c6932fcb1e1c0`；6693 字节；176 行；test_or_test_support_source。

4个public API依赖退休回归定义，active/quarantined/draining的已选择consumer都保留provider reservation，finish阶段重新检查drain期间新consumer；未选择candidate不永久阻塞。

- 1–65：fixture promotion witness只驱动状态机，文件明确不是部署或独立授权证据。
- 67–140：begin与finish均防止仍使用provider的已选consumer被提前解除；registry不是完整host dependency admission evaluator。
- 142–176：unselected candidate不pin provider，self dependency拒绝不消耗generation identity。

产品范围：这是依赖资源生命周期，不是模型层/权重的数值可用性证明；state_class固定Stateless。

限制：仅源码审阅，未执行回归或部署组件。

## codex-rs/hepta-intelligence/examples/intuition_authenticated_fast_gate.rs

Git `d9b1f75424a131b73a89cd88e506f6377777de62`；14256 字节；374 行；example_source。

本地authenticated intuition资格路径的计时示例：固定候选1/16/64/128，每组16 warmup和200样本，准入/签名证据核验后报告延迟与吞吐；源码自限fixture、无production authority。

- 1–44：局部qualification fixture，50ms p99与20/s吞吐是示例断言配置，不是本批实测。
- 91–192：utility由index+1手工赋值；learned scorer/model/feature/schema均为固定摘要与commitment，没有模型加载或forward。
- 195–303：固定测试身份通过既有Ed25519库构造三个角色的证据，属于正常签名接口集成，不是密码学分析。
- 306–374：定长菜单计时只覆盖认证decision调用，模型训练/编码成本不在此路径。

产品范围：此例可检验消费者资格与决策合同开销，但不证明LearnedScorerContract背后实际数值模型已运行，更不证明全局NDU最优portfolio。

限制：未运行示例、签名或benchmark；未测延迟与吞吐。 示例名称中的authenticated/learned不能转述成真实模型训练或生产资格已过。

## codex-rs/hepta-intuition/examples/fast_gate.rs

Git `b4afc347705666ad795910e1c4d98b10dba95086`；11396 字节；311 行；example_source。

4档固定候选规模的校准决策microbenchmark示例，计时/累计分配只包围decide_calibrated_v3；100 warmup，实际采样2,000/1,000/500/300次。源码使用手工utility与静态scorer合同。

- 27–105：allocator仅记录alloc/realloc累计请求次数和bytes，非live/peak内存；四档门槛是配置。
- 117–202：request clone在计时及allocation快照前；throughput由决策调用延迟总和反推，非包含生成/编码/clone的端到端吞吐。
- 204–311：candidate utility按index固定，model_digest和calibration/OOD均fixture，未调用encoder、head或训练。

产品范围：该门只量化已有候选上决策函数的局部开销，无法作为多模态生成/全局NDU训练吞吐；与authenticated示例的计时范围也不相同。

限制：只读未运行benchmark；没有任何本批实测分配或性能结论。

## codex-rs/hepta-native-gateway/src/organ_request_tests.rs

Git `48740c3c5ffc613b886ac2222d52d4fcc9a89fdd`；2299 字节；63 行；test_or_test_support_source。

1个loopback HTTP public路径回归定义：/api/hepta/runtime请求实际调用只读status organ一次，返回typed adapter状态与默认authority。

- 11–29：观察型RuntimeStateAdapter返回固定test-only版本/代次，AtomicUsize记录调用。
- 31–63：真实本地socket请求和有界response读取，断言HTTP framing、JSON状态与默认authority相等。

产品范围：证明的是status消费者接线测试设计；test-only integrity元数据、运行snapshot代次不是模型执行或参数加载。

限制：未运行HTTP测试或打开网络端口。

## codex-rs/hepta-operations/src/destination_dedupe_tests.rs

Git `26ae0de39fa2525c11f514a4e30cd65125df0fdd`；4146 字节；115 行；test_or_test_support_source。

3个destination dedupe正常数据库合同回归定义：domain行与去重receipt同事务commit，rollback两者一并撤销，重复identity直接AlreadyApplied，payload语义变化返回Conflict。

- 19–56：domain SQL使用apply暴露的同一transaction，commit后重复不会增加domain行。
- 58–92：显式rollback后domain零行，后续同identity可重新Apply。
- 94–115：已应用operation的payload变更不能当相同请求重放。

产品范围：目标端事务去重只约束同SQLite事务内可持久的domain效果；不是对任意外部模型生成或GPU任务的exactly-once承诺。

限制：仅阅源码，未执行SQLite或回归。

## codex-rs/hepta-operations/src/destination_dedupe.rs

Git `96ccaa23824ad352b19aada375e0a3d326983b32`；12020 字节；323 行；implementation_candidate。

目标端SQLite事务去重实现：standalone或owner已迁移pool，BEGIN IMMEDIATE串行判断完整semantic identity；domain SQL使用同transaction，receipt与domain变更原子commit/rollback；每次observe/read重新核语义。

- 27–55：product owner负责精确schema迁移，组件只验证table存在与quick_check；standalone不是默认产品安装。
- 65–148：duplicate完整绑定后AlreadyApplied，查询identity变化Conflict，容量按全部dedupe行保守限制。
- 165–234：DestinationApplyTransaction仅在成功commit后返回durable receipt；调用者必须把domain写放进同一事务。
- 236–315：quick_check不代替语义验证，decode重验identity/semantic/outcome及时间转换。

产品范围：同事务去重可支撑持久调度，但不覆盖外部RPC/GPU执行或任意生成副作用；没有encoder/NDU/数值weights读取。

限制：未执行SQL、migration或测试。 DestinationApplyStart::Apply的disposition枚举不能单独视作已commit证据；需完整commit receipt。

## codex-rs/hepta-operations/src/dispatcher.rs

Git `e37f0ba6bc49f058b9e4a03c18fd064aab2a32ac`；3121 字节；98 行；implementation_candidate。

98行有界source dispatcher封装，batch逐项claim，具体grant解析和effect adapter仍由host提供；dispatch前核destination/worker/owner generation，再调用store final-use授权与执行状态机。

- 15–47：只负责轮询、fencing和持久状态，构造核batch范围，effect/grant依赖外部host。
- 57–75：逐次claim有单独持久操作，整batch并非一个事务；错误传播和已取得lease行为须结合store恢复合同理解。
- 77–98：精确claim匹配后执行final-use授权，不新增权限或绕过store状态。

产品范围：该dispatcher不选择多模态portfolio或运行模型；host effect可扩展，但此文件本身不证明模型consumer存在。

限制：只读源码；未运行claims、授权、effect或测试。

## codex-rs/hepta-operations/src/durable_clock_tests.rs

Git `61e35cc44285cf80fd4b121564d9c602c7e4d305`；5969 字节；173 行；test_or_test_support_source。

4个数据库writer排队与时钟回归定义，claim/精确claim/dispatch在取得写锁后重新取当前时钟；真实future durable frontier仍拒绝ClockRollback，等待期间过期lease不进入dispatch。

- 6–82：先确认future pending，再提交前序writer更新，检查新claim到期时间根据取得锁后的clock计算。
- 84–121：未来持久frontier仍被两种claim入口拒绝，不以排队时钟修正放宽rollback边界。
- 123–173：Unix final-use授权排队至lease过期，返回StaleLease且operation保持Prepared。

产品范围：这些回归保护操作调度的时间与fence；不证明训练任务完成、CUDA执行或encoder状态恢复。

限制：仅静态阅读全文，未执行sleep、SQL、授权或测试。

## codex-rs/hepta-operations/src/durable_model.rs

Git `e7b2eb76abc79cc3e2a8ee7ae08f84e07b094a94`；11631 字节；365 行；implementation_candidate。

durable operation/outbox与目标端receipt的类型合同。逻辑semantic identity刻意排除writer generation；generation/fence约束当前owner。DispatchEffect只有明确NotDispatched允许自动重试，Indeterminate保持独立。

- 12–68：固定容量、attempt/lease/batch界；intent完整语义与final-use绑定分开generation fence。
- 77–211：operation和outbox状态不同，terminal操作只含Applied/NotApplied/Quarantined，lease剩余时间仅saturating观察。
- 214–303：effect三分类、observer证据、backlog及destination receipt，不把dispatch ack自动称Applied。
- 305–365：错误类型保留ClockRollback、StaleGeneration、StaleLease、Authority、Corrupt与Unavailable边界。

产品范围：这里的model是持久操作数据模型，不是神经模型；没有encoder/forward/optimizer/数值checkpoint。

限制：只读类型与标准摘要接口，未执行或分析密码学算法。

## codex-rs/hepta-operations/src/durable_store_tests.rs

Git `32aaac13781003f10cb81ac144d39b4781143f41`；23498 字节；678 行；test_or_test_support_source。

13个持久operation状态机回归定义，prepare原子与多writer幂等、未dispatch lease安全接管、admission后崩溃/ack丢失保留Indeterminate、owner高代接管不重放effect、terminal observer与tombstone GC。另显式挂接4个clock子模块测试。

- 39–143：prepare后ledger/outbox同持久提交，Prepared租约到期可高代接管，旧claim失效。
- 200–420：dispatch admission之后的未知不能自动retry，明确terminal observer证据才settle，高代adoption保留unknown并fence旧observer。
- 422–590：仅NotDispatched可重新排队；GC只删已终态并留tombstone，不清掉未决外部effect。
- 592–678：migration lineage/损坏和cutoff边界回归，query cutoff可饱和但stored value转换不放宽。

产品范围：这些状态保证调度证据的完整生命周期，不保证下游模型真实执行；effect值为固定测试闭包，Applied是observer提交的事实类别。

限制：只读13+4测试的定义，不运行数据库、grant或故障流程。 不同测试的fixture状态修改不是本批真实运行记录。

## codex-rs/hepta-operations/src/durable_store.rs

Git `b26176f600d761225c4f592c4b77c1398baddecf`；68852 字节；1775 行；implementation_candidate。

1,775行source-side durable operation实现：精确迁移准入，prepare/outbox同事务，generation/fence租约，final-use admission先持久dispatching，effect分类、未知恢复、owner接管、observer终态和tombstone GC。

- 74–208：open检查并恢复过期lease；prepare原子写ledger/outbox，semantic identity重复与tombstone保持。
- 247–416：claim/renew在写锁后取clock，安全Prepared租约可重领，attempt/lease/fence单调边界。
- 418–815：消费final-use token并持久dispatching后进入同步effect边界；NotDispatched才回Prepared，ack丢失Indeterminate。
- 818–1072：终态由当前owner generation的observer证据决定，高代接管不重新发送未决effect。
- 1074–1261：观察/metrics是多次read，GC保留永久tombstone；destination receipt桥接只显式检查outcome非零，完整identity绑定需单列核查。
- 1293–1422：恢复对Prepared重排队，对已进入dispatch的租约到期保留Indeterminate；attempt耗尽Quarantined。
- 1484–1775：typed读取、迁移checksum lineage、FK/quick check及checked整数转换；本批不运行数据库或crypto算法。

产品范围：此实现可承载任务证据和恢复，不直接加载模型/encoder或求解NDU；source dispatch/ack/Applied必须与真实科学产物验收分开。

普通功能观察：

- reconcile_destination_receipt（1227–1249）只取scope/operation/outcome进入终态，未在此核destination、payload_digest与receipt.semantic_digest；须与正常调用者合同及已有发现去重后给出最小typed-contract设计。

限制：只读完整源，未执行SQL、effect、grant或测试。 Prepared的batch已claim后外层错误仍由lease expiry安全重排队，不把丢失局部返回自动说成永久未知或重复副作用。

## codex-rs/hepta-operations/src/error.rs

Git `9520ec7619ebf7d383dd8f2f265ccdfa88397d10`；2838 字节；78 行；implementation_candidate。

内存reference operations的typed error枚举与Display映射，分开binding、authority witness、generation、lease/claim、attempt与terminal错误。

- 6–30：错误类型保留正常状态机分支，没有把unknown或stale统一成成功。
- 32–78：逐类型用户错误文本与std Error，无实际effect或恢复动作。

产品范围：接口诊断层，不是模型或训练结果。

限制：仅全文静态读取。

## codex-rs/hepta-operations/src/exact_claim_tests.rs

Git `6b3e97c32b634e9a5f499f8ff04a7a109eebc511`；3469 字节；110 行；test_or_test_support_source。

2个精确operation claim回归定义，interactive caller只取得请求的row，旧排队项不被消耗；显式recover_expired_leases后高代接管并拒绝较低generation。

- 30–62：exact scope+operation选择保持另一个更早queued任务不变。
- 64–110：测试先单独调用recover_expired_leases，再测2→3代接管；不能据此声称claim_operation自己恢复过期lease。

产品范围：精确任务身份绑定保证grant不误用于别的排队任务；此处没有模型数据路径。

普通功能观察：

- 未覆盖exact claim入口在同一长寿命store内独立恢复过期Prepared lease；需要结合product caller是否显式调用recover再判断。

限制：只读测试，未执行sleep或数据库。

## codex-rs/hepta-operations/src/exact_claim.rs

Git `45bdf133b7eaabf59a703f18931fbb8df33c0464`；6730 字节；160 行；implementation_candidate。

interactive精确scope+operation claim实现，写锁后检查clock与Prepared/Queued/eligible状态，取ledger/outbox generation最大值并递增fence/attempt/revision；不消费其它候选。

- 16–65：只对精确row判可领；本入口没有调用recover_expired_leases_tx，非queued直接None。
- 66–130：owner代次最大值fence、attempt上限和checked lease写入同一事务。
- 131–160：commit后再读operation形成返回claim，标识及整数解码为typed接口。

产品范围：精确任务claim是产品调度合同，不运行模型encoder或NDU；可能影响长期存活host的正常重领流程。

普通功能观察：

- 与claim_next的过期恢复入口不同：精确claim依赖caller先恢复或重新open；既有test显式恢复，需核实际Agentd caller是否接上。

限制：仅静态源码；未执行lease到期流程或SQL。

## codex-rs/hepta-operations/src/fault_tests.rs

Git `1beb439d5c2a7833cf0824bc97bad8580da0e14d`；13766 字节；386 行；test_or_test_support_source。

持久数据库故障回归源码，1个SQLite容量原子性测试、1个专用child helper、1个三边界进程退出矩阵。原source把prepare/进入effect/transport ack分开，adopt后未决不自动重发。

- 35–125：原测试对每个pool连接配置一致容量上限以观察ledger/outbox同事务完整性；本批不执行。
- 205–269：child helper仅在专用环境变量存在时走三个固定阶段，effect marker只证明闭包入口。
- 271–386：parent核实际child退出代码与持久状态，ack仍非terminal applied，succession保持Indeterminate。

产品范围：这些是已有数据库/进程恢复测试定义；marker为普通固定文件字节，不是模型forward完成或真实多模态生成输出。

限制：未运行测试、子进程、SQL故障或环境变量场景。 只记录普通工程恢复语义，不提供攻击或漏洞复现。

## codex-rs/hepta-operations/src/ledger_tests.rs

Git `44938e50337d807b3dbe24890e676e9f65d6ab97`；11863 字节；390 行；test_or_test_support_source。

10个内存reference ledger回归定义：dispatch不是终态、current fence observer、精确幂等、非零typed摘要与witness字段绑定、容量和revision耗尽时错误原子性。

- 67–193：transport状态与terminal observer分离；reference clone只检查状态变化/幂等。
- 195–321：reference witness完整语义/过期准入及容量边界，非生产认证替代。
- 323–390：revision上限下所有转移先拒绝，原record完整不变。

产品范围：内存状态机的reference model，不是可训练神经模型；clone不证明冷恢复或权重checkpoint。

限制：未执行回归或密码学分析。

## codex-rs/hepta-operations/src/ledger.rs

Git `e6ed053a86608f30e63c703a6ed6e3cdb049abfd`；11443 字节；342 行；implementation_candidate。

342行deterministic内存reference ledger，bounded records、完整intent或legacy key、严格新owner fence、witness准入、dispatch/Indeterminate/terminal转移和精确幂等。每次变更先advance revision再写状态。

- 17–116：源码明确clone不是持久化测试；prepare和legacy begin的intent差异不混用。
- 118–174：owner handoff只能严格更高代次且非terminal，authority仍为reference witness。
- 176–248：dispatch/unknown/terminal证据各有非零与当前owner要求，终态精确重放不追加revision。
- 318–338：revision overflow返回错误先于业务状态修改。

产品范围：reference ledger不能替代SQLite生产存储、真实冷恢复或模型权重持久化。

限制：全文静态读，未执行状态转移或测试。

## codex-rs/hepta-operations/src/lib.rs

Git `0cbf64b1c0ec7fd1138f0a6671a82eff1d47ebb3`；2743 字节；73 行；implementation_candidate。

crate façade显式同时导出durable SQLite与内存reference实现，编译声明包含exact_claim、destination_dedupe、split_receipt_gate等模块，test cfg挂接exact/fault回归。

- 1–23：文件文档清楚区分reference和production-oriented SQLite，forbid unsafe_code。
- 25–68：DurableOperationIntentV1 alias与reference OperationIntentV1分别导出，不可混为同一schema或模型参数。
- 70–73：exact/fault测试模块在默认test配置接上。

产品范围：operation model是业务状态机，不是neural model；mod/export存在也不证明云后端/多模态训练已接线。

限制：未编译或执行crate。

## codex-rs/hepta-operations/src/model.rs

Git `d952060c81eca0d64d7091ebca928c8740c00ed7`；13592 字节；439 行；implementation_candidate。

reference operation的完整typed intent、访问器、语义身份、reference witness和状态enum，含2个内嵌schema回归。原注释明确witness不是credential，生产effect必须用kernel.authority final-use token。

- 10–148：authority-free intent绑定subject/destination/payload/scope/policy generation/predecessor，不承诺持久存储。
- 151–246：ReferenceAuthorityWitness仅确定性模型证据，逐字段expiry校验不等于认证生产调用者。
- 248–309：reference operation record与terminal类别，legacy begin intent=None明确保留。
- 311–439：固定字段互操作与非零schema回归，未运行或评估密码算法。

产品范围：此处model.rs为业务reference数据类型，policy_generation也不代表训练后的数字参数；无encoder/NDU前向。

限制：全文静态读取，0执行。

## codex-rs/hepta-operations/src/outbox_tests.rs

Git `183884fbb29bd7fa4881292c51fc5f0e83b1053d`；4285 字节；138 行；test_or_test_support_source。

5个内存reference outbox回归定义，claim/ack的generation fence、完整ack幂等、非零输入错误原子性与record容量。

- 29–95：历史ack重放仍核owner generation和同digest，不放行旧claim。
- 97–138：非零payload/ack及bounded capacity，错误不改已领取状态。

产品范围：reference内存队列测试，未证明数据库持久化、远端任务执行或模型generation。

限制：未执行任何回归。

## codex-rs/hepta-operations/src/outbox.rs

Git `1f172748e56e2fdffa403b485ec0145af66a99f8`；15959 字节；444 行；implementation_candidate。

444行bounded in-memory reference outbox，完整operation绑定、旧compatibility无限内存lease和新有限lease分别保留；renew需严格延长且当前generation/attempt未过期，ack重放仍核generation/attempt/digest。

- 14–139：OutboxIntent保留完整operation摘要，enqueue_for_operation拒绝未绑定legacy ledger。
- 141–235：compatibility claim只为原reference调用者；真实claim同代精确期限幂等，过期不同代需更高generation及attempt上限。
- 237–395：renew与ack分开时刻/attempt合同，leased ack不能用无clock compatibility捷径。
- 409–444：legacy内部claim与测试挂接，源码明确无持久性。

产品范围：与SQLite durable store不同的reference实现，不可把内存claim成功当远端产物、encoder状态或权重恢复。

限制：全文只读，无状态执行或测试。

## codex-rs/hepta-operations/src/split_receipt_gate.rs

Git `dd248414b569487f3d41d3064fb1bc41ce9ea962`；6664 字节；201 行；implementation_candidate。

6阶段Cell Split内存顺序gate及3个回归，ArtifactLoaded→ChildStateCommitted→ShadowAccepted→FinalUseAuthorized→GenerationFenced→RouteCutover；每次含重放都要求外部verify，再核同operation/generation/receipt。

- 1–62：源码明确非executor/signer/artifact store/CNS client/durable ledger，metadata本身不是effect证据。
- 64–126：严格next阶段和精确幂等，外部verify义务由owner承担。
- 128–201：三个测试verify用固定true/false闭包，只检验顺序/重复/代次合同。

产品范围：阶段名ArtifactLoaded/ShadowAccepted不能当模型参数实际加载或shadow数值验收；真正loader、forward和持久receipt需另一个owner实现。

限制：未调用gate或外部verify，未执行测试。

## codex-rs/hepta-operations/src/sqlite.rs

Git `44fcc9b8413a4619fa020f301f7d72a793966e68`；1183 字节；28 行；implementation_candidate。

28行SQLite open适配，创建并canonicalize父目录，保留文件名，委托codex_state SqliteConfig的durable evidence pool；将I/O/pool错误映射Unavailable。

- 9–28：只负责路径与既有durable pool接口，不自行创建业务migration/schema或完成模型初始化。

产品范围：durable operations的底层存储打开路径，非模型权重文件loader。

限制：只读，没有建目录、打开数据库或执行项目函数。

## codex-rs/hepta-operations/tests/destination_recovery_binding.rs

Git `5f2cc76f67d4194bb344cb94e6e4b944c66a5004`；14123 字节；404 行；test_or_test_support_source。

6个目标端SQLite资格回归加1个ignored child helper，绑定完整destination/scope/payload语义、cold reopen、逐步历史容量和commit前后进程退出。测试doc明确不构成完整Agentd/远端effect/长期模型资格。

- 1–153：实际目标端transaction API的typed观察/重复合同，scope/destination隔离。
- 155–276：现有语义读取回归与1/16/64/256历史观察；打印性能只是测试设计，不是本批测量。
- 278–337：parent固定30s child deadline，独立进程commit前后两个场景，ignored helper仅由parent启动。
- 339–404：after-commit dedupe不重复counter，before-commit domain与receipt一起rollback。

产品范围：有真实本地数据库/child测试设计，但domain只是counter，且不覆盖模型权重loader或多模态训练效果。

普通功能观察：

- 覆盖DestinationDedupeStore.observe/begin_apply，未覆盖source DurableOperationStore.reconcile_destination_receipt的完整identity桥接。

限制：未运行SQL、child、异常数据或benchmark。

## codex-rs/hepta-supervisor/src/durability.rs

Git `02844664d888f0dae4995f68d0c9c9b98327e8aa`；3307 字节；116 行；implementation_candidate。

共用文件write/fsync封装，故障注入只在test或显式qualification feature启用且thread-local、one-shot；默认product路径调用真实fs操作。含1个单元回归。

- 1–40：注入资格范围与真实file write/sync分开。
- 43–95：RAII清理故障槽，不支持嵌套；默认maybe_fail总Ok但仍实际执行文件操作。
- 97–116：one-shot回归定义，未运行。

产品范围：文件耐久辅助，不生成模型或提供权重加载证明。

限制：未调用文件操作、注入或测试。

## codex-rs/hepta-supervisor/src/durable_publish.rs

Git `520cd7408475663ef49261cbedfa6b7312edb9d8`；5678 字节；170 行；implementation_candidate。

同目录staging原子发布辅助：create_new写入并sync，Unix rename再directory sync，Windows write-through replace；发布前失败清临时件，目录sync失败保持不确定而不报成功。

- 5–62：完整write/sync/rename/dirsync序列和错误语义，不能把rename可见等同durable成功。
- 64–137：Windows UTF16/path约束与同步OS replace，其他平台Unsupported。
- 139–170：Windows路径typed边界和rename失败保旧件两个条件回归。

产品范围：可服务控制面状态发布，不等同模型checkpoint内容正确、模型已加载或训练成功。

限制：只读，未执行unsafe OS调用或文件发布测试。

## codex-rs/hepta-supervisor/src/lease_removal_tests.rs

Git `3b0885bafb74540e64220d6e530492c635db0d7a`；5651 字节；171 行；test_or_test_support_source。

8个observed-exit lease removal回归定义，unlink后directory sync失败只能由同内存witness重试，初始缺失/全新witness/identity或root变化/重现文件均保持拒绝。

- 32–103：成功unlink与sync成功分开，不能由absence重建旧unlink事实；每次重试重新sync。
- 106–171：changed identity、同identity重建、不同root/代次和格式不完整重建均保留原文件且不再次删除。

产品范围：进程生命周期证据与路径缺失分开，不能凭任务目录不存在推断科学执行成功或已停止。

限制：静态阅测试，没有删除lease、注入fs错误或运行。

## codex-rs/hepta-supervisor/src/lease_removal.rs

Git `23e46f3eff2f548882f160a4f37e8dfe08813e5a`；2811 字节；82 行；implementation_candidate。

82行进程lease删除witness，由原per-Agent slot持有完整root+expected identity；只有亲自成功unlink才允许absence上的sync重试，重现文件不删除。

- 1–29：内存见证不可从缺失文件重建，不赋予process authority。
- 41–77：完整root/lease匹配后read，unlink成功先记unlinked再sync，sync失败不伪装ack。

产品范围：用于进程退出收尾，不是模型checkpoint清理或云任务终态推断。

限制：只读，没有执行文件修改。

## codex-rs/hepta-supervisor/src/lease.rs

Git `9bbf6dce42af4e74d6e23f6b20c00c23043e8109`；9236 字节；260 行；implementation_candidate。

260行agent/Matrix process lease文件合同：bounded JSON、typed lifecycle generation距离，same-directory create_new+hardlink防覆盖发布并sync，删除必须与完整expected identity相等。

- 19–99：ProcessLeaseRemoval单独模块，agent lease读取与当前registry lifecycle校验分层。
- 101–154：no-replace hardlink发布和严格删除；directory sync失败仍返回错误。
- 156–248：Matrix lease额外绑定attached generation/binding revision/process incarnation/plane epoch；新写与读取边界需caller配合。
- 250–260：目录同步在Unix是真实File sync，非Unix本函数no-op，不能统一宣传跨平台同等级耐久性。

产品范围：保存的是OS process identity及控制generation，不能作为模型权重checkpoint；Matrix与agent lease清理接口不应推成相同恢复见证。

限制：只读源，没有读现实进程/lease或执行文件操作。

## codex-rs/hepta-supervisor/src/matrix.rs

Git `c62c86d2301a49cccdf21dcfb17beaa468cd7475`；32068 字节；791 行；implementation_candidate。

791行Matrix companion真实控制面：依附健康agent的spawn_generation、绑定完整public Matrix配置与独立incarnation，process spawn/adopt/health/stop/restart/deferred agent action及持久restart预算。

- 45–254：healthy agent后才spawn，真实process获得后再写lease和设置deadline；部分失败只kill请求并return，不能当已观察退出。
- 256–390：cold adoption核agent、binding、release与generation，依据driver Adoption分类，不是仅PID猜测。
- 392–464：agent drain/stop先等待Matrix，stop覆盖drain；已Kill请求fenced记录与真实terminal区分。
- 466–659：tick以runtime.take取得所有权，多处driver/metadata/cleanup的?早退位于put-back628之前；失败可失去slot内runtime观察者，需独立保持owner的最小修复。
- 662–791：bounded degradation与persist restart预算，public binding、incarnation只是控制身份不含模型数值。

产品范围：该process是Matrix消息companion及agent依赖，不是文字/图像/音视频encoder或模型训练；控制plane incarnation不是权重版本。

普通功能观察：

- Matrix tick正常错误路径在take后未恢复runtime；已观察exit后的lease unlink+sync失败也没有ProcessLeaseRemoval等价见证。需与此前F26普通ownership缺口标明同类/新consumer范围，不能把kill返回当退出证明。

限制：完整静态阅读，未启动/kill/探测任何process或复现故障。 未把源中spawn/adopt能力写成现实环境已可用。

## codex-rs/hepta-supervisor/src/robrix_projection.rs

Git `51cdcaaa70a3791a051d73aecbd7f29a2330cf6c`；93614 字节；2566 行；implementation_candidate。

确定性生成 Robrix 控制面 schema、常量、完整语料和清单；逐例核对管理员解码、只读投影解码、Rust 语义校验以及明确声明的 JSON Schema 语义缺口。该文件构造的是接口兼容工件和固定测试数据，不是实际 UI 会话或模型执行。

- 63–99：声明结构 schema 与权威运行时语义校验的职责，以及 selected-process、跨字段、游标、唯一性等非 schema 不变量。
- 101–364：按稳定顺序生成工件并验证语料完整性、固定分支覆盖与尺寸边界；未运行此生成器或 verifier。
- 376–505：请求、响应按各 plane 解码并绑定预期 request/agent/fence/cursor；不能用 schema 单独替代此步骤。
- 612–1504：构造正常及防御性合同语料，覆盖只读 supervisord 方法、Matrix bootstrap/fenced 方法、快照、事件、错误与边界。仅静态读已有语料，未执行或扩充故障复现。
- 1506–1541：逐项标明结构 schema 可通过而实际语义应拒绝的已知类，不把这种差异包装成全等验证。
- 1543–1824：固定身份、代际、审批、房间和事件 fixture；生成的常量同步帧长和自定义 UTF-8 安全文本关键字。
- 1826–2539：schema 构造及严格对象、分支约束、字节长度自定义关键字；健康 registered_agents 仍绑定 roster 上限，属于已有 F18-03 容量审计的相关投影，不另记新发现。
- 2541–2566：规范化 JSON 和标准 SHA-256 工件标识；只核正常接口与字节身份，无密码学分析。

产品范围：控制面 schema、快照、事件和状态摘要不携带新训练数值参数，也未建立 encoder→forward→全局 NDU→权重更新→checkpoint→loader 链。

普通功能观察：

- 固定语料和生成器源码不能证明真实 Robrix 消费者已经执行全部语义校验或完成端到端兼容；此批没有运行相关 tests。
- schema 中 registered_agents 上限与独立 Robrix validate_health 仅检查非零 PID 的职责存在范围差异，归入既有 F18-03 相关消费者边界，不扩大成新的已复现故障。

限制：仅固定 9b849 源码全文静态审阅。 未执行生成器、语料验证、项目测试、H 或真实客户端。 标准摘要仅作内容身份；不做 cryptanalysis。

## codex-rs/hepta-supervisor/src/robrix_protocol.rs

Git `24b63ab47f5f499f887f02451b7fbd32ce21d6d4`；9927 字节；270 行；implementation_candidate。

Robrix 独立只读 supervisord 类型表面；只提供 health、roster、snapshot 请求，明确拒绝管理员 mutation-success 响应，独立校验 envelope、Agent 状态与 Matrix 附属代际。

- 22–77：只读请求构造、非零 request id、版本和 roster limit 校验；From 转换保持字段，不自行替代 validate。
- 79–164：响应按 request id 绑定并递归检查 payload；TryFrom 拒绝三类管理员 mutation payload，但调用者仍需执行 validate。
- 182–239：health 仅验非零 PID；Agent 状态与 control fence 的字段相等、活动 Matrix 附着 spawn_generation、Matrix runtime 字段全有/全无与健康关系。
- 241–270：错误 code 与 message 的长度和既有安全文本合同。

产品范围：控制面观测合同，不是模型 checkpoint 或全模态 decoder 接口；不新增实际训练/推理证据。

普通功能观察：

- 类型 From/TryFrom 是转换入口，合法 envelope 和状态仍由显式 validate 完成；不能仅凭转换成功宣称完成运行时语义验证。
- 本文件没有真实 UI/服务器 I/O 或参数加载器；只读能力分离本身不证明数值模型消费已接线。

限制：仅静态完整阅读，未执行项目或测试。 与 schema 生成器的高基数健康投影范围归入已有容量问题，不重复计数。


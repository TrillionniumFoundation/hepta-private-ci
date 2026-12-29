# Core 每例预算：已见阻断与显式扩展提案

状态：只读源审/接口设计；0 Runtime 修改、0 compiler/VM/native probe、0新预算作业。保留原资格和生产源。本文不是执行授权。

## 1. 已读取的实际路径

源根：/home/qian-qi/hepta-wsp-3b67/native_route_v1/hepta_source。
已保存完整原字的两个文件：

- hepta/hia_agent_buffers.py，8823B，SHA256 e71239529e0900c2efed0cbeecfacb308690de2b46bdcef4f7b122d3bf5695b3。
- hepta/hia_program_runtime.py，30899B，SHA256 db118314608168799a0d2c1210cec04ba38981a329e8da6cf4debcd07b267aa0。

hia_agent_service.py 的已见 _vm_observation 源段明确把 borrowed-buffer 调用传为 steps=10_000_000；其 steps 关键字并不改变这一 borrowed 分支。不是通过在资格脚本传更大的 steps 就能合法提高它。hia_opcodes.py 的已见 validate_execution_observation 亦限制 max_steps≤10_000_000，tick停止须 steps=max_steps+1。两者的原工具渲染片段与来源记录保存在 source_evidence/；这些片段的本地hash只认证片段，不冒充尚未取得的完整文件hash。

原 RN64 protocol d9cc71a4… 中的 context_budget 只展示已使用的 max_candidates、max_memory_bytes、max_model_tokens、max_native_wall_ms、max_total_wall_ms。不能把该一次调用对象当作完整schema的证明；hia_agent_contract.py 完整schema及所有调用点仍需读取后才实现。新 metadata-only H读取请求两次返回 INTERNAL ERROR，未拿到可信job身份；保留原稳定key和请求，不跨环境重跑任何科学任务。

## 2. 明确不足的静态下界

沿已冻 RN64 PRIMITIVES.hia 1f860d09… 的原 helper：
每个有限 f64_add_word 必经 entry 的33个 op 和 finite 的59个 op；
每个 f64_mul_word 必经 entry 的36个 op。
这里不把 call 子函数、block terminator、函数入口、除法、load/store或LDL控制算入下界。

一个完整53×3成功核有82839次add/sub和157092次mul。因此必有
82839×92 + 157092×36 = 13,276,500 个既有Core op tick，
已经超过10,000,000。_Machine.tick/operation/invoke 原字证明每个这些op至少计一tick。

该下界以新核仍调用这些原helper、按冻结全循环走完为前提。若另有优化改变Core，必须新源新审；不能让这个数学事实变成对尚未看到emitter的测量声明。当前应停止在正式预算阻断，不能运行一个必然超出原Core门的full53然后重试扩大预算。

## 3. 建议新字段的明确语义

建议独立研究源码/显式新profile新增 max_core_steps_per_case，值为精确整数，不接受bool、float、科学计数文本或隐式env覆盖。默认 borrowed 值保持10,000,000；原 scalar 默认及原public execute_program上限保持原样。新profile的硬上限建议100,000,000，仅作为审阅提案，须绑定正式协议，不预先认定足够跑完。

高于10M只在管理员明确配置的隔离研究profile、且冻结context和workload身份共同绑定时准入。普通生产profile即使收到该字段也不得获得提高上限的权限。一个字段必须同时经过：

1. 外部 schema、context创建与canonical identity、运行计划/审计记录；
2. HIAAgentService 的所有Core比较调用点，包含正确性/安全/性能对应路径；不只改一个测试driver；
3. borrowed adapter与_Machine，并把实际limit写回ledger；
4. execution observation的profile-aware校验；默认路径仍验证10M，研究路径仅接受已绑定研究上限；
5. selected native owner/观察校验器若接管这些函数，亦须实现同一新合同，否则该profile显式拒绝。不能悄悄fallback到另一个实现。
6. replay/cache身份必须含预算profile和实际limit；旧10M结果不可被当作新100M执行，新limit也不能复用旧请求身份。

资源异常的状态仍是 budget_exceeded/UNKNOWN，绝不变成数值solver的非正pivot或模型REJECT。native-wall、进程CPU/alarm、Coreheap与Coreticks分别记录，新增tick字段不会扩大其它预算。

## 4. source review 和最小工程资格建议

实现前先读取 hia_agent_contract.py 的完整预算对象、service所有 _vm_observation调用点、opcode observation owner接线和原native buffer分配器。之后在独立目录以精确diff修改，保留旧source与已完成原语回执。

新字段的必要工程验证应有实际意义：未提供字段默认10M、普通profile不接受升级、非法类型/0/上限+1拒绝、研究profile精确取限、低limit确定budget_exceeded且ledger为limit+1、completed replay按同profile复用、不同profile/limit身份不混用。低成本计数器夹具可以验证这个新合同，但不能代替full53。该资格另冻，当前未运行。

正式full53调用仅在实际新emitter/field实现静审、完整源码身份、两端三buffer不可别名合同、逐函数有限循环上界和外层资源均冻结后执行。先安排一个 mixed_interior 完整Core和完整native实例作为独立资格；其余11例的后端覆盖应在执行前明列，不得运行失败后删掉例子。完整12例若都做一次每后端，895491个RN调用是静态路径总数，不是它们的Coretick上界，也不是秒数估计。

max_core_steps_per_case=100M 不是“已证明足够”的结论。必须对新kernel可达块与helper的有限循环给保守静态上界，或把100M明确作为会失败封存而不自动扩展的资源合同。外层CPU/墙钟也需root另批；原120s context预算和原primitive耗时不能自动继承为LDL耗时证明。

## 5. 非别名的已证范围与尚缺来源

已读 hia_agent_buffers.py 为每一个外部参数分别创建 _Owner(-index-1, bytearray(...)) 和独立_View；不能从wire提供指针/alias，三个buffer就是三个Core外部root，明确不算Core内部heap。buffer字节上限与workload总量由源单独验证，输入readonly在正常返回后逐字检查。

已读生命周期文档声明native为独立live allocations，搜索也定位runner的逐参数快照文件与mmap入口，但本次 runner.py 完整相关块读取失败，尚不能把文档声明提升为本次完整native分配器实现审计。准备清单将此列为正式full53执行前的来源门，而不是执行probe或凭空给出地址独立保证。

数值参考中的全buffer SHA比较是程序结果资格。它不证明通用内存别名安全、异常期间事务原子性、球约束、模型质量、部署或自动采纳。

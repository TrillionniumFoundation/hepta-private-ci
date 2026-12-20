# HIA 原操作恢复与 NDU 前向、伴随计算的后端映射

## 结论

原操作 **ndu-action-ticket64-512-native-core-v1 / x230 / 1a292b85262-774e-bf84 仍为 UNKNOWN**。本次只审阅已有记录、固定版本源码和会话公开工具元数据，没有调用 H、重启操作、修改配置、执行模型或写入 Git ref。当前可辨认的原身份观察入口是 process_status 和 process_read；它们不要求客户端提交 process digest。能否读回原作业、读回什么终态，必须由以后实际观察决定。

不能把公开响应中的 **b0344d72b039517d442896e01efcbf2489aff38c5e08a961df2ad27c43579e8b** 当成 process_start digest。它绑定的是 HIA worker 请求；进程层 digest 另行绑定完整启动参数。所审原记录没有提供后者的完整接纳凭证或完整启动参数。公开 process_list / process_list_page 也不导出这个 digest。

当前源码确实有保留原 HIA owner 并观察原作业的实现，但其接纳条件不能省略：原工具、完整原参数、持久 owner、已审 catalog 和原权限都必须吻合。本次 runtime 快照的当前及历史保留 catalog **均不含原 61325a… catalog**。因此不能凭“存在同 key 重试机制”宣称当前服务已可恢复这一个旧操作。源码版本也不等于实际部署版本。

HIA 对本项目有明确用途：有界整数动作分配、预算和掩码、字节输入输出、显式状态转换以及特定程序的验证。所审 Core/native 合同没有直接提供 F32/F64 张量、tanh/softmax、自动微分、任意精度有理数或 GPU 算子。当前 NDU 实现仍依赖外部数值后端；语言、编译对象或程序等价性证书本身不构成多模态训练、模型质量提升或全局最优性的证据。

## 1. 固定版本和审阅范围

| 对象 | 本次固定身份 | 说明 |
|---|---|---|
| hepta-runtime | 818d86257d05f859e81ceff25f2f86e8f78e9d4c | 本次读取 main 得到的不可变快照 |
| Hepta | e3ff51605c1bb3cdfce11f734d9b73096b1fa20b | 独立读取的 main 快照；不假定与已装 Worker 配对 |
| 原研究记录 | hepta-private-ci 的 c25b24cba39e7d931f5129375674229971a2ab15 | continuation_20261217 下的原记录与既有源 |
| 会话工具 | PUBLIC_TOOL_CONTRACTS.json | 只保存 ALL_TOOLS 元数据；没有调用这些工具 |
| 本次作者行为 | 静态文本审阅、元数据和不可变 Git blob | 无 AST、import、编译、科学执行、H 调用、ref 写入 |

SOURCE_PROVENANCE.json 给出全部复制原件的本地 bytes、SHA256、Git blob 与来源；READ_LEDGER.json 区分完整字节读取和实际审阅的函数、行段。此项不增加 main 全仓语义覆盖统计。先前能力摘要仅作历史背景，下面判断来自本次固定源码。

## 2. 原 UNKNOWN 究竟证明了什么

原 NATIVE_ATTEMPT_OBSERVATION.json 记录初次 accepted，随后原作业读取返回 FileNotFoundError，且相同请求的观察返回 HIA_OPERATION_UNKNOWN。CORE_ORIGINAL_OBSERVATION_4.json 仍保留同一 host、job_id、request_sha256 和 null report_artifact，并写明没有使用新 key 或替代操作。accepted 不是完成证明；远端目录当时不存在也不能重建程序是否曾执行及其业务效果。

| 原记录 | 能支持的结论 | 不能支持的结论 |
|---|---|---|
| core_initial | 已返回原作业身份与 HIA request digest | 程序已成功接纳或完成执行 |
| core_original_read | 当次只读观察得到目录不存在的原始错误 | 原操作没有产生过效果、已成功、已安全重跑 |
| core_same_request_observation / observation 4 | 原身份继续 UNKNOWN | 当前 native 内核已通过 512 cases |
| objective / cost 等已完成记录 | 对应辅助 artifact 的上传完成 | core 作业完成或整个 native 流程完成 |
| ORIGINAL_CONTRACT_RECOVERY | objective、cost、target、compiler、proof 的旧进程读回 | bf84 core 作业已恢复 |
| 旧 grid64 recovery / retirement 记录 | 另一个 job 1a28c4d8990-774e-720c 的观察与拒绝 | 本次 bf84 的终态或退休资格 |

原目录的十个已发布文件均已取回并检查身份相关内容，没有发现 bf84 的完整 ProcessStartParams 或其进程 digest。完整原 HIA tool/body 也未由这些响应记录单独给出，不能从 key 名含 core 推测它的工具名。

原 workload 的既有说明是 80,713 ASCII bytes，超过原 artifact profile 的 65,536 inline characters，且该请求被拒绝，未通过它保留 workload。原 path capture 另受已配置目录、最大 8 MiB 和禁止符号链接的约束。本审阅不更改这些合同、不拆分来绕过 inline 上限，也不把其他后端的机器码/栈上限与这项文本输入上限混为一谈。

原始证据位置：originals/hia_action_ticket64_v1/；完整错误原文保留在原文件中。

## 3. 两种 digest 与四种身份不能混用

| 名称 | 绑定对象 | 本案状态 |
|---|---|---|
| HIA request_key | 工具层持久请求键；工具名也参与 owner key | 原 key 已知 |
| HIA request_sha256 | schema、tool、arguments、profile_sha256、catalog_sha256 的 worker 请求 | b0344d72… 已知 |
| job_id | 原持久进程身份 | 1a292b85262-774e-bf84 已知 |
| process request_digest | executable、args、host、cwd、env、stdin、timeout、nice、CPU quota、memory limit 的完整绑定 | 所审原记录未提供 |
| operation_id / request_start 的内层 request_id | 另一个异步观察 API 签发的身份 | 不能代入 HIA request_id 或 job_id |

runtime 的 [prepare_request，1058–1116 行](https://github.com/TrillionniumFoundation/hepta-runtime/blob/818d86257d05f859e81ceff25f2f86e8f78e9d4c/src/mcp/hia_provider.rs#L1058-L1116) 构造 HIA worker 请求和工具/key owner；[operation，2072–2087 行](https://github.com/TrillionniumFoundation/hepta-runtime/blob/818d86257d05f859e81ceff25f2f86e8f78e9d4c/src/mcp/hia_provider.rs#L2072-L2087) 先用进程 digest 核对原 job，随后只向 HIA operation 导出 worker.request_sha256。这直接说明两个字段不是同一个对象。

进程绑定字段及序列化位于 [jobs.rs，1897–1947 行](https://github.com/TrillionniumFoundation/hepta-runtime/blob/818d86257d05f859e81ceff25f2f86e8f78e9d4c/src/mcp/runtime/jobs.rs#L1897-L1947)。不能用当前 profile、当前 Python 路径、推测的 cwd/env/timeout 补出旧 digest；那将构造另一组参数。已有摘要和 profile artifact 不等于原完整 HiaWorkerProfile，更不等于完整启动凭证。

## 4. 正常恢复入口与接纳边界

| 入口 | 对原 bf84 的作用 | 必须保留的边界 |
|---|---|---|
| process_status / process_read，host=x230、原 job_id | 按已知原身份观察终态或完整流；是最直接的公开只读路径 | 可能继续返回原始错误或未知；无调用发生于本审阅 |
| 相同 HIA 工具、完整原 body、原 key | 已保留且兼容的 owner 会观察原进程 | 不是仅凭 key 的状态 API；缺 body/owner/catalog 不能保证进入观察路径 |
| operation_start 包裹 process_status/read | 可为一次只读观察保留原生返回字节，并由新观察 operation_id 取回 | 白名单没有 HIA 任意调度；观察任务不能解释成原科学任务重启 |
| process_list / process_list_page | 查原作业清单投影 | 只有创建时间、模式、host、id、launch_state；无 request_digest |
| hia_slot_status | 若对应源码版本及 profile 实际提供，可观察部署槽位 | 与原作业终态不同；不能据 present/absent 判定 bf84 成败 |
| process_retire_unobserved | 满足严格条件时，只建立原身份未来执行 fence | 不是完成恢复；历史业务效果仍 UNKNOWN；本次没有所需进程 digest 或资格证据 |
| request_start/status | 仅 host_list/host_health/effective_config 三种发现操作 | 不能用来任意查询 HIA 请求 |

[jobs.rs，4935–5007 行](https://github.com/TrillionniumFoundation/hepta-runtime/blob/818d86257d05f859e81ceff25f2f86e8f78e9d4c/src/mcp/runtime/jobs.rs#L4935-L5007) 显示 status/read 从原记录读取进程绑定，调用者只提交 host/job_id。其公共结果不保证导出完整原启动凭证。清单的五字段投影在 [5321–5382 行](https://github.com/TrillionniumFoundation/hepta-runtime/blob/818d86257d05f859e81ceff25f2f86e8f78e9d4c/src/mcp/runtime/jobs.rs#L5321-L5382)。

同 HIA 请求路径存在两种实现。legacy 分支先 observe_request，尚无 owner 时仍有首次创建分支；selected 分支先读取完整原 FrozenOwner。不能把调用同名工具普遍称为“纯 status”。[hia_provider.rs，2178–2261、2304–2442 行](https://github.com/TrillionniumFoundation/hepta-runtime/blob/818d86257d05f859e81ceff25f2f86e8f78e9d4c/src/mcp/hia_provider.rs#L2178-L2442) 明确保留不完整报告、绑定不符、观察失败和原作业不可用的 UNKNOWN。原 owner 早于完整 release binding 时，2367–2370 行拒绝以新 release 替代。

[FrozenOwner，73–98、175–186 行](https://github.com/TrillionniumFoundation/hepta-runtime/blob/818d86257d05f859e81ceff25f2f86e8f78e9d4c/src/mcp/runtime/hia_release_owner.rs#L73-L186) 保存完整 prepared 参数并核对原 tool/body 和观察权限。此内部持久结构的存在不意味着公共 HIA response 已导出这些字段。

退休入口另要求 exact full process digest、相同 host/job、launch_unknown、Operator 模式和非 system_jobctl；[jobs.rs，5181–5197、5284–5294 行](https://github.com/TrillionniumFoundation/hepta-runtime/blob/818d86257d05f859e81ceff25f2f86e8f78e9d4c/src/mcp/runtime/jobs.rs#L5181-L5294) 明示不改原 JobRecord。本案既不能把 b0344d72… 代入，也不能推测原任务符合其他条件。

### Catalog 兼容性是实际缺口

| catalog | 固定值 |
|---|---|
| 原作业 | 61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8 |
| 当前默认源码 catalog 原始字节 SHA256 | 6b6800f9033d8f1e54438b241be86f747f9cb2597258a14fbc478f0eec5b5e18 |
| 当前 c703 编译变体原始字节 SHA256 | 5fa3f5dd168df0eb4c3017df5326d916da0983ccc70c9ad2f4d862bb9913ca68 |
| 默认源码保留的五个历史 catalog 前缀 | ef8811bb、ecbaecaa、96718468、4a5af01c、ebe67b7b |

[hia_contract.rs，122–215 行](https://github.com/TrillionniumFoundation/hepta-runtime/blob/818d86257d05f859e81ceff25f2f86e8f78e9d4c/src/mcp/hia_contract.rs#L122-L215) 的封闭选择中没有原 61325a…；c703 分支也不能据默认保留列表获得额外接纳。RECOVERY_BOUNDARY.json 保存全部完整值。这是源码兼容性判断，未对在线服务版本作推测，也没有修改 catalog/profile 来恢复旧任务。

### slot_status 不是 job_status

默认 catalog 列出十二个 HIA 工具，新增 hia_slot_status；本次会话可见元数据只列出原十一项，没有它。两者必须分别报告。

当前源码的槽位观察返回 present、generation/epoch、active_artifact、context、in_flight_leases；同 key/body 重放原快照，新 key 才形成新快照。它不取得 lease，不授予 adopt/execute 权限，Typed workspace/complete pipeline profile 仍拒绝相应执行范围。实现见 [hia_agent_service.py，2951–3041 行](https://github.com/TrillionniumFoundation/Hepta/blob/e3ff51605c1bb3cdfce11f734d9b73096b1fa20b/hepta/hia_agent_service.py#L2951-L3041)。即使将来它可见，槽位存在与否也不能证明 bf84 的原始业务效果。

## 5. 当前实际 NDU 运算与 HIA 支持矩阵

这里的“缺失”限于所审 Core v9、直接 native API 和已声明 profile；不宣称所有未来语言扩展都不可能实现。

| 运算 | 现有项目实际要求 | 本次 HIA 合同核验 |
|---|---|---|
| 动作票据、合法动作、预算、STOP | 有界整数、比较、分支、显式分配和状态转换 | Core 有相应整数/布尔/字节基础算子；仍须核溢出、量化、原输入和实际执行资格 |
| 保存和传递 F32 words | 字节不变、布局和范围核对 | 可表达字节操作；保留 bits 不等于获得 F32 算术语义 |
| 初始 memory adapter | 4×768 embedding 经四个线性层及 tanh，拼为 16 维 h | 无直接张量、F32、linear、tanh 操作 |
| policy forward | 5×22 线性头、1.5·tanh、5-way softmax | 无 F32/F64、exp/tanh/softmax 内建或 AD 合同 |
| 多模态 heads 与状态 advance | F32 矩阵乘法、激活、拼接、反馈和 codec | 部分字节 codec/控制可另做整数实现；完整模型数值前向未在 HIA 后端闭合 |
| NDU 局部值 | 归一化概率、均值/方差、单调三次逆解 | 现有实现依赖 binary64；HIA 没有现成对应数值算子 |
| 递归伴随与共享头 Jacobian | child/weight/logit/profile 梯度，组质量和条件 law 两条链，进一步收缩共享参数 Jacobian | 无自动微分或上述浮点 Jacobian 后端；仅有整数控制流不构成该实现 |
| 精确接受与区间证书 | Fraction、任意精度整数、完整有理质量、80-bit 等网格包围 | 现有固定宽度整数不是这些算术的直接实现；多字实现需另行开发和验证 |
| 跳跃/停止/成本 | 离散事件可计数；连续 hazard、效用和风险项另需数值语义 | 可承载有限事件和计费协议；没有自动推出连续时间生成器、跳跃积分或 HJB 解算器 |
| 训练更新 | Torch autograd 或手写数值梯度，更新参数后重新验收 | HIA 程序/机器等价性只覆盖指定语义，不认证 NDU 提升或模型最优 |
| GPU / Colab / Kaggle | 实际张量计算及设备运行合同 | 本次六个 build 选择是 CPU 标量/对象后端；未发现 GPU 张量、设备 ABI 或 autograd 调度合同 |

Core v9 的完整类型清单是 bool、buffer、chain、i16/i32/i64/i8/isize、mutbuf/readbuf、u16/u32/u64/u8/usize、unit，共十六种；目录有五十四条整数、布尔、资源、字节内存和调用指令，没有浮点类型和 exp/log/tanh/softmax/AD 指令。见 [opcode catalog，133–144、1206–1324 行及 instructions 数组](https://github.com/TrillionniumFoundation/Hepta/blob/e3ff51605c1bb3cdfce11f734d9b73096b1fa20b/docs/hia-opcode-catalog.v9.json)。unit 是程序类型名，不能据此声称实现了物理单位分析。

[hia_program_native.py，34–62、691–754 行](https://github.com/TrillionniumFoundation/Hepta/blob/e3ff51605c1bb3cdfce11f734d9b73096b1fa20b/hepta/hia_program_native.py#L34-L62) 给出固定宽度类型及封闭的 native imports。外部 ABI 是标量或明确的同步 borrowed-byte pointer/length 入口。borrowed-byte ABI 没有 dtype、shape、stride、device 或 VJP 合同；它仍要求调用者提供存活且尺寸正确的内存。见 [hia_native_byte_abi.py，1–115 行](https://github.com/TrillionniumFoundation/Hepta/blob/e3ff51605c1bb3cdfce11f734d9b73096b1fa20b/hepta/hia_native_byte_abi.py#L1-L115)。

当前 Core API 已有六个 build backend：native、selfhost、aarch64-direct、macos-arm64-scalar-object-hosted、android-arm64-scalar-object-hosted、complete-pipeline-source-object。旧摘要中的“五个”不再完整。其描述明确区分编译对象、安装资格、native execution 和 refinement；execute_core 调用的是参考解释执行器，不能因 API 名称而称为 native。见 [hia_core_api.py，5–26、122–173 行](https://github.com/TrillionniumFoundation/Hepta/blob/e3ff51605c1bb3cdfce11f734d9b73096b1fa20b/hepta/hia_core_api.py#L5-L173)。

## 6. 对照项目源码，避免把不同实验合并

### 固定 embedding 的实际 forward

neural_media_model.py 的 79–104 行实现 initial、policy、head 和 advance。initial 使用保存的 (4,768) embeddings，而不是新调用完整大 encoder；文本 head 使用初始 memory 的具体规则由实际 tree 调用链规定。该模型有 827,123 参数，不能称为已完成训练的全模态大模型。

promise_cohort_caller.py 的 257–296 行加载原 bank/checkpoint、实际 build_with_promises，再在生成结束后评分和比较；352–353 行检查模型权重不变。原始 RESULT 的已接收数据写明 22 棵树、1,672 head outputs、198 reference policy calls、0 次物理生成中的通用递归 evaluator 调用、0 新 entropy 调用、weights_updated=false。OBSERVED_NDU_SCOPE.json 精确记录其原文件针和所读字段；这是已有结果的静态接收证据，未重新运行 forward。

因此这项实际 forward 证明固定小模型、固定 embedding、保存 controller 和物理 law 的相容性；promise 附着于事件不等于已实现在线 NDU 参数训练。原 REVIEW 成文时 science 尚未开始，那个时间性说明作为历史原件保留，不能用它覆盖后来已接收的 RESULT。

### 保存节点 F32 查询与训练不同

原 validate_index3.py 的 582–621 行从已保存 state_f32_hex 构造张量，在 torch.no_grad 中调用 model.policy，再计算 Hamilton/fine64 law。该路径不调用 initial/head/advance，也不做 autograd。源文件中其他训练函数的存在不证明该查询任务调用过它们。

neural_media_model.py 的 733–759 行确有一个外部 Torch 训练提案：soft_partition → torch.autograd.grad → 裁剪更新。其 loss 和调用条件必须单独验证，不能与 NDU 精确 policy 搜索或实际 T 互换。当前 HIA 编译接口没有承接这条 Torch autograd 链。

### NDU 伴随确实需要数值链

exact-real v2 的 optimize_two_stage_ndu.py 65–140 行计算
\(R=h^{-1}(E[X]-\alpha \operatorname{Var}X)\)，其中 \(h(y)=ay+by^3\)，再用 \(h'(R)=a+3bR^2\) 给出 child、weight、logit 和 profile 导数。167–228 行在有限 DAG 上累计所有用途的伴随，并明确共享神经参数仍需要进一步 Jacobian 收缩。

411–419 行对组内叶概率的灵敏度同时包括：

\[
\frac{\partial R_{\rm outer}}{\partial W_g}
+\frac{\partial R_{\rm outer}}{\partial R_g}
 \frac{\partial R_g}{\partial \mu_i}.
\]

第一项是组质量变化，第二项是组内条件 law 变化，不能只保留其中一项。422–451 行把该灵敏度与共享两阶段 softmax 的 Jacobian 相乘；533–551 行另以精确有理 law 和递归区间进行接受判断。这些是明确的数值与证明义务，现有整数 opcode 目录没有自动提供它们。

## 7. HIA 可以承担的实现边界

合理的下一层接口应把数值后端、控制层和研究验收分清职责，并给每次传递的数据绑定版本与精度。这是架构建议，尚未实现的新接口不能写成能力现状。

1. 外部 Torch/数值后端计算 encoder/adapter、policy/head、递归 utility 和共享参数梯度，并保留 dtype、布局、设备、精度、误差和资源预算合同。
2. HIA 有界内核可接收明确量化的票据、掩码、剩余预算和动作成本，执行整数控制并产出可核的事件记录。必须逐项规定缩放、舍入、溢出、拒绝条件和同一输入下的语义。
3. 数值后端将动作作用于真实状态转移；jump/reset/STOP 的转移和成本在协议中显式区分。HIA 的程序类型或分支本身不会证明这些建模假设。
4. 独立接受器对候选的原约束、递归 NDU、字节和资源证据进行验收。编译优化的等价性与训练参数更新后的质量改进是两项独立判断。

[hia_agent_service.py，575–587、2700–2725 行](https://github.com/TrillionniumFoundation/Hepta/blob/e3ff51605c1bb3cdfce11f734d9b73096b1fa20b/hepta/hia_agent_service.py#L2700-L2725) 要求特定 checked execution 对改变后的 Core 另证相对真实 baseline 的 behavior_equivalence，不能通过删除 objective claim 取消。提高 NDU 通常会改变 policy 行为；这类学习更新不能伪装为等价编译优化。若参数作为程序数据变更而 Core 未变，Core 等价证书同样不自动验证新参数的质量。

## 8. 本次闭合与仍开放的事项

本次闭合的是：两种 digest 的来源区别、公开观察入口及其限制、当前 catalog 不覆盖原版本、slot/job 的区别、当前六后端清单、实际 NDU 算子与整数 HIA 能力的对应关系，以及有限程序验证和训练验收的边界。

仍开放的是：

- bf84 的原终态和完整进程凭证；当前证据不足以把 UNKNOWN 改成成功、失败或“从未运行”。
- 当前实际部署是否支持原 catalog、是否保存完整原 owner；固定源码无法替代这一观察。
- 512-case 原 native 路径的接纳与执行证据；原 core UNKNOWN 和 workload inline 拒绝均保留。
- F32/F64 张量、梯度、任意精度验算以及数值误差合同在 HIA 后端的实现和资格验证。
- 全模态大模型的训练/泛化、实际随机源、连续时间/跳跃建模和全局最优性；本审阅不增加这些结论。

本包不包含可自动启动科学任务的 PROCESS，不写 CURRENT，不执行任何恢复操作。后续只能基于原身份和明确正常观察结果更新状态。

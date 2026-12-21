# B51 固定树全文审阅：客户端生命周期、子代理与模型上下文消费者

## 结论与证据范围

本批固定在 `9b849ab60cb26677831b3fcac409317093e9585e`、tree `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。50 个源码文件、623554 字节、17535 行已经逐文件完整阅读。原 127 段计划中两段工具显示明确截断，保留为零信用；两个新身份替代段完整显示后，实际 ledger 共 129 条、127 条完整、2 条拒绝。每个新路径仅计一次，未将 fetch、搜索命中或上下文片段当成全文审阅。

另外完整显示了 16 个跨批次/消费链片段，涉及 10 个精确源对象。这些只支持功能判断，新增路径信用为零。全部记录保留原字节和行范围。B51 没有执行 Rust、Python 项目、测试、模型、H、native 或科学工作，没有修改原源码、Git ref 或 ROOT 工作树。完整文档现通过正常 immutable Git create→full fetch 保全；本作者没有把它们写到本地，`local_exact=false`。

正式验收仍是 ROOT B36：固定树1793、DD25快照1795。B50作者候选2493加本批50后，固定候选2543；DD25候选经过原四个 prompt 变更的明确排除/替代关系为2543。B37–B51尚不能算ROOT正式接受。当前main曾推进到7e606，本批没有自动转移其覆盖。全仓12636路径中仍有10093个未计完整阅读；此前25条原分类未决保持不变，不能把部分分类表当精确类别余额。

## 三项有具体消费链支持的普通功能缺口

### F51-01：公开 shutdown 的计时与所有权合同不完整

`codex-rs/app-server-client/src/lib.rs`（blob `9be31a89278ac77d67d488bf9f45f6e1905796bb`）583–617 行和 `remote.rs`（`7935dbe2ce86c2f3760e39380b389f637246e0e3`）1076–1105 行都先等待 bounded command channel 的 send，然后才启动 response/join timeout。因此“bounded shutdown”的现有45秒或5秒计时不覆盖最前面的入队等待。最终等待 worker 的分支还只识别 timeout 的外层 Err，没有分别处理正常完成与 JoinError。

in-process worker 在 lib.rs 327–432 行真实拥有 raw handle；B50的 `codex-rs/app-server/src/in_process.rs`（`4efbf17c895ca6411d720d97ad9e41cc12f0f01f`）274–362 行显示该 raw handle 自身也在计时器外等待 Shutdown 入队，并持有更内层 runtime JoinHandle。这补全了 B50 F50-02 的公开消费者，不能把同一入队遗漏重复统计为两个独立根缺陷。

原快照中的早期观察曾把 `??` 提前返回列为待核方向。读完下层后应收紧：当前 raw shutdown 无论正常等待还是主动 abort 分支都返回 Ok，不能仅凭上层 `??` 声称已确认活任务泄漏。remote 的现有普通回归还要求已正常退出的 worker 可以被容忍。最终建议以“命令入队纳入既有 deadline、完整消费 join 结果、明确取消后的 owner”三项为边界，不改原时间、权限或正常退出契约。若只 abort 门面 worker，而把 raw runtime handle 随栈丢弃，不足以承诺整个内嵌服务已停止。

源码与窄回归设计见 `FINDINGS.json` F51-01、`FUNCTIONAL_FOLLOWUPS_ZH.md`；这里没有负载复现、历史泄漏证据或对 ROOT timeout 的根因归属。

### F51-02：bounded remote 初始化缓冲的容量检查发生得太晚

remote.rs 563–617 行在 `initialize_remote_connection` 成功返回后才检查 `pending_events.len() > capacity`。该 helper 的1273–1416行没有接收容量参数，却将初始化期间的普通通知和合法服务端请求分别 push 到临时 Vec。于是 bounded 模式的事件数量配置只约束握手完成后的交接，不能作为握手期间临时积累的数量上界。

应把可选容量传入 helper，并在两个 push 之前执行同一准入检查；保留 unbounded 模式的原意图、初始化协议顺序、身份校验、既有错误类别、末端 postcondition 和原 deadline。普通回归可以覆盖恰好容量、下一件普通事件被拒、两类事件保序，不需要任何网络/攻击复现。该结论不是观察到OOM，也不把单帧大小或10秒响应等待误称总事件数量上界。

首次 Initialize send 和末尾 Initialized send 位于 helper 的 response timeout 之外，是本次记录的计时范围事实；未额外作为重复缺陷编号。

### F51-03：子代理清单单独变化时，持久快照先于模型可见文本更新

这条链已经读到真实 producer 和 sampling consumer：

- `core/src/agent/control.rs` blob `1be48e82e127dee9bad6e31c134585bbaca3a98b` 471–491、769–810 行，从当前 live thread-spawn edges 生成排序后的可见清单。
- `core/src/session/world_state.rs` blob `af01e0da3e551c0fede5584ddf352ab5b698fcb0` 70–77、192–207 行，每步重新计算并装入 EnvironmentsState。
- 本批 `context/world_state/environment.rs` blob `7a1edd68c6ead7d0864952e28db841421bbce1f0` 89–154 行，把 subagents 保存进 snapshot，却在差分触发谓词中只比较日期、时区、network、filesystem和环境更新，遗漏 subagents。
- `session/mod.rs` blob `5bdd0b54c0ac7c1ca98edbfaf901630df7528545` 3522–3554 行，从同两份快照生成模型 fragment 和持久 patch；即使 fragment 为空，仍保存新的 baseline/patch。
- `session/turn.rs` blob `cc1997a810846dd6c7607685f437e53210dc7576` 578–613 行，在下一次 prepare/run sampling request 前调用上述记录过程。

因此，在其他环境字段保持不变、只有清单增删改的普通条件下，没有该环境差分进入对话历史，而持久快照已经记录新清单。这不是所有代理列表 API 都坏了：list_agents、工具回复仍可提供清单；也不是权限/注册失败。问题是同一被声明为模型可见 world-state 的字段，producer、snapshot、rendered history 三者不一致。

最小修复还需明确 Some→None 清空表示。只补 `current.subagents != previous.subagents` 不够：258–266行对None省略整个标签，旧清单仍没有明确撤回。建议在不改变原列表可见性和环境兼容规则的前提下，定义空清单片段，并用三种正常转换和未变不重发的测试覆盖。未执行这些测试。

## 其余47件及相关路径的实际语义

客户端门面确实接入原 in-process MessageProcessor，并将请求等待与事件持续消费分开。其 unbounded 事件队列有明确保序/避免消费者停读堵住响应的原注释；这不是固定内存预算。path.rs 的 opaque Path 类型提供跨平台字符串操作，不等于所有下游本机文件 API 已获得跨平台路径能力。

多代理 V1/V2 普通处理器真实调用 AgentControl：spawn、followup、queue-only message、interrupt、list、wait 都有各自的普通生命周期合同。完整4668行多代理测试包含真实session fixture以及注入事件的受控测试；这些既不是本次实跑，也不是多模态模型训练。interrupt返回的先前状态或请求成功不等于操作系统任务终态；wait的clamp/timeout只覆盖其具体等待阶段。原Linux ignored用例保持原状，没有将其计为通过。

V2冷加载通过既有 agent config/role/path 恢复会话与模型配置；本批没有发现由这些接口加载研究数值θ或训练checkpoint的代码。multi_agents_common的model catalog、provider、reasoning、tier与role继承关系也不应被改写成数值模型训练接通。

extension_tools.rs提供真实ToolAdapter到extension Call的生产通道，携带history、模型名、truncation、turn/env上下文；Weak emitter避免额外延长session生命周期。该文件155–160行对无法转为当前平台AbsPath的环境URI直接跳过filesystem context，并有TODO。这说明文本环境展示与extension文件消费仍有平台边界；本批只记录，不宣称所有URI传输已统一。ImageGeneration测试使用固定路径结果，不是四模态joint NDU执行证明。

world-state模块的typed snapshot、稳定section ID、unknown/absent恢复和retained-fragment匹配是上下文持久化机制。Managed developer instructions保留原token预算与错误；工具列表有具体描述长度/总文本预算；context-window或token预算并不等于CPU、显存、codec费用。原人格、协作模式、插件提示等测试均只作为静态意图，未把“有类型/工具目录”计作资源已健康可用。

## 与全模态NDU目标的关系

B43已核的研究小模型已经在每个物理叶产生完整四输出，并用mean/min联合质量评分，至多两次refine；本批不回退成“没有联合输出”。其bank预编码embedding+mask初值、adapter/fullθ优化与真正基础encoder端到端训练仍需区分。原文与精确数值源映射见 B43 `GOAL_CHAIN_ADDENDUM_ZH.md` blob `88000224068844965fc78577c296f2839c7e0ddd`，B50延续边界 `bf48e38f66cb0c24818de17664c8a32f13456a39`。

B51覆盖的是实际产品客户端、agent与模型上下文消费面：它证明了原会话/工具线路确实存在，并找出三项应修的普通功能问题；它没有给出Python递归NDU、真实codec质量、数值权重、Hepta neuron/cell或HIA后端之间的新一致性证明。下一条集成需要明确adapter：输入编码/状态充分性、完整四输出的共同law、同一成本与停止语义、数值权重的加载/回收身份、forward与adjoint对应、实际runtime消费和失败可观察性。不能因为WorldState、model字符串或工具schema存在就宣称这些接口已经实现。

## 最小后继和未完成项

本批三项只交设计，没有生产postimage。F51-01要与B50 F50-02合并修责任边界，F51-02独立修临时容量，F51-03修模型显示与持久状态一致性；ROOT保留唯一实施/测试调度。现有失败、UNKNOWN、历史截断以及正式/候选差异全部保留。

下一固定菜单50个未读路径、681650字节，身份见 `NEXT_SCOPE_PLAN.json`（blob `5bdb215c31a19b9a79647c6f921a7b2ad34a7828`）。重点是HNMF/Bellman参考实现与真实consumer区别、上下文消息转换、学习/目标/资源二进制证据注册。该菜单仍为计划，尚未给B52全文信用。任何普通完整性校验只用于字节身份，不研究密码学弱点。

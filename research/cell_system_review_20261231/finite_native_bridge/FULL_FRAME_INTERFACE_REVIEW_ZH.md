# Bulk HIA 完整输出帧：原接口与下一资格边界

## 审查结论

固定 Hepta `4959d90065628ef211531e7272e74d4f980d11b3` 已有返回全部外部缓冲区字节的正式路径：`OwnedSlotLeases.invoke` → 原 service 的 `_invoke_lease_body` → 原 disposable runner 的 `capture_buffers=True`。无需新增 HIA 指令、修改 VM、读取已删除临时文件或把调用者提供的统计量当成认证结果。

当前新 bulk 三用例数值请求已派发，但原执行服务观察通道出错，终态尚未核到。此文只作源码审查，**没有第二次科学派发，没有 adopt 或 owner/frame 调用**。已经通过的 compile-only 也不替代该数值请求，更不替代后续完整帧资格。

## 1. evaluate 的边界

[hia_agent_service.py](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_agent_service.py) 的 `_hia_evaluate` 使用原 frozen workload 跑两个 reference 角色和两个 native 角色。在本协议的 3 case、0 warmup、1 repetition 下，计划上限分别是 6 reference case 和 6 native call。

[hia_agent_runner.py](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_agent_runner.py) 的普通批次会核对 child 报告与进程终止后原 backing files 的完整 SHA256，但默认不保留每块数据的原 bytes。`capture_buffers=True` 明确只接受一个 case；evaluate 没有把这一参数打开。因此，不能从新 evaluate 的 output digest 直接解码 15 个节点，也不能靠重新构造相同摘要来宣称实际读取了原 buffer。

## 2. 返回全部 bytes 的原路径

原 service 的 `owned_slot_leases` 创建受原 journal 管理的 owner 对象。必须先有合法的原 adoption 和 acquisition；任意 ELF 路径或任意 receipt 字典都不能直接替代这个原 lease。

完整链条是：

1. 原 `hia_adopt` 核对 evaluation、candidate、context、installation、build 和 verification receipts；固定 objective 必须接受完整、终止明确的原 evaluation。它在原 slot 的 CAS 条件下保留所采用的 generation。
2. 原 `OwnedSlotLeases.acquire` 在同一事务中保留 owner/acquisition 请求与实际 lease，并核对预期 generation、artifact。它不把调用者填写的预期值当成实际观察。
3. 原 `OwnedSlotLeases.invoke` 在执行前提交包含 acquisition、lease、function 和完整 arguments 的 pending 记录。随后才调用 service 原 body。
4. 原 `_invoke_lease_body` 从原 lease row 重新取得固定 generation/image，冻结 arguments，按实际签名检查，再用一个 case 和 `capture_buffers=True` 调用原 child。
5. child 使用 parent 创建的独立 backing files。原 runner 确认子进程及其进程组终止后读取 bytes；捕获数据进入原 service 的 `invocation-buffer` artifact。其 metadata 保留 lease id、generation、image、function、argument 及 termination 标记。
6. 原 owner 只在返回的终止状态、generation 和 image 与原 lease 相符时，把 CALLS 行从 pending 提交为 complete。成功响应随后才返回给调用者。

[hia_agent_store.py](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_agent_store.py) 的 `get` 要求完整的 id/SHA256/URI 与本 namespace 原记录相同，读取时再核内容摘要；可选 kind 也能阻止把普通 input artifact 冒充该类保留结果。这条来源链和仅检查调用者交来的 buffer/hash 是不同的合同。

## 3. 未知调用与关闭语义

[hia_owned_leases.py](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_owned_leases.py) 使用 owner、原 acquisition key 和完整请求内容管理调用：

- 同一 invocation key、相同内容且 complete 时，返回原保留 response，不执行新 native。
- pending 行没有终态时拒绝，不能把同一 key 再执行，也不能换 key 当成恢复。
- 原 acquisition 存在 pending invocation 时，release 拒绝。close 会把不能释放的 lease 留为 blocked/active，`closed=False` 是未闭合事实。
- `observe` 的确是只读 owner 观察，不会创建缺失 owner；但它返回 acquisition 状态、pending 列表和 completed 数量，**没有完整原 invocation result 的独立只读 getter**。不能把它描述成已经提供了所有冷恢复 payload。
- 包装器应在原 live 调用返回时立即保管 receipt 和三个 artifact payload；如果保存中断，先对账原 CALLS/原件。仅凭 artifact 文件存在不能把 pending 调用提升为 complete，也不能据此创建第二个调用。

已有 [adapter.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9510860b5238cfa7aab6b9f272104bfba8c4d4d/tools/hcsn/integer_mass_bellman_native_20261231/adapter.py) 正是沿这条路径读取三块返回 bytes，并把 INTENT、RECEIPT、returned buffers 和 DONE 分别持久保存。它的失败路径会 fence wrapper；原 owner 关闭仍必须实际成功，不能用 Python 对象已经被丢弃替代。

## 4. 预算必须区分三层

| 层次 | 固定原合同 |
|---|---|
| compile-only 请求 | 独立 context 为120,000ms；已经结束，原记录不变 |
| 原 R2 数值 profile及新的 bulk 数值 profile | context 为600,000ms；evaluate 的两个 native 角色共享原 durable 5,000ms native预算；每 reference case 固定10M步骤 |
| 后续 original owned invocation | 单个 future call 使用该 context 记录中的5,000ms native超时与512MiB child预算；不是扣除 evaluate 剩余 native预算 |

这个区别直接来自原 `_invoke_lease_body`：它读取 retained context，随后传 `max_native_wall_ms` 给单次 runner；没有再次调用 context 总墙钟检查，也没有复用 evaluate 的 durable budget claim。它是原 future-call 合同，不能被写成所有七次 native 合计只允许5秒。

另一方面，公开 `hia_adopt` 仍经过 service.call 的 context 有效期门。当前资格没有 adoption；若原 context 到下一阶段时已过期，不能修改 created_ns 或把原 refs 转移到新 context。需要新建独立 context、明确再计两次发射及六次 admission，然后才进行一次 owned call。总计七次 native 的新资格必须单独冻结，不得从当前终态未知的请求暗中接出后续操作。

旧 R2 的600,000/5,000/512MiB不仅来自源码，也已从保留原 TOOL_CALLS 中核对；“继承原数值预算”不表示把此前 compile-only 的120,000ms原 context延长。

## 5. 新 image 不能直接借用旧 adapter 身份

当前原 adapter 把 source SHA和旧 ELF固定在模块常量中。已发布 [bridge.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a5867e73cb34d5ce532768e6c295c4739046b57/tools/hcsn/finite_observation_native_bridge_20261231/bridge.py) 的 binding、[transport.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4a5867e73cb34d5ce532768e6c295c4739046b57/tools/hcsn/finite_observation_native_bridge_20261231/transport.py) 的 source closure和fresh-instance检查，都沿用该确切模块。因此不能 monkeypatch旧常量、替换旧文件，或让旧类接收新 ELF后仍称原 R2 profile。

最小可审阅候选应是一个显式的新固定 profile，复用原算法与原运行接口：

- 固定 bulk source `9ab814164f9dd60b3ca60fd955a2dc97bde4657e8e28ec5547118bfac68e9444` 和已实得 ELF `e3848ba6d5064a141ab3fbdfd90136dddf9dbc464695c168ae8cbf30bd2959f2`。
- 新 adapter 使用独立 session prefix、slot、owner 和调用 key；资格 wrapper把 owned调用上限收紧到1。原 adapter 的通用520次上限不能被写成该资格的额度。
- 新 bridge/transport 显式引用新 adapter；继续复用未改的 layout、raw、compiler、finite head数学源。冻结 source closure时指向 bulk HIA文件，而非旧文件名。
- 在任何 constructor/admission 之前，先固定完整 head、`(k,h)`、row、config/query/before和实际3case workload。constructor已有六次 native admission，所以后续 bridge拒绝只能证明owned未发生，不能称总native为0。
- 保留原只接受fresh instance、INTENT先落盘、单次invoke、失败fence、没有fallback/自动重试和原关闭回执要求。

这只是接口方案，本审查没有修改这些模块、没有创建新执行协议，也没有运行它们。

## 6. 完整帧可以实际检验哪些量

原 `raw.parse_output` 会检查 BMO1布局、提交标记、溢出位、frame frontier、父子关系、计数器和原策略rank。原 `bridge.inspect_retained` 再把每个真实返回frame与完整冻结head逐一对应：

- 精确 masses、total、ordinary scale、phase和remaining horizon；
- 按原 `q_w × scale × total` 归一化的value、terminal与counterfactual observe值；
- 原动作、terminal tie规则、h=0的observe不可用语义；
- 未剪枝15个路径节点与10个唯一 `(k,h)` 对应，而非只比根节点。

单次成功帧能直接检查根 V=413/512和动作observe是否与该冻结head一致。但19/8的期望停止次数和27/32的成功概率仍是原有限头的理论量，不是此 ABI的直接输出。

原检查函数也明确不给任意 caller-provided receipt/bytes认证来源。实际资格必须先走上述原 owner→artifact来源链，再调用数学核验。即便通过，它仍不能证明真实外部观察发生过、Agentd/Cell当前所有权有效、真实物理截止被满足或整套RSI成立。

## 源与执行状态

精确blob、SHA256及接口位置另见 `FULL_FRAME_INTERFACE_SOURCE_INDEX.json`。本审查的 Hepta服务构造、compiler、CoreVM、native和provider科学执行新增数均为0。当前已经派发的三用例请求保持原身份、终态未观察；本文没有重启或代替它。

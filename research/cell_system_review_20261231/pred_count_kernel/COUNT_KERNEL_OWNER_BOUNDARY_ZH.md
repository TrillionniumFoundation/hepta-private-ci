# 计数核的原 owner、观察与提交边界

本文件是新 Core v9 计数候选 R0 的接线规格。没有创建新 owner、writer、lease、服务、全局注册表或 Agentd route，也没有运行候选。它与已完成的有限停止问题 R1 full-frame 调用是不同程序、不同 ABI 和不同待资格对象。

## 1. 原有接口能证明什么

固定 Hepta commit `4959d90065628ef211531e7272e74d4f980d11b3` 的真实接口为：

| 原接口 | 已有合同 | 本任务不能从中额外推出的事实 |
|---|---|---|
| `OwnedSlotLeases.acquire(request_id, target_slot, expected_generation=..., expected_artifact=...)` | 在原 service journal 中固定目标 slot 的 generation 和完整 artifact 引用；同 key 内容不一致拒绝 | PRED 状态 cursor、原观察事件、Cell epoch 或宿主当前版本仍然有效 |
| `OwnedSlotLeases.invoke(acquire_request_id, request_id, function, arguments)` | 保留完整原 lease、function、arguments；持久 pending 先于调用；原完整 terminal response 可恢复；UNKNOWN 不自动重派 | 数值成功可以跳过宿主状态版本检查直接替换当前状态 |
| `AgentStore.get(ref, kind=...)` | 核原 runtime namespace 的完整 `id/sha256/uri`、kind 和实际内容；返回原 metadata | Caller 自报相同摘要就是原 store 认可的 artifact，或历史 artifact 就是当前状态 |
| 原 borrowed-byte snapshots / direct byte ABI | 执行器持有每个参数的完整快照；reference 创建独立 owner；native 参数由保留文件的独立 mapping 构成；可变区间与其它 loan 区间重叠被 ABI 拒绝 | 任意外部 C 指针都被认证，或者 buffer header 是写入权限 |

这些合同来自 `hia_owned_leases.py`（blob `b42082997853be33dac0ab0a6e2b26165e9ae6ca`）、`hia_agent_store.py`（`b7810563a5fcdeb450832861e38d132fae89e984`）、`hia_agent_runner.py`（`df3f4f241c4859fd74e6f31e718890cb2ce502b7`）、`hia_native_byte_abi.py`（`1c5e935b9544f824b1f589c36d34c8bf8a3aadce`）。完整固定来源见 `COUNT_KERNEL_SOURCE_INDEX.json`。

这里必须分别保留 kernel generation 和 application state version：前者标识实际原生实现；后者标识当前被推导的 PRED/Cell 状态。两者数值相同也不构成同一种身份。

## 2. 最小接入应附着原宿主状态 owner

数值函数签名仅为：

```text
pred_count_step_v1(current: readbuf, observation: readbuf, next: mutbuf) -> u32
```

它不进行宿主状态提交。后续实际调用适配器应由既有状态 owner 借用当前状态，签发不可由任意 caller 拼造的 prepared value。该 value 至少保留以下原始关系，而不是增加另一个 writer：

- 原状态的 owner 身份、当前版本/epoch/frontier（按该 owner 已存在的合同，不另造一个未经接线的计数器）。
- 原 immutable state artifact 的完整引用、实际 bytes 与 metadata，原 cursor \(t\) 及完整有序观察前缀。
- 本次真实 observation event 的原来源与单调序号/位置、符号、预期 \(t+1\)；不得用 caller 临时构造的符号代替原事件。
- 已取得的原 HIA kernel lease、generation、完整 artifact/ABI/source 身份，以及实际固定的三个 buffer 参数。
- 原一次性或幂等请求身份；发生 UNKNOWN 时只查原记录，不变 key 重派。

在真正调用前，原宿主 owner 应确认 prepared value 仍对应当前状态和允许的原事件。原调用完成后，从原 receipt 取回全 frame，再对原宿主当前状态作相同身份的最终 revalidate/CAS。只有原版本未被其它观察、reset、取消或并发更新改变，才通过该 owner 的既有提交机制安装 next state。迟到输出保留为执行事实，但不能复活旧 current state。

这是**拟接入要求**，不是声称当前 HIA `OwnedSlotLeases` 已实现 PRED 逻辑版本 CAS，也不假定未发布的 Stage1 或其它 Cell API 已在主干。真正 State/Cell 的 typed prepared value 与原 commit 方法需要在后续实现时按已发布接口逐项绑定并测试。

## 3. 为什么数值入口接受任意合法表仍不等于权限漏洞已闭合

计数核严格检查所有输入格式、观察前缀域、每个格子的坐标与两平面总数。它可以拒绝溢出、非法 cursor 和格式错误，但无法仅凭守恒断言一张表确实来自某条原观察历史。证明文档给出了满足守恒但不符合前缀的反例。

因此本入口的“精确递推”具有明确前提：原 owner 提供的输入表确从原 genesis 和已提交观察链形成。前缀 bytes 被保留用于精确配对与读回，不是密码签名或当前授权。多种 prior/model 可以共用同一原始计数表，但后验读取还必须绑定其各自原先验/模型身份。

## 4. 拒绝与提交必须分两层

**原数值层。** 入口先检查三个 buffer 的精确长度、header、观察 cursor/domain、全部 prefix 和原计数表；此前没有任何 output 写入。正常的格式/域拒绝返回 10 或 11，所有输入和 output 均保持原字节。即使 output 进入函数时已有旧 `committed=1`，拒绝返回也不能把旧 output 当本次成功。

所有前置检查通过后，先清 output 的 commit，再清零完整 frame；只复制 header 的 `[0,8)` 和 `[12,128)`，不复制旧 commit。完成计数及新表独立检查后，最后写 `committed=1` 并返回 0。原 current 与 observation 都是只读 loan。

**原宿主层。** commit marker 不是硬件原子事务、锁、签名或 journal ACK。错误可能发生在最后 marker 写入中或其后的返回前，所以“flag 为 1”不是成功证明。必须联合要求原 ABI 成功、原 process/receipt 正常返回 0、完整 frame 与实际元数据匹配、原请求/source/lease 绑定一致、原宿主 current version 复核通过。发生 trap、budget stop、缺失 receipt、非零 code 或迟到状态时，不安装 output；保留原请求并按原生命周期恢复或 fence。

在最终 marker 之前中断通常留下 commit 0 的部分 next；在 marker 之后中断也可能留下 commit 1 但没有成功返回。这两种都不是宿主提交。旧 current 状态不因数值 buffer 中出现新 bytes 而改变。

## 5. 实际 HIA 可实现边界

固定目录将 `buffer.load.u64.le`、`buffer.store.u64.le` 归入 **since=9**。本候选显式声明 `hepta.hia.program.v9`。这些字操作检查完整八字节范围并支持未对齐地址；它们不改变借用、独占可变区间和 lifetime 合同。header 仍使用逐字节 u32 helper。复制与清零使用目录中已存在的 `buffer.copy_range`（v5）与 `buffer.fill_range`（v6），没有新造 opcode。

原生 export 使用实际接口的不可变 Python tuple 形状：

```python
foreign_buffer_exports = (("pred_count_step_v1", 66688),)
```

该值是未来资格的设计输入，尚未传给服务。它限定一个入口、三个同步 loan 和一个 u32 return；不返回 loan，不转移外部 owner。三个 buffer 的总 payload 为 133,408 字节，但 runtime 内存、快照文件、HEX/JSON 编码、journal 和结果保管需另预算。

固定 service 的 foreign-buffer reference 路径仍使用每例 10,000,000 步。没有既有任意 steps flag。计数更新上界不是该门的通过证据，也不会通过扩大 wall/memory 绕过它。完整 64 步轨迹如果把每步三个 buffer 都 HEX 编入一个单独 workload，会产生约 17 MB 编码，会超过原 JSON data 的 8 MiB 输入/解码门；原 store 的二进制 artifact 门其实是 64 MiB，不能把两者混称同一限制。后续方案须先核实际编码、读取与 workload 合同，不能把 32 MiB 原始 buffer 总额理解成任意 JSON 大小准入。

## 6. 后续真实门所需的独立身份

新 source、v9 admission、canonical Core、新 ELF、完整输入 frame、原始 reference/native 输出、VM steps、resource cost 和关闭记录都必须独立留存。即使编译器安装与原 R1 相同，也不能沿用旧 v8 ELF、旧已过期 context 或旧数值成绩充当该计数核的资格。

本轮冻结的是源码与设计，不含已物化的实际执行 request，也没有新的 provider/constructor/编译/VM/native/owner 操作。下一步应先正式验证源码，再冻结有限数值面板和原 owner 接入门；Beta 积分、归一和后验风险需要另立精度合同。

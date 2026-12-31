# 七个历史/会话状态模块：全文静态语义审计

## 范围与结果

本组只认领下表七条 canonical 路径。固定源对象是 **Git tree `85f378d4738b655294ff3b31647a2817ba87232c`**，不是把当前分支 HEAD 当作相同源。已从该 tree 按路径获取完整文件，再逐文件核 byte count、完整 SHA256 与 Git blob 身份。共 49175 B、1399 行；七件均全文读完。未重新统计全仓覆盖，未认领任何其他文件。

| ID | 路径（均在 codex-rs/core/src/） | 完整行数 | Git blob |
|---|---|---:|---|
| S1 | compact_remote_history.rs | 56 | 39f3aa0212aa9d1f868557b5cd6ca0e0cf2bf2bb |
| S2 | realtime_context.rs | 582 | 8213054c2092217a95dd37b9f0cb4ddb1aafa29c |
| S3 | state/additional_context.rs | 35 | 83144f8b9bdb8827ced7d5824a882c92a5ee5c75 |
| S4 | state/auto_compact_window.rs | 237 | 2571749ed63b205e9e77f217cfc2fc79ddd91d02 |
| S5 | state/mod.rs | 27 | 777129ce11787a717b7f641ba67d2da6234e7213 |
| S6 | state/service.rs | 100 | 0ef84c9b97172b8b4c8f9e9032818c333448adda |
| S7 | state/session.rs | 362 | 7a19b98e083739725a93b4908f6e6a561faeb4fe |

下文 S1–S7 的行号均指随包 `originals/` 内的固定原件；逐路径完整 notes 和机器可合并记录与这些身份绑定。根 AGENTS.md（22519 B、blob `faa57cc0db48123e1011f1eb47692cd3bbbcfc3a`）完整读取；codex-rs、core、src、state 四级没有更近 AGENTS，既收到相应固定 ref 404，也由各级非递归完整 tree 列表确认不存在。所有证明原件保存在 ACQUISITION.original.json。

## 最关键的结论

这些文件实现可见上下文的组装、历史分组和 session 运行状态；**没有实现“可见文本就是完整可恢复 Markov 状态”的合同**。还存在明确的局部总预算参数不生效，以及目录显示帽不能约束实际扫描工作的边界。它们不证明 NDU 方法不可行，但阻止把当前上下文字符串、单字段 snapshot 或 token estimate 直接充当已合格的 z0、完整预算状态或真实随机成本。

### 两个局部实现边界

**S7-RT-01：startup context 的全局 budget 参数只参与日志。** S2 L58–126 接受 budget_tokens，却用固定 section 常量生成各节，并在 L118 记录请求预算；L115/L126 拼接后直接返回。给 0 预算且存在任意一个非空 section，即仍返回非空文本。此为函数级静态可达见证；没有声称某生产调用实际越过模型窗口，因为调用方与真实参数未在本七文件内审计。

**S7-RT-02：DIR_ENTRY_LIMIT 只限制展示结果。** S2 L416 先调用 read_sorted_entries；L444–460 完整枚举非噪声目录项、收集到 Vec 并排序；L422 才 take(20)。两层/每目录 20 项的显示上限不能推导出单目录扫描的 I/O、分配或排序成本上限。含 N 个可见条目的目录会先处理 N 项；这里未测量真实 latency/memory，也没有泛称安全漏洞。

### 两个状态表示的反例

**S7-CTX-01：AdditionalContext 的增量不是完整 map。** S3 L20–32 只为新 map 中变化的条目发片段，然后用整个 map 替换内部值。删除 key 时没有 tombstone。只保存返回片段的消费者不能据此恢复每次完整 map。若旧 history 只追加这些片段，还需要调用方独立处理删除；本次未证明实际 prompt 一定残留旧值。

**S7-SNAP-01：AutoCompactWindowSnapshot 是有损预算视图。** S4 L23–25/L132–140 只保存 prefill 数值，丢掉 Estimated/ServerObserved 区别、IDs、编号和三个闩锁/请求状态。ServerObserved(120) 与 Estimated(120) 产生同一 snapshot；随后输入 server usage=100，前者保持 120，后者变为 100（S4 L108–129）。同一 snapshot 和同一输入得到不同后继，故不能把此 snapshot 当该对象的充分状态。它可以正确作为预算观察，不能无证明升级为恢复检查点。

## 对 encoder→forward→动态 portfolio 训练/推理的具体接合

### 观察层

realtime startup context 取最近 user/assistant/AgentMessage 文本、近期线程首个 ask 与目录名称；去重、裁剪并允许读取失败时省略，且明确声明内容可能过时。S2 L212–260 忽略其余 ResponseItem 类型，不能仅由此字符串重建 tools、raw multimodal state 或执行过程。S1 的相邻 notice 分组是表示关系，不是联合输出概率 law。

所以该文本可定义 encoder 观察 o_t。若以 z_t=encoder(o_t) 作为控制状态，需要额外证明 z_t 保留每个合法动作的条件转移、输出 readout 与成本分布，或显式采用 belief/history 模型。这里的反例表明，仅从这些 snapshot/字符串的类型或名字不能推导充分性。

### 运行状态层

S7 L27–50 展示 history 之外的 configuration、指令来源、窗口内部状态、MCP 提示集合、additional map、previous-turn settings、prewarm、时间提醒、connector 集合、待处理 hook FIFO、按环境的 grants、首轮标志。clone_history 只返回 ContextManager（L115–117）。两个 history 相同、首轮标志不同的 SessionState，下一次 take_next_turn_is_first 就返回不同结果（L109–112）。不需要假设外部行为即可观察这种差异。

S6 进一步保存活动 model/MCP/exec 服务、权限与能力绑定、网络代理、thread store、telemetry 和可选执行记录器。L76–82 明确能力 roots 每一步根据当前 executor environment 解析。对完整状态合同，至少要给这些与动作/后继有关的状态可恢复描述、版本及绑定身份，或者证明它们不影响正在优化的目标；不是序列化 Arc 指针本身。外部服务有未观察到的内部状态时，应保留部分可观测性，而不是把它们当作固定常量。

### compaction、STOP 与 restart

S4/S7 有具体窗口操作语义：生产 replace_annotated_history 清 prefill；start_new_context_window 先 advance 后清 prefill；另一 advance_auto_compact_window 仅 advance；restore 只恢复 IDs 与编号。采用哪条路径属于恢复事件合同，不能不加区分地合并。

take 型首轮标志、prewarm 与 FIFO 消费会改变未来行为。完整恢复必须接合这些变更的已提交/待处理状态。S5 虽 re-export DurableRecoveryState、TaskTerminalization 等名字，但对应 turn 实现在本次范围外；七文件没有提供对外部进程已终止、完整 ACK/reap 或无重复派发的证明。不能把窗口完成或文字“已停止”视为终止证据。

### 真实成本层

S1 使用 token estimator；S2 按 UTF-8 bytes/4 估算 token 并渲染，且输出在实际目录扫描之后才受帽约束；S4 使用输入 token 基线，并区分一次 server observation 与 estimated 值；S7 可设置 token_info、显式 set_token_usage_full，并合并缺失字段的 rate-limit snapshot。不同数据的测量含义不能混同。

这些值都不能独自闭合 forward/backward、采样、扫描、provider、host overhead 或实际计费的完整成本。S6 中 recorder/telemetry 句柄存在也不是记录已经发生的证据，recorder 还是 Option。若成本覆盖不全，应继续输出明确的 coverage 和 UNKNOWN/UNIDENTIFIED 状态；不能为了 portfolio 优化自动把未测成本当零，或把估计 token 当全部 paid work。七文件没有完整质量—成本联合 law、NDU 数值求解、训练 step 或参数更新。

## 可以沿用的正面实现

S1 的 iterator 分组保留全部输入顺序且将单个相邻 image-resize notice 一并处理。S2 的 per-turn truncation 显式把 truncator marker 计入预算，预算单调收紧；section 也扣除 heading。S3 的 BTreeMap 令增量按 key 确定排序，并区分 untrusted/application fragment 类型。S4 保留原始 first-window identity、链接 previous ID、对提醒采取单次闩锁，server baseline 优先于估计。S7 明确区分 annotated history replacement 与普通窗口编号推进，并按 environment ID 存 grants。这些性质可成为未来状态合同的组成部分，不能直接代替全局充分性或质量/成本保证。

## 交付与可合并口径

`AUDIT_RECORDS.jsonl` 恰有七条，键为 `(source_tree,path,blob_sha)`；含 byte/hash/行数、完整读范围、审计状态、逐路径 note 和 finding IDs。只允许按固定 tree 和完整 blob 身份合并；本包不修改父代理现有 canonical 总数或其他审计记录。

本轮为全文静态语义审计：0 Rust 编译、0 测试、0 科学重跑、0 模型/provider/H process 派发、0 生产修改、0 普通 Git refs 修改。源码已经读完和具备下次验证证据是两回事：报告没有把未运行的修复、假设或未来资格写成通过。

递归 Git tree 读取曾返回 Transport closed，原失败已保留；之后通过五级非递归固定 tree 成功完成路径与 AGENTS 证明。此次工件直接使用 /dev/shm，不删除或修改先前写满的 /workspace 文件。

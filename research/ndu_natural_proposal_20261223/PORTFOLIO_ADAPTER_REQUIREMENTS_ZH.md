# 新 proposal 审计到 portfolio 模型的后续接线要求

这是未来适配器的源码需求说明，未读取新 qualification、capability-train、posterior 或自然 bank 的实际结果，未执行新模型、梯度、训练或求解。原 32 步协议、全部接受门、a16 reader、旧 b86/5eb/a237/59df 组件及已资格的 portfolio solver 均保持原样；本文不宣称新接线已经实现。

## 1. 已确认的版本边界：不能只替换 audit 文件

旧 `natural_tree_adapter.from_audited_tree` 明确要求 b86 完整审计 schema、原三臂四轮时间表与五个 checkpoint。其 `_build` 还要求 source 的 `independent_reader_manifest_sha256` 等于 b86；`validate_law` 会重新进入这个检查。a237 `build_posterior` 又对每份 law 调用该 `validate_law`。当前 solver 的 `FiniteModel` 与 `from_posterior` 也限制原 `pilot/train_actual`、`train_initial`、`round_01..04/actual` 前缀。[旧 `natural_tree_adapter.py`](../ndu_natural_model_law_20261223/natural_tree_adapter.py)、[a237 constructor](../ndu_natural_posterior_20261223/posterior_constructor.py)、[solver adapter](../ndu_natural_portfolio_solver_20261223/solver_adapter.py)、[solver types](../ndu_natural_portfolio_solver_20261223/solver_types.py)

新 a16 的 `inherited_reader_manifest_sha256=b86` 只表示复用了已固定的媒体、区间、bank 等底层核验组件，不表示完成了旧 b86 的整份四轮审计。新 source 明确记录 `old_b86_complete_pass_relabelled=False`。不能改写 schema、伪造原 `passed`、重命名 `actual/*` 为 `round_*`，也不能把真实新图标成 `SYNTHETIC` 绕过类型门。

数学上的 9 节点/73 叶树和公共后验公式可以继续使用，但新原件来源必须有独立版本的准入与模型身份。不得在运行时修改旧模块的 `READER_SHA`、`PROFILE`、类身份或 validator。需要新闭包时，只能显式增加新组件，记录与旧实现的可审差分及相应资格，保留旧原字节。

## 2. 本需求绑定的源码

| 组件 | source 身份 | 本文使用方式 |
| --- | --- | --- |
| proposal 完整独立 reader | `a16b06ca0ba67cc910f9ecce53900856752560775a28b5c2a59d0fa63b5a1550` | 读取 `audit_proposal_gate.py`、schedule、actual、training、bindings、execution 的源合同；没有读取结果 |
| proposal 数值/约束实现 | `52b121eb7d8b556dbd6a6c9a1af296f8376caedaddc53f0d7ad2cb534fc36f0e` | 保留原头更新、joint 提案及严格 gate |
| occurrence-law | `5eb39b93ad50763872155fff4e702c4c944e817891ce225bd6c35644d48323b0` | 原冻结结构与 reward 合同；旧准入不可直接复用 |
| 公共后验 | `a237258c11ed076f763fd7d7c4f9337f91e1bc2308d42732b33ab512caffe889` | 固定八 context 的精确公共分组、条件质量与投影数学 |
| 旧后验原件 driver | `59df215de5342c681cb44c3eaf0c04fdc597591b41df1daca12654af87907236` | 只作为原件保全与完整绑定模式的参考，不冒充新 schema 支持 |
| portfolio solver | `6f921f0f1d170624c78c9ea7a31f205c6b83332aa85b06aafd08ac52b4ef020b` | 固定生成器 free count16/连续 floor 的数学；新 profile 仍需版本接口 |

对应的新源入口是 [audit_proposal_gate.py](audit_v1/audit_proposal_gate.py)、[audit_proposal_schedule.py](audit_v1/audit_proposal_schedule.py)、[audit_proposal_actual.py](audit_v1/audit_proposal_actual.py)、[audit_proposal_training.py](audit_v1/audit_proposal_training.py)、[audit_proposal_bindings.py](audit_v1/audit_proposal_bindings.py)、[audit_proposal_execution.py](audit_v1/audit_proposal_execution.py)。这些字段与旧审计有实质差异，下面逐项说明。

## 3. 必须先通过的完整原件门

新入口至少接收：完整科学 ZIP 及外部 SHA；完整 a16 audit 私有输出目录及其外部 terminal/manifest SHA；audit 实际进程退出原记录；原 frozen config/build 原字及外部 SHA；本适配器 source/protocol 的外部 SHA。完整 a16 gate 的现有签名是

```python
audit_proposal_gate.verify(root, source_sha, archive_sha, process_exit_code)
```

它要求 `TERMINAL.private.json` 成功且完成最终化、完整 manifest 与全目录原字匹配、没有失败覆盖标记，并检查原 ZIP、全部 reader source、295 bank 身份核验及无 eval payload 读取。`AUDIT_CONTENT.private.json` 故意保持 pending、`passed=False`，不能把它截取或重命名为已完成审计。

随后新 adapter 重新按 SHA 绑定原完整 ZIP、config/build、entry 与科学源闭包，重绑 checkpoint 原字和每份 actual tree 身份；继承此前完整 a16 数学审计，但不重复读取 bank、解码媒体、重放神经网络、梯度或优化器。外层 native/收件身份仍来自原外层回执，不能由本次文件算术重建成“独立重演”。

这与旧 `law_driver.bind_originals` 的直接调用不兼容：旧函数要求 `natural-private600-execution-v2`、旧 worker 与四轮 report；新配置是 `natural-proposal-private600-execution-v1`，worker 为 `proposal_worker.run`，包含新 proposal closure 与独立 loss qualification 准入。

## 4. 新时间表必须按原合同完整继承

新 source 只允许 `phase_trainable`。其八个 context 固定为训练 `8..15`，从未设置 eval 优化入口。合法批次如下：

| 原模式/分支 | 全部必须转换的 actual 前缀 | 对应完整 checkpoint |
| --- | --- | --- |
| `qualify-only` | `actual/initial` | `checkpoints/initial` |
| `capability-train`，两个监督端点均未通过 | initial、supervised_08、supervised_32 | 同名三份 checkpoint |
| `capability-train`，某监督端点通过并进入 joint | initial、supervised_08、supervised_32、joint_01、joint_02 | 同名五份 checkpoint |

表中缩写均以 `actual/` 或 `checkpoints/` 为完整前缀。必须转换所有已按协议评分的候选，包括未被 first-pass 选中的候选；不能只取最终 retained。joint 不存在时不能捏造两个空图，也不能因为某候选坏就遗漏它。

`joint_02` 的来源是未提交的 `joint_01` 参数提案，两者实际评分完成后才执行原 joint first-pass；它们都不是“各自从 warmup 独立更新”。监督 anchor 则由已审 `selection/supervised.json` 的固定顺序决定。新 adapter 必须逐项绑定这个版本链，不重新执行选择或改变 anchor。[新 schedule 与 training 源]

`qualify-only` 只包含初始图与新 loss 资格，没有训练更新；即使未来对初始图作离线 portfolio 诊断，也不能把它称作训练后改进。是否进入 joint、最终选择什么，在本文中均没有读取或预设。

## 5. 新 audit 字段不能套用旧层级

旧 b86 batch 是直接包含 `prefix`、树身份与区间的记录；新 source 的结构是

```text
terminal.schedule.batches[k].actual
terminal.schedule.batches[k].independent
```

`actual` 是完整的 `natural-proposal-actual-evaluation-v1`：包含 prefix、checkpoint SHA、8个 context、目标 SHA、8份 tree SHA、584 atoms/8192质量、failure mass、四模态平均、joint G、fee、净 reward、depth/STOP、原 CE 区间等。`independent` 是原 `verify_batch` 返回的完整媒体/区间核验记录，包含原 tree 的 bytes/SHA 与精确期望。

因此适配器要交叉核 `actual.tree_sha256`、`independent.tree_json_identities` 与 ZIP 中完整 tree 原字，不能只相信其中一个摘要。每份 checkpoint 的完整 F32 与 layout 也须对应 `schedule.checkpoints` 的 audited `whole_sha256`，其长度固定为 `4×827147`，而不是假设旧 `proposal_01..04` 文件名。

新根 `source_binding` 的字段包括 `original_core_files`、`original_core_bytes`、`producer_manifest_sha256`、`core_snapshot_sha256`、implementation/numerical protocol SHA；原执行身份位于新 `execution`，不是旧顶层 `execution_record_binding`。绑定时保留这些新名字与语义，不制造一份看似旧 b86 的中间 JSON。

## 6. 最小诚实实现路线：来源版本与结构数学分开绑定

建议未来新闭包把接口分成三个不可混淆的步骤：

```python
admit_proposal_originals(spec) -> ProposalArtifactBinding
bind_proposal_tree(binding, batch, position, raw_tree) -> ProposalTreeWitness
build_proposal_public_model(witnesses_of_eight) -> ProposalFiniteModel
```

第一层只接受完整 a16 gate 和相同原 ZIP/config/build；第二层绑定实际 prefix、完整 checkpoint、原 tree、目标身份、原 core 与 proposal source；第三层完成全部结构与数学校验。输入 witness 必须是固定类的深度不可变对象，不能只要一个任意字典的 `passed=True`。

新 `ProposalTreeWitness` 的 provenance 至少保留：a16 source/terminal SHA、原科学 ZIP、原完整 tree、原 checkpoint、entry、原21核心 source snapshot、新 proposal source manifest、数值协议、执行模式、原 batch prefix、context/target 定位。context/target 只供离线质量与出处；public actor view 不含这些字段。

结构部分仍须证明全部 76 payload、9 policy node、73 terminal、45 conditional action law/81 atoms，精确正整数 count16、两个等概率创新、完整 reward+successor+history+budget/action 配对；中间 reward=0，终端只付一次完整 G−fee，terminal continuation=0。八树共有584叶/8192原固定 actor 质量、648条件来源原子，不能展开成8192条 iid 样本。

新的来源准入不能通过“先调用旧类的部分辅助函数，再省掉会拒绝a16的完整 validator”实现。可在**另一个明确版本的组件**中复用或逐式保持已审纯结构算法，配上新的完整 validator；固定所有新/旧源码身份并检查深度类型、原字段重建与原固定 actor 逐叶投影。若采用显式依赖注入，也须成为新 source 合同的固定接口，不能运行时 monkeypatch 旧模块。

同样，a237 顶层 `build_posterior/validate_posterior` 与 solver 的 `type(...) is ...`、source loader、profile/prefix 检查形成完整准入链。新 profile 要沿这条链给出真实的新类型/来源版本，不能只换入口而让下游仍声称“a237-b86原件已验证”。可以保留相同的 Bellman 算术，但对应新接线源码仍需要独立 source review 和接口资格。

## 7. 数学保持项与不能扩张的范围

当前 source 的实际生成器21核心保持原样，新训练只更新同一模型参数。因此只要新完整原件门证明每份原 tree 满足同一物理拓扑与 reward 合同，公共后验的数学无需改成新算法：精确均匀八 context prior，按完整 root state/mask、可见动作和实际输出历史分组，隐藏 context/sign 只留在私有 posterior member；保留条件质量的一般有理数，不强迫二进制分母。

后验推进必须先汇总到公共 child，再使用该 child 的条件 law。不同公开根或首动作不能合并；相同公开历史不能因目标、context 或隐藏 sign 另分 actor 状态。模型身份还必须包含新的来源/参数版本，不能跨两个 checkpoint 只凭相同 hidden state 合并。

固定 actor 的完整584叶投影是首要无损基线。只有它与原审计质量、路径、Q32、完整 fee 和原字节 cache 全部对应后，才谈新的 free public-history 策略求解。solver 输入的 reward 仍是离线训练模型信息；部署 lookup 只接公共输入，未知历史拒绝，不能在需要动作时回看目标或 context 标签。

未来若固定沿用 `free_ce` 和 `hard_completion` 两个请求，其定义应单独前置冻结；不根据 a16 实际结果增删约束。completion 只表示四 decoder valid 且文本非空，不是语义成功。即使 free 表达到全局值界，也仍是固定生成器、终端 entropic CE、自由公共表的结论，不是原共享神经参数的全局最优或一般 recursive NDU 的实现。

当前 full tree 指标和源标签必须全部保留：四模态质量、joint G、fee、净 reward、depth/STOP、completion、原 actor 与所求 actor 概率。不能仅看 CE 而遗漏费用变化；原 fee 仍不含额外 phase compute。新的后处理也不增加“实际 target-free 执行已由摘要独立重放”的声明。

## 8. 未来接口资格的最少义务

资格先冻结 source/协议，只用明确的标准库合成原件。它至少覆盖：

- qualify-only 一图、capability-train 三图和五图三种完整时间表，缺图或额外图拒绝；全部已评分候选保留，不只转换最终选择。
- checkpoint0/监督8/32/joint1/2完整原字及正确 anchor，特别 joint2 的未提交 joint1来源；伪造旧四轮命名拒绝。
- 完整a16成功 terminal、pending content、最终化覆盖、外部实际退出、原ZIP/source/config/build身份，任何单项失配拒绝。
- 每图八个真实结构的合成媒体树、全部45动作/81配对原子与584叶；错误 reward/fee 双扣、错 successor、未知动作、漏策略支撑拒绝。
- 公共碰撞产生1/3、1/6等条件质量的例子；context/隐藏sign拆分公开状态或actor携带目标字段拒绝。
- 原策略全叶投影严格恢复，有限图算术与旧同结构数学的对应不依赖换成 b86 身份；跨 checkpoint/mode/profile 混用拒绝。
- source/input before-after、完整失败前缀、短写/最终化异常与全目录 gate；输出目录不得嵌入任一原输入目录或冻结源码。

这里“合成完整audit/进程metadata”必须明确是 fixture；它只验证接口，不代替真实a16原件门，也不证明神经导数。既有52b和a16资格不得因此重命名为新 adapter 的资格，亦不必重复训练。

## 9. 本文明确未做的工作

没有读取新原件的 pass/fail、文本质量、CE 或任何实际checkpoint；没有构建新的 law/posterior/actor表；没有改动 a16 source、数值容差或32步顺序。上述需求为后续版本接线提供明确边界，当前旧59df三臂的实际portfolio driver由独立任务推进，两条来源链不合并。

# main 第三次固定推进：完整差量与有限规则精化专项审查

## 1. 结论与固定边界

本次固定比较 `f3fcce7363a40f408711cab88a21170b9c1a1712` → `7435d71a6b4ddadefcfc86b7418a1c4568552e59`。完整端点差量为 **167 件新增 blob、4,669,524 字节、42 个新增 tree 项**；没有修改、删除、重命名、模式变化或 gitlink。与本轮已推 `c8a3f4a23a42787f9f0ec46e52d3ac67b0ccc99a` 相对同一基点的 **127 件交付路径交集为 0**。本次之后不再刷新 main。

**需要更新的实质结论是 HIA 固定 NDU 门的证明状态。** 新增有限规则消费者处理的是旧第五项的同一完整 SMT 差异公式，绑定同一 Core、object 和最终 ELF，实际记录原公式 BDD 为 0，并通过完整终态及六项检查。经本次源码、字节身份、原回执和公开推导表审查，未发现使此条件性结论失效的实现或数学阻断。原前四项求解结果与新第五项路线，支持**在既有 Core/x86/ELF 模型与 caller 假设下完成这个固定门的模型层精化**。

旧 v2 第五项仍是 `UNKNOWN / out of memory`，旧退出码仍为 1；不能改写为旧 SMT 求解成功，也不能因旧 UNKNOWN 而忽略新路线的有效进展。这里没有重跑有限规则消费者、SMT、被检 ELF 或模型。本审查也不把新路线扩展为整个 HIA、硬件 ISA、真实概率律、模型质量或全网络训练证明。

另两项新增归档分别报告元数据 critic 合同的 52 案资格，以及固定图像/语音样本的 `E_t + C` 接线、梯度和进程内状态资格。它们没有提供新的训练收益或独立泛化证据。历史 16 件重建缓存诊断及本轮 WSP 编辑的零输出对照结论没有被修改或推翻。

完整 167 项路径、状态、Git blob 身份、大小、42 个 tree 项、127 项交叉集合及内容覆盖逐项见 [MAIN_ADVANCE_3_MANIFEST.json](MAIN_ADVANCE_3_MANIFEST.json)。本报告不宣称全仓源码逐行审查；原全仓 **35,233 项**仍属于 `8de88fd39f823b7707b6906dbe7892b8855b20dd` 快照，不是本次重盘数量。

## 2. 固定身份及完整清单如何取得

| 项目 | 固定值 |
| --- | --- |
| 旧 main commit | `f3fcce7363a40f408711cab88a21170b9c1a1712` |
| 旧 root tree | `198ff190d54de6d6769fc6226f372ee2bdabbfd6` |
| 新 main commit | `7435d71a6b4ddadefcfc86b7418a1c4568552e59` |
| 新 root tree | `ab97899b21af636e42d6cee2da920778d1946e77` |
| 新 head 父提交 | `adec59fe38477b53439b6665aca838607a30f645` |
| 新 head 提交说明 | `Archive critic contract metadata` |
| 新 head committer 时间 | 2026-12-30 04:48:24 America/New_York；09:48:24 UTC |
| 本轮交付 commit / tree | `c8a3f4a23a42787f9f0ec46e52d3ac67b0ccc99a` / `5307474358f25a6499de2fc19cafce5e559b0745` |

固定来源：[新提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7435d71a6b4ddadefcfc86b7418a1c4568552e59)、[固定端点 compare](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/f3fcce7363a40f408711cab88a21170b9c1a1712...7435d71a6b4ddadefcfc86b7418a1c4568552e59)。

本次 compare 返回 ahead 33、behind 0、共 33 commits、167 文件，merge base 等于旧 main。清单完整性另由精确 tree 确认：逐项比较五组已有祖先 tree，保留相同子树身份，只对三个新子树作递归展开。八次新 tree 读取与五份上次固定审计已缓存的旧 tree 构成十三个端点对象；所有相关响应均 `truncated=false`。不是仅依据 compare 的文件数量猜测完整性。

端点结构如下：

| 比较位置 | 旧 / 新直接项 | 不变直接项 | 唯一变化 |
| --- | ---: | ---: | --- |
| root | 56 / 56 | 55 | research |
| research | 173 / 173 | 171 | NDU continuation、WSP bridge 两子树 |
| NDU continuation | 38 / 38 | 37 | natural_inputs |
| natural_inputs | 52 / 54 | 52 | 新增两个资格归档 |
| WSP bridge | 85 / 86 | 85 | 新增有限规则精化归档 |

三个新增根的递归记录分别为 59、120、27 项；其中 blob 和 tree 分开计数。比较表中 ancestor tree 的 SHA 变化不表示已有文件被修改。全部 blob 新增归属如下：

| 新增归档，相对 research | 文件数 | blob 逻辑字节 | 新 tree 项，含根 |
| --- | ---: | ---: | ---: |
| `ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_critic_contract_qualification_v1` | 44 | 489,911 | 16 |
| `ndu_portfolio_continuation_20261229/natural_inputs/structured_context_qualification_v1` | 97 | 3,554,832 | 24 |
| `wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_structural_refinement` | 26 | 624,781 | 2 |
| 合计 | **167** | **4,669,524** | **42** |

字节是 Git blob 逻辑大小，不是下载流量、Git 历史或磁盘占用。本次不使用 compare 的行增删合计作审计统计；若干非空文件的行字段为零，不能据此宣称重建了行数。

root tree 的 `tools` 仍为 `423c9cd5649aef8a096e004e445f3c61bb857018`，`.github` 仍为 `78c8be57b84e391d5530d267f87b303db63dfe07`。因此本次 main 增量没有改动四个指定 HCSN 数值/编辑模块或 workflow。新增 167 路径与本轮研究目录也无交叉。127 项本轮 compare 在限额发生前完整读得；完整 c8 commit/tree 身份由 root 提供。root 另报告已核对全部 127 件远端 blob，0 missing / 0 mismatch；本次没有把该独立读回冒充自己的重复检查。

## 3. HIA：同一固定第五义务的新证明路线

以下简称 H 为 `research/wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_structural_refinement/`。本次取得 H 全部 **26 件完整内容**，逐件核对 UTF-8 字节数和返回的 Git blob 身份，并重新计算 SHA256；25 件成员全部匹配 `MANIFEST_PUBLIC.json`，清单文件自身也单独记录身份。六份 Python 源与七份 Markdown 已全文审阅；十三份 JSON/JSONL 作结构、身份及相应字段审阅。442,745 字节的 DERIVATION 逐结构校验，并非将其数千个表项冒充逐行自然语言审读。

### 3.1 旧失败与新成功各自保持原身份

| 阶段 | 固定事实 | 当前解释 |
| --- | --- | --- |
| 原 v1 | loader 资源接口失败；query 0；exit 1 | 历史失败，不改写 |
| 原 v2 SMT | 四项依次达到 SAT、UNSAT、UNSAT、UNSAT；第五 UNKNOWN / out of memory；exit 1 | 原第五求解未完成，不改写 |
| 新有限规则 | 完整原第五差异 BDD 0；六检查与终态核对通过；exit 0 | 新方法完成同一固定模型层义务 |

来源：[H/README.md](../wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_structural_refinement/README.md)、[实际 RESULT](../wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_structural_refinement/qualification/RESULT.json)、[工具终态回执](../wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_structural_refinement/EXECUTION_TOOL_RECEIPT.public.json)。

原 v2 `VALIDATION.json` 复用上次 f3 固定审计的完整内容，Git blob `4aca8b9a513e6f3c42d89a7eac68eceecc60a598`，13,384 字节，SHA256 `e7ea1d6877f1a26fd2f3b9eaf268096f490a3cadcb69e24061c178d29dc2e8ed`。本次验证它与新协议 pin 一致；旧 subject、canonical Core、原前四结果、原第五结果、全部 caller 假设及未证明边界，均与新 RESULT 复用字段逐项相等。旧 WSP 的 85 项直接身份不变，故旧封包没有被新提交覆写。

**来源边界：** 本次没有再次取得旧第五 SMT 原文或私有目标二进制，也没有重新读取原私有 42 输入。旧公式与二进制绑定依赖原已审计 validation、新协议、经审查的 exact-byte runner、实际前后身份记录及新增独立读回回执。针对旧第五原文的额外请求遭 API 限额后停止。不能把“公开记录的 42 项身份一致”表述成“本审查再次读取了全部私有原件”。

### 3.2 最终映像、原公式与输入域没有替换

| 固定对象 | 字节 | SHA256 |
| --- | ---: | --- |
| 最终 ELF | 13,728 | `8e1e89768c968ba059f74ba1a28a82ddb440da7820cc6673c07376d5aeb6929f` |
| object | 2,344 | `7980636ffc14726efc0be157e217e121ca1c497aa1facd3945c6d77ffaa345ce` |
| Core 文件 | 15,002 | `fea99d354f9c46a94c1dbb68c55ec58dcf86e65c82fe1801dee147d656f971ea` |
| 原第五 SMT | 27,766 | `c94e24bbe4dfe5f17bebb93be6a4a4b930a88451caf14210b7d022a2cb02243a` |
| 新 PROTOCOL | 16,814 | `f69debce8358dfc53f33983b777f326154a8b7a8a388d2d164d292e6d7e7db40` |
| 新 RESULT | 32,140 | `f1489ae8948d62daa061d37482de08f334cb383b862242f21ebf1fbacc3c8cae` |
| 新 DERIVATION | 442,745 | `8e69c829dc758d474acb69070ecf4d88455537d4205bf6001d97675fed0007bf` |

canonical Core 身份另为 `a15cd2d2fe1d4b1fa14ba081d813b76e1d987eff89ac3ed725e0d10381c6dbb9`；它与 Core 文件哈希不是同一量。来源为 [PROTOCOL.json](../wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_structural_refinement/PROTOCOL.json) 与上述 RESULT。

ABI 参数为五个原始 u64 `n,b,d,m,delta`，合计 320 位。模型内部门先判断

\[
1\le n\le256,\quad 0\le b,m\le256,\quad
1\le d\le65535,\quad1\le\delta\le256.
\]

域外返回 2；域内比较

\[
b^2(n-1)^2m^2\delta
\le d^2n^2\delta+d^2(n-1)m^2,
\]

真返回 1，假返回 0。调用方必须只将状态 1 解释为准入。新证明**没有将上述数值范围加入输入假设**以排除域外输入，仍消费原 320 位域及原始比较/abort 结构。它证明固定实现与固定 Core 的观察一致，不自行把整数门提升为任意 binary64 参数、概率律真实性或原 NDU 全目标保证。

原 caller 前提为有效非回绕栈、`RSP≥16384`、`RSP≤2^64−16`、`RSP & 15 = 8` 等既有合同。新第五式在未利用前三条 RSP 约束的更宽抽象上即为恒假；原前四义务继续承担 caller 非空、访问界、ABI/栈与全输入终态覆盖。不能据此删除整个组合结论的 caller/loader 假设。

### 3.3 全部 return / abort / caller bytes 义务接线

[prove_recorded.py](../wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_structural_refinement/prove_recorded.py) 先要求最后一条 assertion 的完整形状为

\[
(ra\ne ma)\;\lor\;
(\neg ra\land rv\ne mv)\;\lor\;
(rm\ne mm).
\]

`rv,mv` 必须是完整 64 位返回字，`rm,mm` 必须是数组；没有只比较返回低位、删去 abort 或只抽样几个 caller 字节。每侧实际 ITE 链必须保留 17 个终态、14 个 abort guard 和 3 个返回状态；返回和内存链的 guard 顺序一致。每个内存分支以及默认值都必须直接等于原 `initial_caller_bytes` 数组。不同的残余数组不能被随意当成相同。

接受条件先要求**原完整差异式 BDD 等于 0**，然后才做终态附加检查：每侧 17 guard 并集为 1、全部 136 个二元交集为 0，并核对 17 对 guard / return-or-abort / 返回常量 / 原内存的完整多重集合对应。原 ITE 优先顺序仍保留。终态列表包含恒假 guard，不据此宣称每条路径可达。完整公式、互斥覆盖和对应共同排除了“仅重排终态就宣称等价”的缺口。

### 3.4 为什么新的抽象没有排除真实反例

[smt_ast.py](../wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_structural_refinement/smt_ast.py) 固定七个声明、四个 assert 和末尾 check-sat 文本标记；该标记不调用求解器。let 的所有 RHS 使用同一外层环境，再一次性更新 body 环境，保持同时绑定。类型、位宽、extract 范围和支持操作均有拒绝门。

[finite_rewrite.py](../wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_structural_refinement/finite_rewrite.py) 的高低位规则只匹配同一 word 的完整互补切分及正确宽度常量。写 unsigned word 为 \(x=2^kH+L\)，且 \(0\le c<2^k\)，则

\[
(H=0\land L\le c)\iff x\le c,\qquad
(H\ne0\lor L\ge c)\iff x\ge c.
\]

其他规则限于 unsigned 端点、布尔恒等式、ITE 相同分支及精确全一/差一低位编码。没有借用有符号比较，也没有取消乘法、忽略溢出或近似算术项。剩余乘加项以 typed DAG 身份共享。

[finite_bdd.py](../wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_structural_refinement/finite_bdd.py) 对同宽不同项对建立 \(E,L\)：相等为 \(E\)，正向 \(\le\) 为 \(E\lor L\)，反向为 \(E\lor\neg L\)。任意真实 unsigned 赋值都可选取对应的 E/L；不同项对之间不加传递性、同余或算术约束，故扩大的布尔域包含全部真实赋值。扩大域上的整个差异恒假足以推出具体差异恒假；非零只表示未证明，不能冒充真实 u64 反例。

ROBDD 的固定 tuple 变量序、严格有序子节点、唯一三元组、相同子节点归约，以及 AND/OR/XOR 的 Shannon 分解与 NOT/ITE 实现保持布尔语义。只有终态 0 接受。未知语法、类型不符、超时、节点/缓存超限及负控失败走拒绝/未证明；没有回退到“通过”。

### 3.5 实际结果、公开表复核与成本

[run_proof.py](../wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_structural_refinement/run_proof.py) 读取并核对 42 项 pin；原五 query 与逐项结果必须匹配旧 validation，旧第五必须仍为 UNKNOWN/OOM，旧 terminal 必须仍为 exit 1。新模块从核准源码字节直接加载。实际 RESULT 记录四模块加载 SHA、协议 SHA、42 项前后身份一致；本次重算这些公开源和记录中的身份相等关系，9 项 SOURCE_MANIFEST 与 3 项 OUTPUT_MANIFEST 均匹配。

| 预声明检查 | 原始实际记录 |
| --- | --- |
| 正确同时 let 命题 | BDD 0 |
| 错误顺序 let 命题 | BDD 1 |
| 完整原第五差异 | **BDD 0** |
| 仅将 machine 非法域返回 2 改 0 | BDD 65，未证明 |
| 反向最终 unsigned 比较 | BDD 3478，未证明 |
| 未支持 signed `bvslt` | 构造阶段拒绝 |

单次工具会话 14150，终态 exit 0。原 RESULT 的内部 wall 为 0.466045613 秒、CPU 为 0.352373677 秒、最大 RSS 为 19,264 KiB；单 CPU、nice 10、地址空间门 512 MiB。没有观测 cgroup OOM 计数。新增 solver query/import、被检 native、模型/训练调用均为 0。以上是该消费者自己的计量边界，不是整个历史研究或发布的端到端成本。

本次对 DERIVATION 的公开结构做了独立只读核对：577 个 typed DAG 节点唯一且引用向后；3,479 个 BDD 节点唯一、约简、有序且引用向后；44 个变量；308 项规范化映射保持类型；125 项布尔映射引用合法；98 条重写的引用、类型和规则计数一致；原 assertion → 规范化节点 → BDD 0 的连接成立；六检查与 RESULT 相同；17 对终态构成完整对应并引用原 caller 数组。

这里未重新计算规范化、Shannon apply、覆盖并集或互斥交集，故不称为第二次语义证明。结构校验保留了四处超出 JavaScript 精确整数范围的 JSON 整数字面量：初次普通 Number 解析会合并不同 u64 常量，改为保留原整数 token 后表项唯一性成立。该解析修正只涉及本审查的内存内元数据读取，未执行或修改被审代码、原输出或阈值。

### 3.6 有效进展与剩余边界

当前可以承认：**同一固定最终映像与 Core 的全原始输入 return/abort/caller-byte 精化，已由旧四项和新有限规则第五项在既有可信模型内组成完整证据。** 这一进展使“第五义务仍无任何完成路线”不再是截至 7435 的准确说法。

仍然保留原 Python Core/x86/ELF 语义、canonical Core 验证器、前四项固定求解回执、新解析/重写/BDD 实现、Python/OS 和执行记录完整性的信任边界。loader 必须映射被检查字节，abort 必须按原合同立即绑定且不返回，caller 必须提供有效栈，观察模型仍为顺序调用。未证明完整硬件 ISA、全 HIA、并发/信号/故障/侧信道，也未证明真实训练模型满足门的数学前提。新结果不授予执行、checkpoint 晋级或生产替换权限。

## 4. 两项资格归档：限定内容覆盖

本节仅全文读取、校验每包 `README_ZH.md` 与 `PUBLICATION_SCOPE_V1.json`，共四件；全部 141 件文件仅作完整树元数据盘点。以下为这些固定摘要和范围文件所报告的实际结果，未逐行审查其全部科学源、原 QUALIFICATION、journal 或全部运行回执，亦未重执行。不能将 HIA 的 26 件深审覆盖移用到这两包。

### 4.1 同任务 critic 版本合同

[critic README](../ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_critic_contract_qualification_v1/README_ZH.md) 与 [范围](../ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_critic_contract_qualification_v1/PUBLICATION_SCOPE_V1.json) 报告固定 **8 正例、44 拒绝例、共 52 案全部通过**；任务/版本、bank 身份、query 快照、owner freshness、错误响应与 active-run 重绑定等元数据门得到这一有限案例资格。

权限仍为 `DENY_ALL`，`external_receipt_truth_verified=false`。新 owner、weights、generation、训练回执是明确的元数据 fixture。没有真实模型拟合、recollection、critic 推断、native、数值 NDU root 或训练更新。既有 21 行 calibration train bank 曾参与原拟合，不是独立测试样本；元数据链一致不等于外部回执真实。此包提供未来编辑/critic 接入的身份和版本约束，尚不提供真实神经 critic 的误差、regret、收益或准入权限。

### 4.2 E_t + C 结构化上下文

[上下文 README](../ndu_portfolio_continuation_20261229/natural_inputs/structured_context_qualification_v1/README_ZH.md) 与 [范围](../ndu_portfolio_continuation_20261229/natural_inputs/structured_context_qualification_v1/PUBLICATION_SCOPE_V1.json) 报告普通 Colab CPU600 的一次固定资格：已准备训练样本中图像、语音各一条，CPU float64，两模态分别执行。计量为原模型入口 2 次、结构化流 24 个、反向传播 4 次、有限差分 16 端点/8 配对、实际 advance 的 E_t+C 检查 1,012 次；训练更新、NDU 标量 root 和 native 均为 0。

资格报告零 head 保持原函数/原梯度，并使 head 获取非零梯度信号；同时覆盖保留 E/C、重复周期、reset 及污染后的拒绝。这是固定样本的接线和生命周期进展，未证明质量提升、跨模态联合条件律、任意参数的梯度误差界或泛化。恢复限定同一可信进程中的 no_grad 状态恢复，不是新 PID、owner fencing 或崩溃事务验证。

该实际环境为 Python 3.13.18 / Torch 2.14.1+cpu；不能由此替代本轮固定 Torch 2.9.1+cpu 的 flow 资格。报告的 16 个私有 Tensor 是该上下文归档载荷计数，不应与 WSP 历史 16 件重建输出诊断混为同一实验或新的 16 份独立样本。原私有 Tensor 未发布到 Git。

## 5. 对本轮 HCSN / WSP 与历史 16-cache 结论的影响

本次唯一需要明确更新的 blocker 描述，是固定 NDU 门的模型层第五精化义务已有新的完成证据。原 v1/v2 历史失败记录与前两次固定审计原文保留，由本报告补充截至新固定 head 的状态。

旧 WSP 85 个直接项全部未改，原 16-cache 结果与其输入身份保持不变。此前同批 16 件已保存重建输出的重复域/曲率诊断，仍是**同批重复分析，不能计作独立泛化证据**。新 167 项未包含本轮 WSP ridge/GD 实验路径，也没有新的同支持训练对照可改写其结论：本轮编辑胜父 checkpoint、但开发集零输出强于两臂的失败比较必须保留。

结构化上下文资格支持有限样本下可微接线与状态管理可行性；critic 资格支持版本合同接口。它们尚未闭合真实任务的推广收益、全模态大模型规模或普遍替代 BP/GD 的证据缺口。新有限规则证明提高固定 HIA gate 的可核验程度，其作用是守住实现合同；它本身不产生权重或网络能力。

## 6. 访问终止与交付

全部精确树、167 件清单、127 件交叉集合、HIA 全 26 件及另两包四件摘要内容均在限额前取得。2026-12-30 09:59:02 UTC，即用户时区 04:59:02，额外读取旧第五 SMT 原文与解析 c8 短 SHA 时，GitHub 返回 API rate limit 403。已保存结构化响应未暴露 Retry-After、X-RateLimit-Reset 或剩余额度；不推算恢复时间、不重试、不绕过、不再刷新 main。完整 c8 身份由 root 已推记录补齐，旧第五来源复用边界见 §3.1。

本次只新增 `MAIN_ADVANCE_3_MANIFEST.json`、`MAIN_ADVANCE_3_REVIEW.zh.md`。未修改前两次报告、README/index、workflow、科学代码、checkpoint、原结果或远端。主清单纳入所有差量路径，无需另外的大型 gzip 清单；两件均小于 512,000 字节。

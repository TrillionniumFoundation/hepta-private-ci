# A5a 原生数值与 A5b 发布适配的交叉复核记录

日期：2026-12-21。本记录是源代码、数值合同和证据边界的复核，不是生产采用证明。它不属于 `build.py` 的 `SOURCES`，不得补入已封存构建输入。

## 1. 当前结论与证据层次

| 对象 | 本记录的结论 | 证据边界 |
| --- | --- | --- |
| A5a Q24 affine head | 有界整数等价性成立；独立交叉审阅未发现数学或源实现阻塞 | 审阅 `CONTRACT_ZH.md`、`generate_source.py`、`reference.py`、`verify_native.py`，并与原 `CellHeadV1::evaluate` 比对；不能从静态审阅推出实际编译成功 |
| 新 HIA 程序执行 | 主执行代理已报告真实 B3 构建及 28 次 HIA 调用成功 | 4 次真实 A5a baseline/candidate 调用逐项与原 Rust 一致，24 次固定边界调用，合计 8 次拒绝均零写；本记录不冒充原始执行日志，精确 artifact 身份以主执行代理封存 receipt 为准 |
| A5b publication adapter | `PASS_STATIC_REVIEW_ONLY`；本次发现的原 registry prefix 绑定缺口已修正 | 本审阅者未运行 Rust 测试，代码中的 assertions 只证明测试意图；根代理另行执行并保存的结果才是动态证据 |
| 学习改进、独立评价、选择、激活、普通 Agentd、RSI | 此记录不作通过判断 | 数值等价、真实 publication ACK、策略更优及实际授权采用是不同命题 |

HIA 数学与源实现由架构审阅代理交叉检查；A5b 四个新增 Rust 文件由 cell implementation 审阅代理独立检查。HIA 程序由后一代理实现，A5b 由前一代理实现。上述分工保留了独立检查，且不把作者自己的 reference 比较当作唯一证据。

## 2. Q24 数值证明及执行合同

令 `Q = 2^24`。本切片只承诺 HEPTACH1 有界 profile：输入宽度 `1..64`、action 数量 `1..16`，权重、bias 与 features 的绝对值不超过 `8Q`。每行先完整求和，再统一除 Q：

\[
A_r=b_r Q+\sum_j w_{rj}x_j,\qquad y_r=\operatorname{trunc}_0(A_r/Q).
\]

单个乘积幅值至多 `64Q² = 2^54`；包含 bias 的任意累加前缀满足

\[
|A_{\mathrm{prefix}}|\leq 8Q^2+64\cdot64Q^2=2^{51}+2^{60}<2^{63}.
\]

因此在先验证全部输入范围的前提下，HIA checked i64 加乘与原 Rust i128 累加得到相同整数。界限同时排除 `i64::MIN`，使取负和绝对值安全。先取幅值、unsigned shift-right 24、再恢复符号，等于向零截断；负数非整除也与 Rust 一致。没有对每项提前除法、Q12 重定标、half-up 或饱和操作。[实现](generate_source.py)；[独立整数 reference](reference.py)

所有行先计算及验证，通过后第二遍写出；输出范围超界或 uncertainty 为负会在任何写入前拒绝。abstain 使用严格的 `uncertainty > threshold`，等于阈值不弃权。三块独占、不重叠的 caller buffer 是 ABI 前提；shape 与 header 在循环前检查，全部数值参数在算术前检查。最大 caller tensor payload 为 5120 字节，成功调用最多 2304 个 dot 乘积；这些是合同界限，不是 RSS、吞吐或速度优势测量。[合同](CONTRACT_ZH.md)

原生 ABI 只负责 action logits、value、uncertainty、abstain 的数值。Rust 原 owner/decoder 继续负责 cell、generation、encoder、feature provenance、原材料及授权；本切片没有制造这些证明。实际 A5a 验证器读取已存在的 material、completion、原 candidate bytes、native JSON、原 features 和原 Rust readouts，再执行 HIA；它没有重训候选或换用新标签。[验证器](verify_native.py)

### 纯文档修正：29 个 signed bits

允许值域是闭区间 `[-2^27, 2^27]`。28 位二进制补码整数的最大值为 `2^27−1`，所以需要 29 个 signed bits，i32 足够。原合同写成“28 个带符号有效位”是文字错误；生成源从一开始就使用 i32，数值实现没有这个错误。

| 合同版本 | SHA256 |
| --- | --- |
| 实际构建时的原始 `CONTRACT_ZH.md` | `d12e307d3621edf4dacd3c12d041713ef764befceb01bb8b9a251dac534b873a` |
| 仅更正此句后的工作树版本 | `8e6bb0b3edbb77c7b653b17a3fccb8a7be9de2e4e7f7eda6fd55137a0441284a` |

不覆写原构建快照，不把新合同 SHA 回填到历史 receipt，不重编译或改数值代码来掩盖此差异。构建输入集合曾包含合同，因此当前源目录的合同 SHA 与实际构建 snapshot 有这项已解释差异。运行时程序、reference、verifier 和构建代码均未因这项修正变动。

## 3. A5b 的独立静态复核

复核范围为 [publication.rs](../../seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/temporal/publication.rs)、[publication_lineage.rs](../../seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/temporal/publication_lineage.rs)、[publication_fixture.rs](../../seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/temporal/publication_fixture.rs)、[publication_tests.rs](../../seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/temporal/publication_tests.rs)，并跟踪原 artifact owner、current registry、source admission 和 `FrozenCellActionHeadV1` 的被调用合同。

### 原 source 与 action 解释

`prepare_action_publication` 重新读取真实 Completed，复用 A5a 严格 handoff，并从原材料的 HEPTACH1 payload 构造原 parent native interpretation。`Lineage::bind` 要求原 parent manifest 的 payload digest、generation、source profile 和 action binding 一致。action binding 包括有序 candidate IDs，不能发布后才另行解释 logits。测试使用已预先绑定 action 含义的真实五维 parent；没有给历史二维 completion 补零或修改其材料。

### 两种编码与历史 lineage

child payload 是原候选的 native JSON 编码；lineage 分别保留原 HEPTACH1 candidate digest、native payload digest 和 semantic head digest，并继承原材料、completion、training use、评估输入 pin、数据集和完整 ancestor closure。closure 有界且拒绝断链、重复、无关节点和不递增 generation。这里的 material/completion digest 是 canonical payload 身份，不冒称整个 journal frame 或文件的 digest。

### 原 registry prefix 缺口及修正

初稿为了允许 child 发布后 CURRENT 合法前进，将新 source receipt 的 registry 部分替换成原值，再比较其余字段。审阅指出：单靠调用者新载入 cache 的 revalidation，不能证明 current 仍延续原训练材料所绑定的历史。

修正后的 `require_original_registry_prefix` 在实际 owner 的 current-view revalidate 后，独立核验原 storage binding、原记录数非零、current 记录数不倒退，以及原位置的 chain digest 等于原 receipt 的 head digest。随后才允许比较其余 source 不变量。`original.records == 0` 在下标 `records - 1` 前短路拒绝。同链追加仍可通过，不修改原材料字节。新增测试覆盖原 storage/head 不一致、未来记录位置及空历史，已有成功 publication 测试覆盖合法追加。本次静态阻塞由此闭合；是否全部实际执行通过以根代理测试日志为准。

### ACK 与 postcheck 不能相互替代

适配层消费由外部 issuer 已签发且逐项匹配的真实 publication request，调用现有 owner writer。返回对象分别保留 writer result、精确历史 ACK、source postcheck 和 artifact postcheck。即使 postcheck 失败也不擦除已发生的 ACK；source 已失效时重试不再启动 writer，但仍查询历史 ACK。两次 postcheck 独立执行，不因其中一个失败而短路另一个。

代码明确这是顺序观察而非跨 owner 原子事务；并发失效窗口没有被声称消除。`AuthorityPosture::DENY_ALL` 保持，未添加 selection、activation、model-update grant 或伪造 ridge receipt。测试中的 close/reopen 是同一进程内冷读，不能自行改称跨进程恢复证明。

## 4. 本次审阅的源身份

以下为审阅时、最终统一格式化之前的文件字节。格式化后应保存新投影或差异身份，不能把此表冒充格式化后快照。

| 文件 | SHA256 |
| --- | --- |
| `cell_head_affine_q24.hepta` | `e65d4d387cb7df803a1121c4252c4eb339ec34c32504457211842b592c3a9a29` |
| `generate_source.py` | `23835e03352db4691fb9ca499a7a625c0920784a860ab88e1215d0344a9e0c9d` |
| `reference.py` | `451e1df30cdaddca0fe90611e98f0a0e8764cfb728bd8bd805bc8e1782cc17c2` |
| `verify_native.py` | `8dff3976bb35f90c9d386d551b4a8e0ce715d96b709fa3461f0434d6085996a3` |
| `build.py` | `a4a5af2d945f56694775d5a746e7c5560286cc2c3100cbf9854cf031a361bdba` |
| `publication.rs` | `fa7ac2e6e617b078c844fe66e3b2214748c262c99a8ce16782a4314f907d6f48` |
| `publication_lineage.rs` | `5e906cd3d408ed105ecaa739e7dda791f91ce077eba0d46b4d3d260fcd73d41d` |
| `publication_fixture.rs` | `d14894ae51a87072b2fb197ade46eeaa5d42376d4df0d693e3dacc61abd2480a` |
| `publication_tests.rs` | `fe7271ec4c82e35d3fb25f26ddccbb314efa661154287083e6f2e83c00e431fb` |

## 5. 对后续结果的解释边界

真实 HIA 比对能够闭合这个固定宽度 head 的整数前向可表达及实际可执行性。真实 artifact writer ACK 能闭合既有 owner 对精确候选的发布路径。这两者都不能证明候选优于 baseline；本轮 A5a 两行示例的 candidate SSE 反而更高。独立评价认证、任务收益、选择、激活、持续学习稳定性及生产入口接线仍需要各自的真实证据。本记录不以更多编译次数、理论界限或 source assertions 替代这些验证。

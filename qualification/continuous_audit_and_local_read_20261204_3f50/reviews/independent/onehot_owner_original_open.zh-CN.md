# OneHot B1 / B2 原冻结版的独立源码审查

结论：**SOURCE_ONLY，保留 `IDENTITY64-01` 为 OPEN；在其余已读范围内未发现另一个确定阻断。** 该问题已与 root、作者对齐，作者准备独立后继，本文不改写 B1/B2 原冻结，也不提前判定后继已修复。没有执行 formatter、Cargo、项目测试、模型或新的数值实验。

## 1. 固定输入及精确回构

| 层 | manifest SHA-256 | 完整 patch SHA-256 | 增量 |
|---|---|---|---|
| B1 typed Candidate | `0d83b7e5e9ac0d0b418faf59004785532833f4266a0eb25d7d660c6413d749aa` | `f7165fe3fc56b5eb9f905b32effc4af9d8745860dfa8b779bdba4f1a2a3f65e5` | 10 路径，461+/24− |
| B2 durable production | `65b86237d3407461e864df11093fb7eb756835a126ed0e034b1864ec6427d3dd` | `9f24f7cf05132a2908b30417a35f066f87e187eb6ee7e18a52a59c0f1afbb831` | 8 路径，526+/7− |

已全文读两片全部增量、四个新正文、B1 两个测试、两份说明和实际相关父函数。每个 after/before 均核大小、SHA-256、Git blob；依次以 Root V4 → 已审数值 proposal → B1 → B2 构成精确父链，新增路径在该记录输入中缺席。独立重生两份完整 patch 全字节相同，并用原 hunk 行号/上下文零搜索、零 offset 回构全部 after。没有物化整 workspace 或声称远端全树缺席。

另逐字比较了以下原片段：

- B1 原 retention → changed parameters → Candidate/NoUpdate → propose 一次尝试与原结果重放完整尾部：6,646 B，SHA `1370996949d7f6624a1dc2fecd2093ee499ffb5ee95c9265b0748a38e47ad4d8`。
- B1 原 Legacy/Dual 两个 fit match arms：2,109 B，SHA `55e5add2377fbc53ca63b3004110f36cdb1c7675a04f5ab155102a17d7d37b21`。
- B2 原 admit、两次 current authority、实际 propose 到原 dual observation 的连续段：3,600 B，SHA `dabb20a3381c36931b175ec351780d88eb55824a7ef8ae7eeefb118d3733e425`。
- B2 原 persist 与 next_anchor 整个尾部：2,092 B，SHA `abfface052a8bc85a0ff564994b263ff4274ec56687594f9f7c5412cceb43d19`。

这些是源字节不变的证据，不是对原函数重新运行。精确实体路径和依赖读取范围在 `SOURCE_READBACK.json`。

## 2. OPEN：新 identity64 域未绑定 input digest 与实际 feature values

Root 首先指出 B2 cold parser 只要求 input digest 非零、用它做 retention 排除，却没有重算 `canonical_shared_encoder_input_digest_v1(values)`。我独立沿实际 generic SharedEncoderOwner 和 B1 live constructor 检查，确认同一缺口也适用于新 live 数值域。

实际 `SharedEncoderOwnerV1::new` 明确接受 opaque、由调用者负责其语义的 encoder identity。它验证 request 的 input digest 等于 request input vector 的规范摘要；又验证 output 的 feature digest 等于 output feature vector 的规范摘要，以及 request/generation/encoder 回传一致。**它没有要求输入向量等于输出向量**，这是支持一般 encoder 的正常语义。

因此源码上可以用真正的 SharedEncoderOwner 和一个合法 generic driver，将两个不同的合法输入分别编码成相同的 Observed `e2·Q` 输出。两个 batch 的 input digest 不同，feature vector/feature digest 相同。无需伪造 private batch，亦无需破坏摘要：driver 对每份 request 返回匹配的 request metadata 和正确输出摘要即可。retention 的 parent/candidate 两代仍可通过同样真实 owner 编码成相等特征。

B1 当前只额外检查 LocalRead encoder 声明、64 维 onehot、训练列 2..17/retention 列 0..17；既有 `validate_retention` 按 input digest 排除训练重合及 retention 内重复，没有替新 identity profile 证明该输入摘要是这些值的规范摘要。B2 对 retained rows 检查 feature digest 和非零 input，再按 input set 排除，同样遗漏该关系。于是不能仅据当前新入口的检查声称数值输入不相交。

限定很重要：实际 Worker 私有 `LocalReadDriver` **确实**返回 request values 的原样副本并核 canonical input hash。其正文 11,117 B / `1b2a7cbdd05868b060aab6ab0c27c00cd9b22b1c76e6c758b54f0aea346c0abb` 已核 Root V4。上述是公开新数值域的验证缺口，不是已观察到 Worker source capability 被伪造，也不是 native 复现。它不推翻给定实际数值行上的 Schur 目标或整数残差证书；影响的是新 profile 对输入身份和训练/retention 分离的额外承诺。

建议后继在新 numerical/live/cold 三入口统一要求 canonical input digest(values) 相等，保留原 generic Legacy/Dual 语义。真实 owner 的非 identity 输出控制和 cold row 换 input 的反例应验证这个新门；不能直接构造 private batch 或只改测试声明。新 hash 工作还须单列在原 hash/encoding 成本说明中，不能称原 `64n` 形状 inspection 已计入全部哈希 CPU。

原 B1/B2 保持 OPEN，后继逐字 diff、测试定义和域分派须单独审查。本文没有修改任何源码。

## 3. B1：实际 learner 与原 retention/重放后缀

新 plan 和 dataset 采用独立 LocalRead/OneHot 域，原六字段 Legacy plan 不变。`PlanRef::OneHot` 和私有 onehot observation slot 只在显式新 constructor 启用；原构造器补 None，原 Legacy/Dual fit 代码全字节保留。新增 getter 给出数值观察，不授予 source、ModelUpdate 或 adoption。

constructor 复用原 binding/supervision/context、真实 SharedFeatureBatch、scope/代次/成员、targets 和原 retention validator。训练行数仍通过原 Dual shape bound 限为 1..31，retention 明确 1..256；Observed 类数最多 16 不等于训练行数最多 16，同类不同 row 的重复训练仍允许。初始类只可用于纯数值 retention，不能成为 Observed 训练来源。新 helper 扫描完整 64 维，拒绝零向量、多个 Q、其他非零值以及越界 class；其输入身份关系仍是上节待修点。

新 proposal 返回的真实 artifact 仍经过原 artifact 编码与冷解码，随后进入原 retention 后缀。原 correctly-classified action 不可退化、value/uncertainty/abstain 不变、output-delta、总损失门、changed parameters、generation 与 Candidate 生成全部保留。同一 request 重放原成功或失败 attempt，没有第二次拟合；NoUpdate 不生成 candidate artifact。

两新增组件测试是真正 original Fixture + SharedEncoderOwner 编码：零父的一行训练使两个真实参数变化，原 canonical artifact 冷解码，同 request 原 receipt 重放；已符合标签的父参数产生 NoUpdate。另以共享 bias 使原正确 retention 行动作变错，必须被原 guard 拒绝，即使 aggregate loss 容忍设置很大。两个 completion 预算各少一项及 Initial 训练行有提前拒绝定义。这些测试均未运行，不写 PASS，也不替代真实 journal/source/issuer 资格。

## 4. B1/B2 预算与生命周期

新预算保留 shape inspections、proposal products、divisions、statistics products、certificate products、bound squares 和数组 payload 的独立字段。`cost` 先检查 1..31/1..256 与 plan，再核 numerical budget、completion integer verification 和 feature-inspection 上界。有限边界内求和不接近 u64 溢出。

owner 的 steps 是命名标量项的保守和：一次 proposal、原 statistics/certificate 及其一次 completion 重算、三轮材料检查和两头 retention affine products。working bytes 使用原保守外壳加新 numerical payload 和整头数组。它不是实测 CPU、FLOPs、收费、wall-time 或进程 RSS。

现 B2 的 live 完成链确有三次 material 扫描：原 completion::validate 一次；新 decode 委托原 completion::decode→validate 一次；decode_evidence 再一次。单个 completion cold decode 两次；完整 journal reopen 的 admission validation 另一次。constructor、preview/admit、JSON、摘要、授权、磁盘和 witness 的成本另计。未知状态/取消不保证这些成本为零。修正 identity64 时新增 hash 的成本说明应继续保持这一区分。

新 observation 仍在原 numerical fit 返回后保存，故 retention/deadline 后失败可保留已实际产生的数值提案；它不会自动成为 Candidate。成功/失败都由原 attempt 缓存，不能把持有一个 getter 当第二次进入 fit 的许可。

## 5. B2：独立持久化域与原授权入口

新 dataset、complete-use、admission、completion、numerical-evidence 各有明确新域。canonical dataset 前缀只是有限分派；完整 tuple decode 后还要求规范重编码字节相等。异常或另类格式落原严格 parser 并拒绝，没有把任一摘要任意解释成新域。

parser 核 parent artifact、完整 supervision context、scope、frontier、source receipt、credit、原 plan 的所有字段、训练/retention 行与代次、onehot targets、feature digest、numeric shape 和预算。row id 全局唯一，训练 input 重复允许，retention input 不得与训练或此前 retention 相同；其 identity64 关系按前述保持 OPEN。它只产生数据和检查结果，没有重新构造 live SharedFeatureBatch/learner/permit。

原 journal preview/admit 仍从实际 learner 重建 inputs，外部 preview 无法替代 authorization owner。原 source-use 与 ModelUpdate 各自 current read、admission persist，以及 run 前再读和逐字段相等门完整保留。它仍是顺序读取，不能宣称跨 owner 原子撤回；已经开始的实际 fit 保留原事实，后续使用另需当前权限。

旧 profile 的 encode/decode 明确委托原 Dual/Legacy 代码；错误的 dual evidence 与 OneHot evidence 组合拒绝。store 仅增加新历史 evidence slot，原两帧、独占原文件、header owner、current witness、persist/anchor 和未知结果恢复机制未改。新的 readback_onehot_evidence 先走原 exact-key readback，不铸造 live fit。

## 6. 冷证据的数学范围与参数冻结

OneHot evidence 没有 Dual 的 K-condition 或 floating residual 字段，也没有伪造其数值。历史 time 字段只校验内部可表达的一致性，不认证当时浮点执行或真实墙钟成本。

冷 decode 先走原 ordinary completion 校验，再验证新 evidence 的 context/plan/parent/candidate、十项 cost、lambda、行数、动作数、时间关系和完整参数 delta。使用现有 `verify_dual_history` 的共同整数 S/T/残差 kernel，不调用 Dual fitter。该 kernel 名称虽含 dual，实际输入仅 retained rows 和 parent/candidate；其原形状/邻代/完整冻结辅助尾部与精确 gap 检查仍适用。

新域额外逐 action/column 检查未出现的训练 class 权重保持 parent。共享 bias 仍可改变，这与实际 Schur 公式一致。证书绑定真实完整量化 candidate；数值 proposal 的末次量化逻辑没有在 B1/B2 中另写一套。B2 不重演浮点求解，也不重演 retention；历史 completion 的原结果仍依赖原可信 writer，不能据冷 JSON 升级成执行证明。

Candidate relation 要求 completion artifact 等于 evidence artifact，steps/payload 等于该计划原 bound；NoUpdate 要求参数与 parent 相同；成功必须有 evidence，真实失败可保留已产生提案或没有提案。receipt/certificate/history 的 authority 全部是 DENY_ALL。新的层没有完成生产 issuer 或任何默认激活。

## 7. 结案边界

除 `IDENTITY64-01` 外，在已读源范围未确认新的类型、借用、私有字段访问、范围/冷分派或原门后缀问题。这个结论不等于通过 Rust compiler，也不预判后继 B3 测试。

B1 的两个测试目前只是定义；B2 production 切片没有新测试，作者正在另封 B3。原 Worker、Hepta LocalRead export 仍只接受原 Dual profile，新 OneHot 不可改 tag 冒用它们的资格。完整组合、格式、真实 journal 回归、模型/worker 入口和任何跨库 handoff 必须按实际新源码另走原门。

本回执保存原两片 OPEN 状态及完整身份。后继解决身份关系时应追加 closure addendum，不覆盖此原审或任何既有 FAIL/UNKNOWN。

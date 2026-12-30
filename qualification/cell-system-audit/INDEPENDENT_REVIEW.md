# 冻结 native 学习、原 owner 消费与 HIA forward 的只读审查

## 结论与审查范围

本次审查未发现足以推翻两份正式证据所声明的有限结论的错误：冻结 native 学习参数确实经过原研究 owner 的独立规则迁移、联合模型采用和后继消费；独立 HIA Q24 forward kernel 的已记录响应也符合声明的数值语料与旧参数回归合同。**两项结果尚未构成同一条 native forward 后继消费路径。**

这是对已冻结源码和已有证据的只读复核。没有重新运行正式 runner，没有编译、加载或调用 native library，没有训练模型，没有新增效能实验。此次审查新增 native 调用数为 **0**。写入内容仅为本文件及 [INDEPENDENT_REVIEW.json](INDEPENDENT_REVIEW.json)。名称中的 independent 表示额外的源码和证据复核，不表示外部独立评估机构、隔离的评估权限或新的统计独立性。

机器可读记录的 SHA-256 为 `d905b62563c2da1a180dd233ab3adcc452b69ac597aed30f1cea4ff4a749fa72`。其中逐项保存两份 archive 的成员哈希、82 条 source pin 比较、38 个 compiler module 的 pinned Git blob 比较、原始 receipt 身份、status 分布、源码依据和限制。审查记录时间为 `2026-12-15T04:47:01.288044+00:00`，这是复核主机的 UTC 时钟，不是新增实验时间。

## 1. 被审查证据的不可变身份

| 项目 | HIA native inference | Native policy consumer |
| --- | --- | --- |
| 冻结 source commit | `616e2c1794badfeca74f1a612eef00a3b04f12ad` | `74f5aa007682097b2bcda14ae2f93acb5ff07105` |
| Archive | `cell-hia-native-inference/evidence/run_01/raw_native_inference_run.tar.gz` | `cell-native-policy-consumer/evidence/run_01/formal_001.tar.gz` |
| Archive SHA-256 | `e19c186e544cc6d58f02fd7881df7b88720f77dfec3fb0a45583cd95c2819297` | `4df640cb79534497c1790b12ea3955a20187dbf877b39215b84a0169803efc0e` |
| Archive 字节数 | 1217031 | 2229076 |
| 完整核验 archive 成员数 | 22 | 64 |
| 外部 MANIFEST SHA-256 | `627f52c8e8be33dad4a34e7b19499f93e65308d92286a575c14c58f4ea0e85f2` | `da47092828259c522eb326d52952d66da082857d6f48a67fc9bb067b63ecbc72` |
| 正式 REPORT 成员 | `formal/run/REPORT.json` | `formal_001/REPORT.json` |
| 正式 REPORT SHA-256 | `bd87449a0338910cfab681d315f46d613ceb550d04f66476b7b2403f1bc84fcc` | `2e0eedbc56fa58e769e7b117bb747af68928904a6326cae03b1a66feea7d9c79` |
| Protocol / freeze SHA-256 | `496fc67ddf4c7de54f52c18f31bf2f92a4364d23b1fd8e93de688369842dbd60` | `9c2173c8ef862eaef3bd231246e481bbd6e20ad4218f087ed3a42a0c1a37bbc2` |

上述路径相对于 `qualification/`。Inference archive 同时保留 development 和 formal evidence；本次数值结论只读取其 `formal/run/` case 和 report。审查以 `tarfile` 在内存中读取成员，没有提取或执行 archive 中的代码。

两个 archive 的完整字节 SHA、文件大小、成员名称集合、成员数量和全部 **86 个成员**的 SHA/大小均与各自现有 manifest 一致。Consumer archive 的 104 个 immutable 引用文件没有在本次重新构造为完整运行目录；其原 source pin 另外核验如下，不能将这项审查描述为“重新运行可复现性测试”。

源码身份核验包括：

- Inference 的四个 source 文件：工作树、正式 archive 中的 source snapshot、冻结 manifest 和指定 Git blob 完全一致。
- Consumer 的六个 source 文件：工作树、正式 archive source snapshot、正式 report 和指定 Git blob 完全一致。
- Consumer 的 21 个研究依赖：与 `f63b4febf734fef99fd8b29e337b3e0ca1fe74a0` 的对应 Git blob 一致。
- 原 provider 的 51 个 Python 文件：工作树哈希及整个 Python 文件 inventory 与已固定的 source manifest 一致；其原来源 commit 为 `b98332e42a15986c576b7adbdaf6bd53a10c4d65`。这里不声称另对这 51 个文件做了 upstream Git blob 比较。

冻结源码没有因本次审查而变化。远端发布状态不是本次只读证据审查新验证的内容。

## 2. 原 owner 的政策迁移、模型采用和消费链

完整阅读了 consumer 包的 `bootstrap.py`、`frozen_candidate.py`、`policy_path.py`、`run.py`、`PROTOCOL.json` 和 `README.md`，并追溯原 owner、population、component、native wrapper 的相关执行路径。

`policy_path.py:30` 使用既有 `PolicyCellOwner`。它继承既有 `JointCellOwner`，后者继承原 `CellOwner`，共同使用原 `owner.sqlite`、intent journal、population、history、checkpoint 与 transaction 路径。实际入口为：

| 阶段 | 实际调用和依据 |
| --- | --- |
| 规则迁移 | 新包 `policy_path.py:103` 调用既有 `PolicyCellOwner.migrate_policy()` |
| 联合模型采用 | 新包 `policy_path.py:136` 调用既有 `JointCellOwner.adopt_joint()` |
| 新进程消费 | 新包 `run.py:34–42` 重新打开既有 `PolicyCellOwner` 并执行原 `serve.episode()` |
| 群组消费 | 原 `serve.py:35、46` 调用原 `owner.consume()` |
| 真正 component 执行 | 原 `joint_consumer.py:107–110` 调用 `super().step()`，到原 component 的 `step()` |

原 `policy_owner.py:28–63` 将规则迁移限制为现有 plastic cell 的 update rule 变更；其余 PopulationPlan 字段必须不变。新包 `policy_path.py:107–108` 另要求 policy-only migration 的 `current_models` 与 predecessor 完全相同。正式 `ADOPTION.json` 的实际记录满足此要求，后续 model adoption 的 source snapshot 也精确等于 policy receipt 的 accepted group。

政策资格与模型资格是两个分别绑定精确请求的 callback。它们共享可信宿主，不构成独立 evaluator authority。一次 policy acceptance 没有代替第二次模型资格。

### 四个拒绝与数据库不变的准确含义

正式 `ADOPTION.json` 保留如下实际 API 拒绝：

| 拒绝用例 | 原记录的原因 | 原 runner 的数据库检查 |
| --- | --- | --- |
| 旧规则下提交 native candidate | `candidate changed the frozen update or evaluation rule` | 逻辑 digest 相同 |
| policy evaluator 拒绝 | `host evaluator did not qualify this exact policy migration` | 逻辑 digest 相同 |
| 规则迁移后消费旧 cohort | `consumer snapshot is no longer the accepted group` | 逻辑 digest 相同 |
| 已有 policy decision，但缺少 model decision | `host did not qualify the complete joint candidate` | 逻辑 digest 相同 |

新包 `policy_path.py:18–19、55–64` 在预期 `CellError` 前后计算整个数据库 `iterdump()` 的 SHA-256。因此这里的“不变”是**数据库逻辑内容不变**，不是 SQLite/WAL 文件的物理字节不变。本次审查读取该实现及原始记录，没有再次运行拒绝请求；原记录未保存每个拒绝前后的 dump 全文，本次不能独立重算那些历史中间状态。

### PRED 与 MEM 生成路径的区别

PRED 的完整 cohort 资格链条没有遗漏真实 candidate：新包 `run.py:85` 通过原 LEARN ToolCell 调用 PRED producer；原 `owner_data.py:228–232` 要求重新产生的 candidate identity 等于固定 artifact 的 PRED identity，然后才写入模型。正式 producer receipt 为 `committed`、`state_applied: true`，PRED identity 为：

`cf2f0864459f6a585f5fc850e74843281cac186265624cb9680826ac9c304586`

因此 `known_panel()` 使用固定 PRED 的做法具有 exact identity 依据。MEM 的 native 训练重现则是读取原 committed observations 的 candidate-only 宿主工作流，并未在此包中新变成一个原 LEARN ToolCell。当前结果文件已经披露该区别。

### 两个显式 reset

原始 parent trace 的 eligibility 为 `[3362866, 5027443, -11727082, 694378, -8388608]`，确实非零。规则迁移和模型采用分别执行 `native-policy:rule`、`native-policy:models` 两个 reset；最后 eligibility 全为零，cursor 从 parent 到两次 reset 后均保持 1。

原 owner 在相同 operation ID 和 request digest 的已提交请求上先返回旧 receipt；新包还要求 transition hook 序列精确等于上述两个 operation。故已有证据支持 acknowledgment replay 不重复 reset hook。

## 3. 回放不新增 owner/native feedback 调用，但仍计算 hosted reference

下表直接来自正式 archive 中的四个原始进程 receipt，并与正式 report 的 exit code 对照：

| 进程 | 实际记录 exit code | 新 intents | native score 调用 | native trace 调用 | cursor |
| --- | ---: | ---: | ---: | ---: | ---: |
| `postcommit_exit` | 74 | 16 | 1 | 1 | 2 |
| `recovery` | 0 | 112 | 7 | 7 | 9 |
| `continuation` | 0 | 128 | 8 | 8 | 17 |
| `replay` | 0 | 0 | 0 | 0 | 17 |

四个 receipt 具有不同 PID。本次读回比较确认：中断进程的第一个已提交 episode 与 recovery 的同 episode 完全相同；continuation 的 prefix 回放完全相同；最终 replay 的所有 episode 等于 recovery 与 continuation 的拼接；replay 的 state 和 snapshot 也等于此前 continuation 结束后的 state 和 snapshot。

原 `joint_consumer.py:61–67` 在已提交且 request digest 相同的 consumer 上直接返回旧 receipt，位于 component step 和 finalizer 之前。因此“已提交的原 owner component step 与 native feedback 不因完整回放重新执行”具有源码和原始 receipt 双重依据。

**不能将这点写成“回放没有任何推理计算”。** 原 `serve.py:49–51` 每次仍计算 hosted reference MEM prediction 和两个 hosted reference GRU forward，以核对已存输出。当前正确边界是：零新增 intents、零重执行原 owner component step、零新增 native score/trace 调用；reference 计算仍然发生。现有宿主 reference 与被消费模型使用同类 kernel，属于接线检查，不是独立效能基线。

接入 native forward 后，必须增加独立的 forward native counter；receipt replay 之外的 reference comparison 应使用宿主 oracle，不应再次调用 native adapter。

## 4. HIA 数值边界、oracle 与实际 status 读回

### 算术边界

令 `Q=2^24`。对于 `1≤n≤256`、`|w_i|≤8Q`、`|x_i|≤4Q`：

```text
|w_i*x_i| ≤ 32Q² = 2^53
|sum(i=1..k) w_i*x_i| ≤ k*2^53 ≤ 2^61，适用于每个 k≤n
```

该界覆盖每个中间部分和，故 admitted domain 内的 signed i64 multiplication、addition、absolute value 和最终 rounding 都有范围保证。`score_magnitude` 先计算 negation 也不会遇到 `INT64_MIN`。行范围检查发生在对应乘法前；输出写入集中在完整扫描成功后的 finish block。

`linear_round_q48()` 对 magnitude 做 quotient/remainder/parity 检查，随后恢复符号，符合 signed round-nearest-ties-even。分类直接使用 exact Q48 accumulator 的 `A>0`，tie 为 class 0。`A=1` 即使产生显示用的 `L=0`，分类仍为 class 1。

### 独立 oracle 和量化证明的范围

`qualify.py:67–84` 使用精确 `Fraction(w,Q)*Fraction(x,Q)` 求和及 Fraction 的 `round()`，没有复用 HIA helper。正式 runner 比较整个返回 frame，成功时只有三个 output words 允许改变，拒绝时所有 bytes 必须保留。

对固定已表示参数 `theta=w/Q`，原 binary64 feature 按精确 rational 解读，`xhat=RNE(Q*x)/Q`。三角不等式给出：

```text
|zhat-z| ≤ B = sum |theta_i|*|xhat_i-x_i|
|z| > B  =>  原 logit 与表示后 logit 的符号相同
```

这一证明不覆盖参数量化、学习算法、深层 recurrence、分布转移或 floating-point softmax。旧 4,096 行只提供已知候选的工程回归，不能成为新 holdout、额外 learning gain 或 RSI 证据。

### 精确 status 分布

本次从 archive 的 `formal/run/CASES.jsonl` 读回全部 4,493 个 case。每个 case 有两次相同的已记录 native 响应；本次没有再次调用它们。

| 返回 status | 含义 | Case 数 | 原始记录中调用数 |
| --- | --- | ---: | ---: |
| `0` | 成功 | 4,464 | 8,928 |
| `1` | Core invalid frame | 28 | 56 |
| `4294967296` | ABI 拒绝 oversized frame | 1 | 2 |
| 合计 | 397 numeric + 4,096 retained cases | 4,493 | 8,986 |

所有 case 的两次 stored response 完全相同，stored canary 检查均通过，stored output 均等于记录的 oracle bytes。28 个 Core invalid 与唯一 oversized case 的 status 也都满足更严格的精确合同；所有拒绝 frame 保持原字节。这里的读回核验验证的是历史记录的一致性，不是重新运行 native kernel 或重新生成 oracle 的新实验。

有限语料不能替代编译器全域形式化正确性证明；相邻单字节 canary 不能替代任意指针和一般内存安全证明。

## 5. 两项未来 runner 断言建议

### R1：拒绝 case 应要求精确 status

`qualify.py:263` 当前只要求拒绝 case 的 status 非零。某种错误 trap 或其他非零路径如果保持 frame 不变，也可能通过此通用断言。后续冻结版本应为每个 invalid fixture 指定 expected status，明确区分 Core invalid `1` 和此次 oversized ABI invalid `4294967296`。

此次全部 stored response 已满足精确合同，故这一断言缺口没有使本次可见记录出现错误 PASS。保留现有 frozen source 和结果，将收紧加入下一版本即可。

### R2：将实际 imported compiler modules 逐个核对 pinned Git blob

`qualify.py:202、303` 的 cleanliness 检查使用 `--untracked-files=no`；`232–236` 要求模块处于 compiler root 并记录 hash，但没有逐一要求内容等于 pinned Git blob。仅凭同 root 与 tracked-clean，尚不能排除未追踪 Python 模块影响编译的情况。

本次额外只读核验了正式 report 中全部 **38 个** compiler modules：对每个 path 读取 `git show 1f42d962952a9ab76ac9d09be453d074e587b7fb:<path>`，分别比较其 SHA-256 与正式记录 hash、当前 worktree bytes。**38/38 相同，0 个不匹配。** JSON 保存每个 path、Git blob OID、三个 SHA-256 和两个布尔比较结果。该审查没有 import 这些模块，也没有执行 compiler。

后续 runner 应将这一比较纳入正式硬断言，并拒绝 pinned commit 中不存在的实际 imported module。此项建议同样不要求重新命名或覆盖现有 formal result。

## 6. native forward 真正接入 accepted successor 的最小显式迁移

当前有三个具体约束：

- 原 `population_owner.py:91–117` 精确检查 component type。未注册的 native adapter 或 `SemanticComponent` 子类不会自动得到 admission。
- 原 `bundle.py:138–154` 的普通 `shared_semantic` local update 只允许 heads，或显式允许时的 cell adapter 与 heads；不能把 numeric/provider 变化伪装成普通参数更新。
- 原 policy migration 只允许 learning rule 变化。现有固定 capacity 已用于该规则迁移，不能借同一请求偷换 forward implementation。

因此新包需要一个有界 native forward component/version 和一项狭窄、单独资格化的 execution compatibility migration。native adapter 负责计算，既有 owner 继续独占 transaction、state、adoption 与 durable publication 权限。

新 bundle 至少应准确绑定 parameter representation、native source/Core/shared artifact、compiler pin、ABI、坐标顺序、quantization、Q48 decision 和 hosted probability conversion。`numeric_profile` 与 `composition` 必须反映新执行合同；`heads`、`output_schema`、`calibration` 是否变化取决于真实表示和输出变化，不能沿用已经不准确的 digest。Lineage、predecessor、generation 必须指向当前已接受 bundle。超出 admitted input domain 时明确拒绝，不能暗中 clipping 后仍宣称 encoder 未变。

若 CTRL 继续读取概率，应该由 `A/Q²` 定义 logit difference，再按冻结 hosted softmax/sigmoid 合同转换。显示用 `L/Q` 不能静默替代精确 accumulator 的全部意义。准确能力表述仍然是 native head forward、hosted probability conversion 和既有 owner transaction。

主线 `CellCompatibilityBundleV1` 的状态迁移语义已经足够表达首次接线：

| 选择 | 本场景要求 |
| --- | --- |
| `Preserve` | `cell_bundle.rs:247–250` 要求所有 components digest 相等；numeric/execution identity 变化时不可使用，state shape 相同也不够 |
| `Reset` | 首版可显式重置 MEM owner state 与 snapshot-bound eligibility，保留 owner 不可回退 cursor、history、epoch 与预算账本 |
| `Migrate` | 若必须保留状态，需要 transform、source checkpoint、target checkpoint 和 qualification 的明确绑定 |

`prepare_cell_bundle_cutover_v1()` 产生计划，`validate_cell_bundle_readback_v1()` 检查读回值；它们不授予安装、选择或 writer authority。既有 state owner 必须在原 transaction 中执行被接受的计划、fence 旧版本并发布 durable receipt。不要另造一个接管全部权限的 native owner，也不要全局放宽现有 local-update 检查。

新的兼容迁移应精确限制 predecessor→successor、只允许声明的 MEM execution/numeric 变化，保持目标、学习规则、评估 profile、预算和其他 cell 不变；复用原 journal、checkpoint 和群组锁。它不得把同参数 implementation migration 当作新 learning，也不得重新消费已使用过的 observation receipts。

最低接线验收应同时包括真实 owner-bound native forward、明确 forward/score/trace 三种计数、postcommit 进程退出与读回、stale/denied migration 拒绝、数据库逻辑不变，以及完整 receipt replay 的零新增 native 调用。旧 panel 继续只作工程回归，新 serving cases 继续只作接线验证。

## 7. 复核方法及可审计限制

机器记录保存了实际读回成员与 per-file 比较，可按以下顺序重新做纯读取检查：先核对两个 archive SHA 与 manifests，再读取 formal reports；从 inference report 的 `compiler_module_sha256` 遍历 38 个 path，对应读取固定 commit 的 Git blob；从 archived CASES 按 case 与每次 stored call 分别统计 status；最后对 archived adoption 与四个 child receipts 做精确结构比较。

本次没有独立重放历史数据库中间状态，没有重新产生原实验数据，没有验证远端部署，也没有把 source hashes 解释成独立 evaluator authority。结论限定为所记录 source、archive 和有限执行边界。native forward 到 accepted successor 的接线、生产 owner 激活和多代效能实验仍需各自明确实现、冻结与执行证据。

# allocation 保存上界收紧消费者：独立源码与原件审阅

## 结论

**ADMIT_SOURCE_ONLY_WITH_FROZEN_HISTORICAL_INPUTS。完整读过的单入口、安装器、normal、数学上界及历史连接中，没有发现必须修正的错误。** 本结论供根审阅并安排一次有界保存算术执行；不是本轮安装、执行、收尾或新 gap 已通过的结论。三个 root review flags、passed=false、future actual=null 均保持原字。

本轮没有导入或调用 RUN_TIGHTEN、原 allocation_core/allocation_run/check_saved；没有计算新 candidate upper、投影梯度范数、gap、平方根或优化点。独立执行的是字节、ZIP、AST、原 JSON 结构/数量/来源核验，共22,121个检查通过，其中包括 JSON 键唯一性；不能用这个数替代原 checker 的40,147个数学关系检查。

## 1. 精确身份和覆盖范围

候选根为 `runtime_hia/allocation_gap_tightening_consumer_v1/source_package`，交付根为同名 `_delivery`；本报告路径均相对于 `/workspace/library-files/hepta_private_ci_29c21622_work`。

| 对象 | 字节 | SHA256 |
|---|---:|---|
| SOURCE_MANIFEST.json | 2507 | 23e9c2c08db45120720d7dad2e4f202d21e3cc7863f552087c78e83036497206 |
| SOURCE_ORIGINALS.zip | 37957 | 2de3a84002f8bd894953159609146ccaf78f47d5a0bbe21dd2d709fcfdb71a56 |
| RUN_TIGHTEN.py | 45550 | eef2fb7d20157bbc0c73421bd60e871e80dd9d29bfe65af0f8fca20f174d17bd |
| INSTALL_SOURCE.py | 7594 | 59a9795c741b324b39d75ee869280bd4be76a73b07231dd6154db23298353d49 |
| NORMAL_INSTALL.json | 59202 | 3d655a412517dc0613737a9b4bca8badc9f36dda2c6b3c3dbe50489edb5d1028 |
| NORMAL_TIGHTEN.template.json | 1156 | c1a9682854263ac9a2f737712b5959210556132ced598862391a676f383e8c7d |

全文语义阅读：RUN_TIGHTEN.py全部函数及主流程、完整外部安装器、README/PROTOCOL/RESOURCE/STATUS/HANDOFF、HISTORY、两normal、packet/input模板、UPPER_BOUND_THEORY及独立MATH_PEER。消费者和安装器各AST解析一次，未import。ZIP共14payload+manifest、15成员、99,540展开字节，全部与本地源及manifest相同。

历史数学树与内层源ZIP全部保留并核字节；语义阅读针对 `allocation_core.load_model/evaluate`、`check_saved.model/point_relations` 及trace所有权关系，不把历史整树字节校验称为所有历史函数逐行重审。原PSD、root区间、逐步递推及全域μ采用已实际独立检查的原件链作为组合前提。

READSET_SNAPSHOT.json保存最初40份候选/交付全文及SHA，最后元数据再次逐字核同；METADATA_REVIEW.json列直接读取原件的pin。两份历史ZIP在本peer的historical_archives原字保留，没有重序列化内部JSON、u64或时间戳。

## 2. 两个真实归档与独立 checker 链

两档均独立完整本地读取，核整SHA、精确EOCD、成员数、每成员CRC/字节/EOF、全部HISTORY pins和FILE_INDEX/token.size：

| 原档 | 字节 / 成员 / 展开字节 | SHA256 |
|---|---:|---|
| producer ORIGINALS.zip | 1246691 / 52 / 1239647 | b1d3efa5a11303619ebf9ab9215abf5166e28243d6f8aac3c5c739c4a5ea6a3e |
| SAVED_ORIGINALS.zip | 298063 / 48 / 291339 | 73f4144874f77dea031414760ad5ee348c45df570c2612abfc2889f2b86088f8 |

原producer为1a2c4de6647-49c7-1c5c5，原saved为1a2c4e3461f-49c7-1c674。原carrier MF为b70b577a86dcc17165a1fa5ddf34d1506adf40f69f4063626dc927224f80b142，数学MF为3dd6aca0d67a10204e8ee3c2dc7c5b2b218785dd0325964cdcb93a8b622909cf。HISTORY固定其原路径和身份，新stdin不能换档。

`normal` 将完整request的host/exe/argv/cwd/key接回start，要求唯一原job、不复用、实际launch；status须exit0/完整耐久/无超时取消重试；原logs的bytes_hex完整恢复并核offset/EOF/size、seen/stored、synced、无截断/错误。完整stdout才解析成closing receipt，其source/math/archive/role/调用数均接回HISTORY。不是仅读一个passed摘要。

`original_sources` 核全部source/math_source、前后完整tokens、历史logical root、嵌套数学ZIP；`child` 核真实角色argv/DEVNULL/数学源、独立输出、单次启动与完整streams。`admit` 将原STATE的全部12数学输出、独立checker stdout与RESULT、RESULT中每个original_pin、8case id/records/updates/gap/status、carrier RESULT和根完整admission接成同一来源链。原数学before/after也逐字一致。

原独立checker RESULT确为passed、40147 checks，并绑定全部12输出；本轮不重新运行其PSD、sqrt或recurrence。STANDALONE_ORIGINAL_JOIN.json另外证明候选5份provenance与根独立原文件相同、saved ZIP中4份producer normal原件也与根文件相同。历史root admission不能替代本轮root flags，代码亦没有这样使用。

这是固定历史资格的组合使用：换任一原档/源/normal/pin就不在本peer范围，不能凭一份passed报告接受另一批数据。

## 3. 上界的数学条件及代码映射

### 切空间强凹上界

同一原目标H在Δ4上μ-强凹，μ>0；原x可行、H(x)≤u，合法超梯度g与保存ĝ满足‖g−ĝ‖∞≤e。对任意可行y，强凹不等式及‖y−x‖1≤2给出

\[
H(y)\le u+\widehat g^T(y-x)+2e-\frac\mu2\|y-x\|_2^2.
\]

1ᵀ(y−x)=0，所以以Pĝ=ĝ−(Σĝ/4)1替换线性项；把可行差向量放宽到整个切空间并完成平方得到

\[
H^*\le u+\frac{\|P\widehat g\|_2^2}{2\mu}+2e.
\]

`tighten`使用同一原行的value[1]、approximate_gradient、gradient_error_inf及原全域strong_concavity_lower，未混点。边界点不要求梯度为零；μ=0仍保存skipped行而不除零。非光滑费用的超梯度来自同一个原active plane；旧checker的point_relations独立核其选择和四坐标符号区间，本代码再核同ĝ/e同时覆盖四区间。

代码用Σ(ĝi−mean)²和Σĝi²−(Σĝi)²/4精确交叉核投影范数。这个内部恒等式不冒充原梯度资格。`rat`拒绝非规范分式，`bounded`约束中间整数；没有把有理数转为binary64上界。全域μ来自原理论与实际checker，并非局部Hessian估计。

### 所有原费用平面的结构上界

原目标

\[
H(\alpha)=k+(r-d)^T\alpha+\tfrac12\alpha^T(B-C)\alpha
-\max_j(a_j^T\alpha+b_j)+c\beta(1-\sqrt{1+\alpha^TQ\alpha/c}).
\]

原已核B≤0、C≥0、Q≥0、c>0、β≥0：二次项和风险项均非正，max-affine费用不少于任一原平面j。因此

\[
H^*\le k-b_j+\max_i(r_i-d_i-a_{ji}).
\]

每个原平面都是全域上界，取全部平面所得界的最小值仍合法。没有添加零费用、删不利平面或把费用max换成min。代码核三组各15主子式见证的完整次序和非负号，再逐原平面消费；见证的数值正确性由原checker完整源/结果链提供。相关旧model代码独立重建Q/Hquad/主子式/Amax/μ，本次已读这些依赖。

## 4. 全333点、8例、all-min及lower不变

以下只是原字计数和旧标签，不是新上界执行结果：

| case | 原记录 | 原更新 | 原状态 | 原平面数 |
|---|---:|---:|---|---:|
| full_support_risk_interior | 129 | 128 | BUDGET_HOLD | 1 |
| strict_boundary_vertex | 2 | 1 | CONDITIONAL_GAP_CERTIFIED | 1 |
| two_zero_directions_nonunique | 2 | 1 | CONDITIONAL_GAP_CERTIFIED | 1 |
| one_zero_direction_unique | 2 | 1 | CONDITIONAL_GAP_CERTIFIED | 1 |
| beta_zero_linear_tie | 2 | 1 | CONDITIONAL_GAP_CERTIFIED | 1 |
| max_affine_nonsmooth | 66 | 64 | BUDGET_HOLD | 5 |
| beta_zero_strong_cost | 129 | 128 | BUDGET_HOLD | 1 |
| all_zero_constant | 1 | 0 | CONDITIONAL_GAP_CERTIFIED | 1 |

合计333记录、324原更新。每例best初始化原upper，随后全部原平面、全部原点按原序消费；只在严格更小时替换来源，相等留较早者。μ=0行仍记录且计POINTS。末端强制POINTS=333，同时等于各case原records之和，未挑选有利点。

原lower_record必须实际存在，该行alpha与value[0]分别按字符串等于best_alpha/feasible_value_lower；整行连换行原字写BEST_POINT.original.json。完整原summary嵌入新RESULT，lower/best_alpha/target_gap不变。每个新上界来源包含trace完整pin、原行pin、record id。新gap必须0≤gap≤旧gap且newupper≤oldupper，不将负gap裁零。

新标签REFINED_GAP_AT_TARGET/REFINED_HOLD与原标签分开，旧5达标/3HOLD原样保留。本peer没有预测这3HOLD将取得何种新结论。

## 5. 安装、normal及运行时依赖

新root为`/home/qian-qi/HeptaRuntimeTasks/ndu-allocation-gap-tightening-29c21622-v1`；install key为basename加-install，实际key加-first，输出first_saved_v1。旧producer/checker根只读不写。

完整install normal的-c参数恰为7594B安装器，stdin恰为51030B原packet，strict base64解码为同一37957B源ZIP。运行normal指向固定RUN_TIGHTEN.py与23e9…MF，stdin恰为526B模板，字段是实际API的stdin而非stdin_text。所有root、cwd、args、keys、资源literal一致。

安装器先核packet/全部ZIP/manifest/15成员/AST才create-only建根。O_EXCL不覆盖，显式fchmod0444；每个文件fsync、直接父目录fsync、全EOF读回/mode/token核验；根和新目录关系逐层同步，最终核所有且仅有manifest成员。安装不导入候选，不触发新消费者。

运行模板保持passed=false、三flags=false、actual=null。源码要求根明确审阅后置true，actual仍必须null。本peer未代填。根后续须保留正式input/normal原字及其与模板的明确差异。

消费者只依赖标准库、自身完整source tree、HISTORY两档。前后source_snapshot均核精确namespace及全部源bytes/hash/token，未见遗漏registry或隐含外部项目模块。consumer token使用JSON list，与原持久化list同型，不存在此前tuple/list比较错误。

## 6. 真实资源边界及失败关闭

消费者单进程45秒工作，关闭最多15秒且close_end≤start+60；CPU30秒soft转唯一关闭、45秒hard不延长。关闭alarm用os._exit124，不能被普通except吞掉后继续执行。AS256MiB、FSIZE64MiB、NOFILE64、CORE0，固定一个实际允许CPU、nice≥15；formalnormal90秒/512MiB/quota100。安装是另一合同60+15/75秒，normal90；未把它混为消费者工作45秒。

源≤48文件/1MiB，历史ZIP每份≤4MiB，计数原读≤32MiB，单成员≤8MiB，保留≤40MiB，输出ZIP≤48MiB、最终≤193成员。每例原点≤130、平面≤8、candidate行≤140/32KiB；总帽969，固定actual333。原操作数≤400字符/512bit、中间整数≤32768bit。独立仅测文本长度/整数bit：本批所需操作数最多101字符/166bit；不参与公式的更长原分式仍完整保留。

这些是有限失败边界，**不是45秒/AS256MiB必然足够的性能或容量定理**。未运行候选，未测其RSS、耗时或新输出行长度。触帽只能FAIL，不得扩大预算、丢原点或截正文。

完整candidate行写入并fsync后才递增已完成计数。关闭扫描真实目录前缀，FILE_INDEX保留write_completed和stream.complete；部分行不冒完整。FAILED_PREFIX包含错误、completed_cases及消费数。SOURCE_AFTER整源复核；两历史ZIP再完整读取SHA/EOF/token，任何失败均进入最终receipt。

归档O_EXCL并全量回读成员CRC/SHA/EOF，REPORT与RECEIPT置于ZIP外避免自指。最终成功需要error=null、无closing_errors、真实archive存在；内部RESULT passed并非权威。如果硬截止/CPU硬杀/存储错误阻断关闭，只保证已fsync前缀，不能由前缀推完整成功。该边界已在源码及协议明确。

## 7. 适用域和后续实际验收

**必须修正：无。** 本结论仅适用于23e9…及固定两份真实原档，是同8个条件allocation模型上的保存上界收紧源码资格。不能扩大为共享W全局最优、真实hard-codec提升、HIA/训练或另一普通输出实验；源码对应claim明确false。

根唯一可安排后续实际。须保全正式normal/start/status/full logs、最终receipt、全部candidate原行、lower/best原字、新源码前后、两原档AFTER及完整结果ZIP，并独立核新有理公式/all-min。旧3HOLD保持，不能凭本peer或内部RESULT称新gap已达标。

可复核证据：METADATA_REVIEW.json、STANDALONE_ORIGINAL_JOIN.json、HISTORICAL_FIELD_AUDIT.json、READSET_SNAPSHOT及完整readset、historical_archives两原ZIP。VERIFY_METADATA.py仅执行字节/AST/原关系/表示大小检查，不import项目；其本地实际回执单独保存。本轮没有H、原solver/checker、新上界/梯度/平方根/模型/native调用，没有Git ref写入，没有修改候选或旧历史。

# 外部 0053 checkpoint/data 与 feature extractor 独立只读审阅 V1

## 1. 结论与当前状态

固定对象为 TrillionniumFoundation/hepta-private-ci 提交 0053c2cb9cd2b61123102e885a9cb1f6124b65f0；parent 是 106f04cda6185c92454917a3e6a61fea93d6d2e4，tree 是 29fa4781a7310cbc3ef979638ca9cb4059759bd3。只审 checkpoint_data/ 与 feature_extractor/ 的 9 个新增文件，不重复此前 14 文件审计，也不追踪后续可变 HEAD。

本次新增确实补上了三个准备环节：作者报告已完成母快照五文件的完整流式哈希核验；已固定两父模型及 32/16/1 输入集合并把历史曝光范围核对到 116 个 retained job 的时间区间；提取器已实现正确层端口和完整同次前向的捕获、两个父模型分别 fresh-load，以及实际进程 admission 的交接校验。

但“真实 checkpoint 身份已核验”和“真实模型已执行”必须分开。公开 VALIDATION_SUMMARY 明确模型载入、前向均为 0，98 次是后续一次提取事件的要求，不是已观察结果。模型依赖安装、科学计划最终冻结、唯一实际提取及产物复核仍在待完成列表。独立 holdout 也没有闭合：全历史区间不重叠 holdout 和 prospective holdout 都为 0，唯一 development 输入已知与历史 applied 训练区间重叠。

三个 Python 文件已全文静态读完。实际正常路径中，admit_extract 与 verify_admission 对 PID/starttime、源码/plan、900 秒同一 deadline、8 GiB/单 CPU、affinity/nice、RLIMIT 和继承锁的主要合同一致。它们不是完全相同的输入解析器，也不代表生产 owner-advisory 门或完整科学计划已准入。启用实际前应重点处理：终态回执写失败没有完整 stdout fallback；完整 forward 的计数含义应区分“返回”与“输出验证通过”；包版本和最终 plan 的严格冻结不能从当前可选字段及元数据 probe 推断。

本审阅没有 import/运行对方源码，没有执行测试、模型、solver、云任务或 Git 写入。完整来源与已执行成本只按公开原记录引用，不把私有证据摘要当成本线程重新验证。

## 2. 来源和全文范围

源目录前缀：
research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/

9 文件共 85,754 B；3 个 Python 源共 48,347 B。已完整读取全部 9 文件，逐个重算 Git blob/SHA-256，与正常 GitHub 返回的 9 个 blob 身份一致；作者 MANIFEST 的 6 个成员 bytes/SHA 全部一致。完整表见 SOURCE_IDENTITIES_V1.json。

| 文件 | Git blob |
|---|---|
| checkpoint_data/CHECKPOINT_DATA_CONTINUATION_ZH.md | f29f972bbe6f6b88cbcad9a5809b057981725832 |
| checkpoint_data/PUBLIC_CHECKPOINT_DATA_PROJECTION.json | ab884f30ab3475f53ef8902808a1be95247d80a0 |
| feature_extractor/ARTIFACT_BUDGET.json | c196f61d418a7262a229f5511cc4de96da0e1c2e |
| feature_extractor/MANIFEST.json | 5f96aa331711b1eae4e40023cddd25341e6ad359 |
| feature_extractor/README_ZH.md | 9e86b9bae34a574b79d98a9d72f490dd9956d545 |
| feature_extractor/VALIDATION_SUMMARY.json | 893cb2b367557ab125a78f4d9787c736d388e7f3 |
| feature_extractor/admit_extract.py | 758f4f4ea7cf2f490ae22e1ef3ae06a8d51bba15 |
| feature_extractor/extract_features.py | 6790d90c52cf8a0db98e563e0320d56764ffece4 |
| feature_extractor/verify_admission.py | a4dbd38c5f84584196d7bd13d9c8c9768a8c368d |

三源身份：

- extract_features.py：28,110 B，SHA 4818efa7a537d525fa411744de8cf3c0efe5e1bdf84dc9e88e5fb976d19cf54f。
- admit_extract.py：10,212 B，SHA e7c66c5910c9d4ef867343d048862d66cba94c6dc3a4e29b2e1d1effd3749384。
- verify_admission.py：10,025 B，SHA 51d226be75c4caae3942d1b5be8a2d759eaf232c2485c6713daf73997f327736。

Git 元数据日期为 2026-12-31T11:24:38Z，作者/committer 为 Qian QI。正常 GitHub 只读响应原件保留于 ACQUISITION_V1.json。上述代码和外部运行结果不属于本线程的新科学执行。

本稿不读取公开摘要所引用的私有 355 文件证据集、150 成员便携研究包、真实模型/adapter/输入数组、六个原部署源码的私有副本。其哈希和结论是外部作者报告的证据，不在此重复取得或执行。因此本次独立确认的是公开源码、合同、逻辑和原记录之间的对应；不是重新对私有 checkpoint 作第二次全读验证。

[固定提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0053c2cb9cd2b61123102e885a9cb1f6124b65f0)

## 3. Checkpoint 身份推进了什么

此前只掌握母快照头部/manifest 身份；本提交报告五份 manifest 文件全字节 SHA 一致，并检查读前/读后的 fd/path 身份。母 manifest canonical ID 仍为 24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7。

| 来源对象 | 作者报告的读入量/身份 | 本轮含义 |
|---|---|---|
| 完整 model.safetensors | 643,835,514 B；SHA 9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204 | 全 payload 身份核验已被报告，不只是 header |
| tokenizer/tokenizer.json | 34,363,188 B；SHA 609d8f4c067cd3950f88594c5a802616cea245823836ef5848ee4fc40aab5b6f | tokenizer 文件同一性 |
| encoder/config.json | 1,938 B；SHA 83f6916d13ef0f556ac461f28308dc2bffa7ebeadee8ec9e2db5812020ea5bb4 | 原模型配置 |
| rl_agent_config.json | 472 B；SHA 25061739243b617ad88d1219ba6f8a9c86c5881ca28df024fa2d9b3b2fcc30c6 | 原 agent 配置 |
| tokenizer/tokenizer_config.json | 502 B；SHA 424b69444bf7b5809dc2cd2e36d0bd71b8055124dd24274d6db3c655d38205e7 | tokenizer 配置 |

总量 678,201,614 B，报告 CPU 0.485474832 s、wall 0.899264463 s、RSS 23,400 KiB。没有 Torch import 或模型 forward。这一耗时只能归流式快照身份核验，不能用于模型推理或训练速度比较。

新增原 F16 scorer.3 整行与 bias、scorer.1 bias 及前四行小切片，重封装 9,538 B，SHA f2cd29df142bed007ab088fb449c7ac7dd90d1bbb3d5f4f1bc815310d398f738。它能支持后续头部研究来源核对，不能作为完整模型加载工件。

两 adapter 仍分别绑定 configured_parent 候选 76d6b1… 和 latest_retained 候选 8fe51f…，文件 SHA 分别为 52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73、94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0。提取器 preflight 不只比较字符串：还对 candidate 去掉 candidate_id 后的 canonical body 重算 candidate ID，核 base_id，再读与其 adapter_sha256 相符的 adapter 文件。

## 4. 数据曝光：这次真正闭合的是分类，不是独立评价

构造 32 行固定为最新 job 声明的 training row IDs；保护 16 行按声明的输入选择规则固定；development 仅 1 行。三个 JSON 的固定 SHA 已写入提取器常量，角色和数量不能由 plan 改成另一数据集。

公开历史核对给出了关键区分：

- retained job 共 116，声明/预留的不同训练 row ID 为 4,830。
- 114 个有 candidate 的 job 中，77 个含明确 row-accounting，37 个旧格式缺此字段；2 个 job 没有 candidate。
- 可从 accounting 确认的不同 attempted/applied/measured row ID 均为 2,451。不能把 4,830 当成已经证明执行更新的独立样本数。
- 4,830 个声明行全部映射到时间区间，0 缺失；本次额外读取 699,137,292 B，CPU 16.557770753 s、wall 19.860093427 s，未跑模型。
- 最新数据池内最初剩余的两行，其 anchor 都落在另一个已 applied/measured 训练 interval 内；其中被冻结为 development 的一行也因此不能称全历史隔离 holdout。

时间区间结论的推理成立：若一个候选行的 causal input-outcome 区间包含其 anchor，而 anchor 已落入既有 applied 训练区间，两区间必有交集。仅 row ID 不同不能排除重叠。作者把最终独立评价数量改为 0，是修正曝光范围，不是获得了新的泛化结果。

覆盖范围仅当前 116 个 retained job，不包括所有归档或上游预训练。protection 本身是拟合式保持对象，也不能因 row ID 未命中而自动视作历史未曝光评价。development 标签仍封存；本提取器不要求也不读取该标签。

近期固定八个完整 quote 段均无有效 quote。公开报告保留了空源的失败尝试和随后产出空结果的版本；没有制造 prospective 样本。execution/events/tools 的恢复阻塞属于另一证据链，本源码没有改生产服务、账本、风险门或发订单。公开 12 月 25 日 E5 诊断不能当成本次重验同一完整分支；报告已明确这一限制。

结论：可以进行声明的构造/保护/历史开发研究；目前不能据此声称独立 holdout 优势、未来收益或 prospective trial 成功。

## 5. 层端口、父模型和来源绑定

extract_features.py 的数据流与声明的研究端口相符：

1. metadata_preflight 在模型 import 前核六个部署源码 SHA、base manifest canonical ID、三个数据文件 SHA/角色数量、两 candidate canonical ID/base_id/adapter SHA。保护和 development 的顶层字段必须恰为输入白名单，training 才允许目标类别、teacher_probs 和 outcome_receipt_digest；原始 development 标签文件不在读取路径。
2. 每个 baseline 各调用一次原 load_verified_laya(..., enforce_gpu=False)，再新建 ResidentDecisionCell，独立 restore_parent。configured_parent 允许 scorer-only mask；latest_retained 使用完整 mask。它没有把上一个 baseline 的 action adapter 继续留在第二个 cell 中。
3. 载入后检查 CPU/FP32 参数、原 Laya CODE_BLOBS；恢复时重验 candidate 与 adapter tensor mask。原 trainable_state 逐 tensor hash 进入 binding，保留 requires_grad 属性但整个计算关闭 grad，前向处使用 inference_mode 和关闭 CPU autocast。
4. pre-hook 捕获 scorer[3] 的实际输入 [1,7,768]，另捕获 scorer[1] 输入和其输出前四行、action 首层输入及末层输入。每个 hook 键每次前向只允许出现一次，全部预期键和形状均核验。
5. logits、action 与所有捕获必须为有限 FP32；从实际 price logits 重算四个 confidence 特征，与捕获的 action 输入后四维要求 torch.equal。全部量来自同一次 cell(**batch)，没有为捕获另跑 encoder。
6. 结束时 cell.assert_frozen、adapter hash 和 grad-is-None 检查，并在最终 preflight 重新读取原输入/adapter/源码；extractor 自身也重哈希。

binding_json 绑定候选、base、adapter、六部署源、三数据源、逐 partition row ID 顺序、原 tensor mask、提取器及 admission receipt、安装 Laya code blob、device/dtype 和 norm/profile。configured_parent 的 action adapter 虽没有进入原四项 artifact mask，其实际初始化因子仍导出并被 hash；不能把这组额外观测因子误称为原父 artifact 本身的六项 mask。

源的固定 SHA 解决“用的是哪一份”，不自动证明所有依赖函数的语义。六个原部署文件及实际原始 JSON 不在这 9 个公开文件内；例如 encode_rows 的不截断与 causal quote 语义、原 loader 的完整 snapshot 验证及 assert_frozen 覆盖，仍以这些已固定依赖的审阅/实际检查为前提。本轮不将其再次独立验证的次数记为 1。

### 下游重放的边界

两个 baseline 可能有不同 scorer.1 adapter，故同一输入也要分别形成 scorer.3 特征，不能跨父混用。源码已分别载入/前向。

四条 scorer.1 preactivation、其输入、实际完整 post-GELU features 及头权重，有利于后续只改前四行的 suffix 重放。action 仍依赖新 price 概率/置信度；修改 scorer 后不能复用原 action_input 后四维、原 action_prelinear 或原 action logits 来冒充新 action 前向。必须按固定原图从新 confidence 重算下游。当前导出动作层 base 权重/偏置及父因子，具备相应准备；具体列选择、GELU/FP32 运算语义仍须绑定原 source/profile。

这里不是全 LLM 权重反演，也没有新的候选优化或跨节点权重编辑执行。

## 6. 两个 admission 文件是否表达同一合同

在“固定 wrapper 只 exec 一次固定 extractor，同 UID/同任务目录可信、无外部强行修改进程”的正常路径下，主要运行时合同一致：

| 条目 | wrapper 的动作 | verifier 的校验 | 判断 |
|---|---|---|---|
| 源与 plan | 核 wrapper/verifier/extractor SHA，记录 plan SHA | 重读实际三源、核 plan SHA、与 plan 字段及 receipt 同时比较 | 同一源/计划链 |
| 进程身份 | 记录 PID、UID、/proc starttime、Python | 校验同 PID/starttime/UID 与 executable | 防止普通跨进程复用旧 receipt |
| 内存/CPU | 要求 cgroup memory.max=8 GiB、quota=period>0 | 核成员 PID、populated、同 cgroup/path/limits | 同一实际 aggregate cap |
| affinity/nice | 收窄为单核，要求 nice=15 | 核 singleton、相同核及 nice | 一致 |
| RLIMIT | AS 8 GiB、CPU 900/910、FSIZE 64 MiB、NOFILE128、CORE0 | 当前与 receipt 都必须完全匹配 | 一致 |
| deadline | issued 后 900 s 的绝对 monotonic deadline，exec 前 setitimer | 核 deadline、存活 timer，提取器只按剩余时间重设 | 没有重新获得 900 s |
| 任务锁 | 本任务文件 exclusive FLOCK，保留 fd 穿过 exec | 查 fdinfo 中原 FLOCK、inode，并用独立 open 的竞争请求核锁已存在 | 没有在 verifier 补发锁 |
| host memory | 要求 MemAvailable≥8 GiB | 同时核 admission 时和当前可用量 | 一致但仍只是准入时观察 |

这些检查不是签名服务、恶意同 UID 防护或完整安全沙箱。receipt 和 env 交接绑定在这条固定同进程流程中解释，不能脱离 wrapper 单看 JSON status=ADMITTED。

还必须准确保留以下差别：

- wrapper 用普通 json.loads 读至多 128 KiB 的 plan；extractor 用拒绝 duplicate-key/nonfinite 的解析器、至多 1 MiB 读限。坏 plan 可以到达 wrapper 的 ADMITTED 后再被 extractor metadata gate 拒绝。ADMITTED 是资源/交接状态，不是科学验证成功；两者不能声称“接受完全相同的全部输入”。
- wrapper 检查 task-root Python prefix、若干注入环境为空和固定 offline/thread 环境；verifier 没有逐项重复这些环境检查，而依赖固定 exec 的继承。正常固定源下可组合成立，但不是任意构造 receipt 的独立充分证明。
- wrapper 只记录 memory PSI，没有 threshold gate；verifier 也不检查 PSI。不能把这个本任务 admission 当作原生产 owner-advisory 的 PSI/priority/lease 准入。原稿明确没有取得 production guard authority。
- wrapper 先验证新 output 位于任务目录，固定 argv 传给 extractor；verifier 只核实际 output 仍位于任务目录，receipt 没有单独冻结 output 精确路径。正常固定 argv 流程没有观察到换目录；若下游要求 receipt 独立绑定完整 artifact root，应加显式 output identity。
- wrapper 的 digest 使用 read_bytes，在设置 RLIMIT_AS 之前读 source，没有与 verifier 的 262144 B source 读限完全同构。正确冻结的三源很小，不影响当前字节匹配；若要声称所有失败输入也有逐文件有界读，应在新版本改成 capped read。
- plan 的 expected_package_versions 是可选字典，缺省为空就不做这些版本比较。当前公开九文件没有最终私有 plan/完整环境 lock；必须在实际冻结中核完整固定版本集合，不能只凭已存在这个循环就称依赖已全部锁定。

900 秒 deadline 从 wrapper 完成前部检查并 issued 时起算；此前 wrapper 检查由外部进程 timeout 覆盖。extractor 成功或异常后会取消 timer，再写 terminal。README 声明 H 外层为 960 秒，但这属于外部调用合同，不由这三个 Python 文件自行创建或证明。完整事件仍须保留实际外层终态与成本。

## 7. 前向、样本、token 和工件预算

### 科学工作上限和计数

固定 DATA_COUNTS 为 training32、protection16、development1；固定两个 baseline。代码无重试循环，每父按 49 行 batch-one 调用 cell，所以计划是 2 次载入、98 次完整 cell 前向。每次 encode 调用原 encode_rows(max_len=1024)，并检查 int64 token/marker/qtype、bool mask、七个选项、无 batch padding mask。

按该原编码器合同，上限为每父 50,176 token 位置、两父 100,352；这是允许最多长度的预算，不是已观察 token 数。新脚本本身没有另加 len(ids)≤1024 断言，其上限依赖已冻结 encode_rows 的不截断/长度门。单独把 max_len 参数当成任意其他 tokenizer 的保证不成立。

计数在 API 调用前增加 attempts、返回后增加 model_loads/full_forwards。模型 identity/dtype 检查在 model_loads 增加后，捕获形状、finite、action consistency 检查在 full_forwards 增加后。因而失败 receipt 中这些字段最准确的含义是“载入/前向调用已返回”，不是“该输出已经通过全部科学验证”。当前整体 status 仍会 FAILED，不能因此说整次成功；但消费方必须保留这个计数语义，或新加 validated_* 分项。

### 导出对象

每个父特征包有 50 数组，含三组输入对应的实际捕获、输出、token IDs/offsets、row IDs、原始输入 JSON，另加 training_labels 与 binding_json。保护/development 没有目标标签字段。共享 head 有 30 数组：原 base 小层、首四行、两父因子、实际原 mask/层范数及共同 binding。

声明的 shape/dtype payload 元数据已用标准库整数算术复核，未构造数组、未 import NumPy 或运行压缩：
- 单父 50 数组 payload 3,032,969 B；
- 共享 head 30 数组 payload 966,372 B；
- 作者声明的 DEFLATE 上界分别 3,048,272 B、975,710 B；
- 两父加 head 加 262,144 B terminal =7,334,398 B，距 8,388,608 B 留 1,054,210 B。

本轮确认 shape×dtype 字节和加总恒等式，未重新执行作者的 NPY/ZIP 压缩上界生成。Unicode row-ID 宽度、原始 JSON 大小及 header/compression 假设仍是声明上界的前提。实际 Receipt.npz 会在完整压缩到内存后按真实 bytes 检查每文件≤4 MiB、NPZ 合计≤8 MiB−256 KiB；terminal 再检查≤256 KiB及总量≤8 MiB，超限失败而不裁数据。

这个 8 MiB 合同覆盖三份 NPZ 与 terminal，不包含完整 base、私有输入源包、安装依赖、admission receipt 或外层 stdout/stderr。它不能被称为整个远端研究事件所有 I/O 的总量。RLIMIT_FSIZE 的 64 MiB 是另一层进程文件限制，也不是总目录字节限制。后续私有云编辑只接收允许的头部/特征工件；完整 base 的 ROG 载入与云编辑是不同事件，不能混算成本。

## 8. 实际前需要闭合或明确的有限问题

### R1：terminal 写入失败的回执缺口

Receipt.terminal 用 exclusive-create 写 terminal.private.json。若成功路径的 terminal 写入抛异常，main 的 except 会再次调用 terminal；若首写已经留下部分文件，第二次 exclusive-create 又会失败。预算、JSON 编码、ENOSPC 或其他 I/O 错误也可能使异常路径的 terminal 再次失败。当前没有把完整或安全缩减的最终 receipt 送往已受控 stdout/stderr 的 fallback。

这不会把失败变成 COMPLETED，但会丢掉内存中的部分阶段与实际计数，外部仅拿到异常/退出信息。最小修补是新版本保留原源：终态写失败时把有界、可编码的 receipt/原错误/已观察计数输出到保留日志；不得把未观测的剩余 forward 写成 0 或成功。外部 supervisor 仍需保存进程终态、partial inventory 与实际成本。SIGKILL/OOM 无法由 Python finally 保证回执时，应记录科学完成未知/失败，而不是推断未发生计算。

本问题由静态控制流直接得到，未注入磁盘故障，也没有运行任何新控制。

### R2：returned 与 validated 计数应区分

full_forwards 在 cell 返回后立刻增加，后续 shape/finite/hook/action-derived 一致性仍可能抛错。model_loads 同样在 identity/device/dtype gate 前增加。因此它们适合作为实际调用返回计数，不应被报告为全部输出合格计数。

最小修改是保留原 returned 字段语义并另加 validated_*，或在文档/消费端明确解释；正常完整事件还要同时要求总体成功、所有阶段完成、两 baseline 工件及总数。当前总体失败路径没有误标科学成功，这项是部分失败计数语义修补，不是否定已有 probe。

### R3：依赖和最终计划仍未冻结完成

expected_package_versions 可以缺省为空，公开 README/VALIDATION_SUMMARY 也明确依赖安装和 root 科学 freeze 未完成。实际准入必须取得完整固定 plan 与 runtime lock，核包版本集合及安装来源；不能把资源 probe 当作科学计划已经通过。这是公开准备状态本身承认的剩余项。

另外，PUBLIC_CHECKPOINT_DATA_PROJECTION 中 runner_review 的 SHA 248cd52e… 是其另一个被审 runner 的身份，不是当前 extract_features.py 的 SHA 4818efa7…。必须按对象分别引用。公开的真实主机 probe 摘要只给私有证据文件 SHA 和若干通过字段，没有公开当次完整 receipt/plan/所有执行源；本审阅不能独立把那些私有原件重新绑定到当前科学实际，后续应在自己的正常 freeze 中完成绑定。

### 非阻断的精确范围说明

源码元数据路径上的 capped reads、output 精确路径及环境重复检查差异见第 6 节。对于固定正确源和同进程 exec，这些差异未显示普通成功路径的数学矛盾；但不要将三文件的组合扩大成通用不可信输入安全沙箱。

六个固定依赖与完整 raw 输入的语义，以及后续 suffix 的精确 FP32/列选择重放，不由“有 SHA”本身证明。接入者应复用已有对应源审阅与实际验收，而不是重新跑当前 11/7 组小例来代替这些缺失条件。

## 9. 已完成证据和成本口径

| 项目 | 原公开记录的实际状态 | 已公开成本/范围 |
|---|---|---|
| 五文件母快照全读 | 作者报告全部 SHA 匹配，未 import Torch | 678,201,614 B；CPU .485474832 s；wall .899264463 s；RSS 23,400 KiB |
| 116 retained job 区间映射 | 4,830 声明行全部映射，0 missing；独立 holdout 0 | 699,137,292 B；CPU 16.557770753 s；wall 19.860093427 s；RSS 未在此公开 |
| metadata_preflight_v2 | METADATA_VALIDATED_MODEL_NOT_EXECUTED | 0 model_load_attempts/loads、0 full_forward_attempts/forwards；完整成本未在摘要给出 |
| real_host_admission_probe | 外部摘要称 PASS，outer exit0；三类负例被拒 | 8 GiB/单CPU/nice15/RLIMIT/存活timer/既有锁等实况；无 Torch、模型或 forward；CPU/wall/RSS 未公开 |
| 98-forward 提取事件 | execution_remaining，未执行 | 900 s + 外层960 s是限额，不能作实测耗时 |
| ARTIFACT_BUDGET | 声明形状的字节预算 | 7,334,398 B 是上界计划，不是实际 NPZ 文件大小 |
| 近期新鲜 source | 八个固定段零有效 quote，失败/空结果被保留 | 不是有效新评价样本；未在本九文件给全链累计成本 |

源的 terminal 使用 RUSAGE_SELF，表示本进程 CPU/RSS；同 PID exec 的 CPU 计数可包括 wrapper 前部工作。wall 从新 extractor 入口记录，故不包括全部 wrapper/解释器启动 wall；代码明确由外层 receipt 补齐。它不是自动的全部子进程树 CPU 或 cgroup 峰值内存。不同阶段的 process_time 与全进程总 CPU 不能相加当作额外独立计算。

pinned_read 记录每个文件的 bytes/identity，但 preflight 会前后重复，wrapper/verifier 也有自己的读取；最新 identity 字段不是累计实际 I/O 字节计数。原 loader 的完整 payload 检查和源 hash 阶段应计实际 CPU/wall，不能把这些文件尺寸简单相加当作测得的物理磁盘 I/O。

这份公开报告没有把研究 bundle 的 150 manifest 成员与总证据集的 355 文件混为一个工件；它们属于不同保全范围。完整模型未被塞进 8 MiB 云输入预算，也没有新的生产采用、订单、服务重启或旧 unknown 作业重放。

## 10. 相对上一轮进度与可复用接口

| 项目 | 本次新增已做到的范围 | 仍缺 |
|---|---|---|
| 母模型来源 | 报告完整五文件流式核验和原头部小切片 | 本线程未重读私有 payload；不能称模型已经前向 |
| 数据分组 | 固定32构造/16保护/1历史开发；全部角色 SHA 写进源码 | 真正历史隔离或 prospective holdout 为0 |
| 真实端口 | 实现 scorer.3 pre-hook、scorer.1 两侧局部捕获和完整action路径 | 实际98次执行和产物验证 |
| 父模型状态 | 每父fresh loader/Resident/restore，原mask和实际因子区分 | 实际安装环境与候选载入结果 |
| 原生预算 | 固定2载入/98cell调用，1024 token输入合同，3NPZ+terminal限额 | 部分失败回执、returned/validated区分、外层完整成本 |
| 资源交接 | 正常同进程绝对deadline、cgroup、RLIMIT和既有flock校验；摘要有真实probe | 生产owner-advisory并未通过；完整科学freeze尚待完成 |
| 头部编辑输入 | 提供重放所需端口/头权重/因子/binding结构 | 接入独立实际 FP32 suffix、严格概率/margin/norm审计 |
| 全模型目标 | 仍为冻结上游和有限适配器研究 | 不等于从输入/答案识别全权重，也无去中心化训练实测 |

建议接纳该提交为“checkpoint/data 来源与实际提取准备”的外部进度，保留其原失败与未执行状态；不要再跑前一批 protected/margin 小例来证明新提取器。真正新增科学事件应只在完整 source/input/runtime/admission freeze 经审阅后执行一次，结束后从真实 artifact bytes 与终态成本接入后续编辑。

本轮没有替 root 或另一线程发起该事件，没有修改外部代码、生产系统、当前 Pythia V2、typed bridge 或 Git。

## 11. 本审阅的恢复、元数据成本与保全

九份源由 GitHub 正常只读工具取得，原响应保留；本轮 local executor 曾 offline，第一次元数据核验调用因 CreateProcess 失败未创建进程。恢复后从已存原响应重建相同源，没有重新抓取全部源，更没有任何科学重算。

成功的源身份/声明字节算术元数据阶段为 CPU 0.0020336940000000026 s、wall 0.0020411109981068876 s、RSS 11,960 KiB。此计时不包括 Git 服务、完整静态阅读、后续打包/上传，也不是研究总成本。只做整数 shape/dtype 字节核对；压缩上界、NumPy数组及模型都没有重跑。

SOURCE_IDENTITIES_V1.json 保留九源的完整 bytes/SHA/blob、六项作者 manifest 核对和两个 payload 加总检查。READ_SCOPE_V1.json 明确九源全文范围及本次科学计数全0；SOURCE_AFTER_CHECK_V1.json 记录封存前后身份一致。所有公开 source/report/原获取响应与身份进入 Library 包，原私有证据未复制入公开包。






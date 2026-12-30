# main 9733 → 2d7c：NDU、真实 encoder、组合策略与 HIA 增量审阅

## 1. 结论及精确范围

本次增量包含有价值的真实运行与方法澄清，但**没有把现有系统推进成已经验证的“真实 encoder＋动态份额＋共享 actor＋全局 NDU 联合训练”闭环**。不能把新增 1,144 个 NDU 文件当成这个能力已经存在，也不能反过来说主线没有真实 NDU 模型训练：历史四臂训练确实更新了输入 encoder、循环主体与 decoder，只是它在旧快照中已经完整存在，本次没有改变。

本报告只比较两个固定提交：

| 身份 | 固定值 |
|---|---|
| 仓库 | `TrillionniumFoundation/hepta-private-ci` |
| 旧提交 | `9733f3e4a13727dbd92070086aef744519ab544d` |
| 新提交 | `2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b` |
| 旧 root tree | `c8655531f0920dc3f8bd5eb07eb5a2dc89ed59de` |
| 新 root tree | `7049ddd4ddc489e5aa4970860257452804267fb8` |
| 两版完全相同的 `codex-rs` tree | `899b9ba2c526fecd19c99c462736d79f7cbf3166` |
| 两版完全相同的历史四臂训练 subtree | `abf4c83c550b2eefd60431e1e6d44e0d2ac0cc46` |

这里的“新 main”专指该提交，不声称之后 main 未再前进。全仓路径索引及树哈希完整；正文语义审阅只覆盖下文明确列出的文件。源码与已保存数据分别核对，未运行任何项目函数、模型、native、科学 checker 或 H 任务，没有 Git 写操作。[M01–M04]

### 1.1 能力判断

| 问题 | 已有的实际证据 | 本次仍不能据此声称 |
|---|---|---|
| 真实 encoder 是否可训练？ | 历史四臂实际训练：24 次更新、384 次反传，图像／语音 input encoder 的保存 movement 均非零；新 E+C 资格也有真实反传与有限差分 | 新 E+C 已训练改善质量；输入到 fast initial state 的完整训练；四模态共享语义 encoder 已完成 |
| 是否实现动态 portfolio？ | 新 selector 对固定输入实际执行一次十计划 NDU 选择，保留费用、owner、crash/resume；四个请求都选 image1_video4 | 随观察变化的逐状态动态份额、连续份额优化、所有日程的最优策略，或已学习的 shared actor |
| 是否实现全局 NDU 训练？ | 历史训练将同一完整 128 原子有限任务分布的 cotangent 回传到真实模型，而非平均小批量 NDU 根 | 非凸全局最优、同一捕获的多模态语义 law、模型／critic／portfolio 联合更新已完成 |
| 是否有独立验证？ | 真实运行包有公开审计；selector 有独立 Decimal 参考计算，E+C 有 FD，旧训练有两层保存关系审计 | 条件 law 已统计校准、浮点全域误差已证明、全部私有梯度已独立重算、生产系统整体已资格 |
| 本线程定位是否被替代？ | 可以引用这些工程资格、负结果与限定定理，避免重复描述为“尚无任何训练” | 直接用它们替代本线程的 ordinary hard-codec paid J、同 W/current-parent、Stop/reset、完整图和独立 reader 准入 |

## 2. 增量元数据：哪些正文真正变化

旧快照共有 35,131 路径，其中 30,456 blobs、4,675 trees；新快照共有 36,886 路径，其中 31,924 blobs、4,962 trees。逐树构造校验了旧 4,676、新 4,963 个 Git tree 对象。增量是 1,468 个新增 blobs、4 个修改 blobs、287 个新增 trees、8 个修改 trees，没有删除。新仓库 blobs 的标注总长度为 650,937,418 B，这只是库存元数据，不等于本次下载所有正文。[M01–M04]

Git compare 报 ahead 162、behind 0，但只返回 300 个文件，不能作为完整路径差异。此次以 38 份未截断 tree 返回补全，仅按 SHA 复用 284 个完全相同的旧子树；完整差异在 `FULL_PATH_DELTA.json`。[M01–M04]

| 变化域 | 新增或修改 blob 数 | 含义 |
|---|---:|---|
| `research/ndu_portfolio_continuation_20261229` | 1,144 | 新理论、冻结源码、运行与审计原件，不是 1,144 项运行能力 |
| `research/wsp_checkpoint_bridge_20261229_c072` | 315 | 同步研究证据、有限 native 门、来源及恢复工作 |
| `tools/hcsn` | 13 | 10 个新增文件、3 个现有 Python 文件修改 |

四个修改正文只有 WSP 顶层 README，以及 HCSN 的 `consumer.py`、`program.py`、`hia_renewal/native_renewal.py`。四份完整 old/new diff 已保存于 `FOUR_MODIFIED_BLOBS.patch`。`codex-rs` 整树、HCSN `upstream/model.py` 与 `upstream/config.py` 均原字未变。因而这里没有新的产品 Rust NDU／planner／encoder 实现改动；实际研究入口主要位于 research 下的 Python 实验与独立证据包。[M04,E20–E23]

## 3. 五条实际训练／推理路线逐项对齐

### 3.1 历史四臂全分布训练：有真实 encoder 更新，且本次完全未改

完整读取 `qualify_training.py`、`training_experiment.py`、`training_runner.py`、`training_models.py`、`context_stream.py`、`training_passes.py`、`training_updates.py`、`training_update_utils.py`、`training_law.py`、`training_cotangents.py`、`training_implicit_ndu.py`，并读取 391,831 B 原 RESULT。

真实链路是：两份独立任务数据各 64 例 → 原模型前向得到 128 个固定等权 continuation → 完整分布计算一个 NDU scalar/cotangent → 同参数、输入、RNG 世代下按 16 个 B8 分块重放 → `torch.autograd.grad` → 分组方向 → 固定六步长回溯。`chunk_surrogate` 还要求重放 continuation 的字节与首遍完全相同。输入投影、循环主体和 decoder 都在 active 参数注册表中；Context 臂另含 context head。[E01–E03]

原目标明确是两任务混合：图像 `−1/4−MSE`，语音 `−1/4−MSE/2`，固定图像／语音参考质量各为 1/2。NDU scalar 满足 `1.02 U + 0.005 logcosh(U) = mean(Y) − β(sqrt(1+Var(Y))−1)`，两类 β 为 0 和 0.1。所有候选工作有计数；本次 F 值回溯本身不是本线程完整 ordinary paid-J 费用目标，也不是动态 portfolio 的递归 policy 优化。源码用 `D∇U=∇F` 形成方向，在 F 上回溯，因此不能把 ρ、λ 称为独立改变该次精确实数更新方向的来源。[E02,E03]

保存 RESULT 显示四臂各六次实际更新，共 72 次试探、48 次拒绝、384 次真实模型反传、2,176 次 B8 前向、11,105,730,560 dense MAC，native 调用 0。各臂 image/speech input encoder 的 movement 平方范数均严格大于 0；inactive 参数 movement 为 0。该处“global”表示完整固定有限分布统一取 cotangent，不表示全局优化器或全局最优证明。[E01–E03]

质量不利结果完整保留：两架构的 NDU 臂 validation/test 共同 U 都略低于对应 mean 臂；original 语音 test MSE 从 `0.00023034214739253136` 上升至约 `0.00075221`。全部四个最终语音模型都逊于本次 silence 和 train-mean speech 基线。Context 的大幅相对改善起于更差随机初态，不可据此称架构胜出。数据是已访问的 development heldout，图像与语音不是同一语义 context。[E01,E03]

原公开审计 208,966 项和后续三联结补审 3,593 项已在旧包记录。这里只独立核了完整公开 RESULT 的固定计数、更新／试探门与不利差值；没有读取私有 PT、重算梯度或复跑该审计。旧训练 subtree 原字相等是本次定位的关键：不能把其 24 次更新计为本增量新完成。[M04,E01]

### 3.2 新 E+C：真实结构和梯度资格，零优化更新

这条新路线修正的是长序列信息入口。原投影得到逐事件 E；新增零初始化 residual context head 得到 C；每个 advance 使用 `E_t+C`，fast states 保持原 `.5` 初始化。reset 保留 E/C，重新初始化 fast state。因此它并非把输入直接映射到 fast initial state，也不是只保存 C 的旧实验。[E04,E05]

实际 Colab 资格用一个固定图像和一个固定语音样本，运行两原始根前向、24 条 structured streams、4 次反传、16 个 FD 端点／8 对 FD；保存 1,012 个 E+C 输入 SHA 等式、13,146 hook rows、2,028 block completions、2,208 block events、53,479,936 dense MAC。原 θ／输入梯度与零 head 的功能恒等在声明容差内通过；新增 head weight 梯度范数分别约 `0.3814977134073413`、`0.016198407219388745`，8 对 FD 均通过、weak pairs 为 0。[E05–E07]

源与结果都明确 training_updates=0、native_calls=0、scalar_root_calls=0。FD floor 是数值诊断，不是 IEEE outward enclosure；恢复了参数值、flags、grad buffer 和 RNG，但不回滚 PyTorch `_version`。raw 释放检查处于 no_grad/inference 路径，不能延伸成训练图也不保留原始信息。两样本、两种任务不证明语义对齐、长序列质量改进或泛化。[E05,E06]

原根回执记录本任务 owned Colab 已 COLLECTED/released；本审阅把收到的 QUALIFICATION/RUN 字节与原根 original pins 相接，没有重新申请云资源。资格内部约 8.671 s；它与完整 lifecycle/运输墙时不同，不能拿它做跨主机速度结论。[E06,E07]

### 3.3 新 selector：十计划一次选择，有实际成本与恢复，却没有经济胜出

完整读取十个 selector 核与三个 qualification 核。实际 catalogue 是 8 个固定 slots 上 `image∈{0,1}`、`video_prefix∈{0,…,4}` 的十个 front-loaded plans。一次 paid decision 选完后，`fixed_dispatch` 沿已选日程执行；后续 observation 不重选份额。这里不存在可训练神经 actor，也没有连续份额 a 的推理核。[E08,E09]

图像目标是已知过去的 frame 3，按条件 cell 的保存误差建点值；视频端按原 train captures 的 paired future 观测建经验 law。训练请求排除自身 capture，但该 train bank/model 曾被开发使用；没有独立 conditional calibration bound。这个构造有联合有限 law，不等于已证明真实条件分布。误差界字段实际是 null，线上完整 setup-NDU value 仍 null；post-seal Decimal 评价不能倒灌为线上 policy 已知真值。[E09–E12]

实际四个请求、每个六条策略，共 24 case；总计 162 neural calls、41,354,752 dense MAC、7,980 events、11 次 native 尝试，其中一次刻意失败有计费记录。20 个 owner guards、37 个接口 guards、一次真实 crash/fresh-process continuation 均有保存结果。恢复前后 PID 不同，resume 不重跑 raw encoder/native，后续 learned forward 继续计费。功能与恢复资格并非空计划。[E10,E12]

但全部请求选了 `image1_video4`，且相对合法基线 `known_image_copy_and_video` 都是负优势：

| 请求 | 已保存 estimated setup 优势 | 已保存 ex-post 优势 |
|---|---:|---:|
| train / bear | −0.01502496286865 | −0.01438326021422 |
| validation / blackswan | −0.01496665346523 | −0.02608756937179 |
| test / bmx-trees | −0.01270878539622 | −0.02038021226292 |
| test / scooter-black | −0.02486771856837 | −0.01691282514011 |

这不是审阅中的新模型计算；四项符号和原文在 QUALIFICATION、TERMINAL_AUDIT、ROOT_ACTUAL_GATE 三件中全等，保存小数作为 Fraction 比较全部为负。原 gate 有意令 positive_advantage_required=false，因此 PASS 只表示功能／数值／恢复门通过，不是策略优于基线。[E10–E12]

独立 Decimal numeric 参考实际检查 5 cases、50 plans、1,560 roots，terminal audit 另有 432 roots。全部内部区间记录与保存参考兼容，最大保存 residual 为 `1.04795932435256316E-84`。本审阅没有再算这些 roots，只核保存上下界、reference、regret 与计数。源码复用 production wire parser、只做限定 numeric reference；它不提供真正条件 law 识别、全域 IEEE primitive 资格或外部泛化证明。[E09–E12]

### 3.4 新 critic 合同：元数据资格已运行，critic 学习与外部真值没有运行

`artifact_contract`、`query_contract`、`transition_contract` 约束模型／bank／目标／查询与世代身份，区分 critic-only 与 model-rebuild 迁移。实际 8 个正例、44 个拒绝例，共 52 个固定元数据测试通过，使用真实 21 行 train-bank 元数据，但新的 weights/generations/training receipts 是明示的 `METADATA_FIXTURE`。[E13,E14]

保存输出 `authority=DENY_ALL`、`external_receipt_truth_verified=false`；model/native/root/train 全为 0。可以把它记作执行过的来源和接口测试，不能说已训练 critic、重新采集 bank、获得在线 owner admission 或证明新参数下的条件 law 正确。[E13,E14]

### 3.5 新 direct-stem compatibility：版本来源接线，非新增模型数值算法

三份 tools 变更及新增 `source_profiles.py` 的完整原文／diff 已读。新 V2 精确接纳现有 `3e9df1af…` upstream model 与原 config；历史 V1 manifest 可归档检查，但旧 V1 执行不再假装兼容当前 V2。consumer 区分只读 manifest 观察和完整 payload 验证；当前模型构造采用 meta 分配再精确赋值，拒绝未知 profile。`program.py` 原解析权重构造没有变成神经语义训练，数值主体原字保留。[E20–E23]

`native_renewal.py` 新增当前 source/profile、cached module/parent path/function code 的准入。原 Q24 两状态整数 kernel、已有 ELF 身份和数值调用主体没有更新成 float32/float64 dense kernel；原 model/config 全树 pin 未变。因而这个变更可修正旧来源标签不兼容的问题，但不能把新 profile 自动回写给本线程既有 frozen kernels 或旧模型归档。[M04,E20–E23]

实际 compatibility 资格有 6 forwards、96 linear entries、1,830,400 dense MAC、6,400 cell updates、4 次 loader／148,848 scalar assignment、25 个拒绝例，fresh child PID 不同。冷态原模型／导出模型相等、split continuation／parallel 在声明容差内通过。backward/native/optimizer 都是 0；quality_claim、historical_payload_qualified、cross_profile_equivalence_claim 都是 false。独立保存结果复核保留这些限定，没有将该任务当成新的 HIA 数值资格。[E15,E16]

## 4. 新方法稿：哪些可以采用，哪些前提还没有实际资格

以下主文均全文审阅。它们提供可复用的数学和协议条件，但声明本身不是模型运行结果。

| 方法 | 实质内容及必要条件 | 对后继实验的直接要求 |
|---|---|---|
| joint training / portfolio update V2 | 固定有限 feasible catalogue、固定偏好与信息结构；旧 ε-near-opt plan 的同计划改善 G 给新 catalogue 最优值至少 G−ε 改善；区间／校准误差另扣 | 旧新版本允许身份不同，但每次需完整绑定。新模型改变 law、routing 或 probabilities 时不能漏掉该项导数；六个固定步长可全部失败 |
| encoder state sufficiency V3 | state 必须包括持久 E/C、fast state、cursor/mask、输出、预算与 owner；仅 fast-state contraction 不证明足够统计量 | 相同 action 集、条件转移 law、可拼接策略和单调闭盒须逐项成立；有限 head/source labels 不替代状态充分性 |
| fixed utility anchor V2 | 可训练偏好／critic 能改变评价尺子；固定 ψ 也不自动令随 encoder 改变的效用语义不漂移 | 保留固定评价原件、目标版本与独立 gate；HIA 来源正确不替代统计校准 |
| delivery timing V2 | 常 law、无额外时延损失、同 quote 下，费用后移可改变递归评价；原十 front-loaded plans 不是所有时序 | 增加 latency objective 会改变结论，不能只把排程换名为动态份额 |
| moment error V1 / sharp V2 | 有界支持下 moment Lipschitz、可行 moment 集合及 sharp extrema；有限 catalogue max-lower 有限域 regret | Hoeffding 等统计门须 frozen model、独立 heldout/cell 同时覆盖；旧 21 train rows 不具备该新独立性；cell 平均不是逐输入真值 |
| finite-state jump NDU V2 | 固定有限 CTMC 的 Euler law、非负 rates、有界支持、ρ>λ、βM≤1、闭盒及 action 条件下有序／收缩与局部一致性 | 是有限状态理论，非当前 HCSN 自动带 jump law；通用数值误差须满足 η=o(δ) 才能支持该极限。更小 δ 的理论不自动被旧 native ABI 接纳 |
| HCSN invariant state V1 | 同一固定 drive 下 Erlang 两状态真值流保持 [0,1]²、具有收缩；近零分支有明确 Taylor 余项 | 多层 drive 依赖 state 时不能直接搬同-drive 收缩；Taylor 实数余项不等于完整 IEEE 误差证明；当前确定性 advance 不是布朗／Poisson 过程 |
| hybrid generator V2 | finite-activity jump 的净费用进入 jump variance；边界强制动作、Poisson 事件、零物理时长事件不同 | 有界 value 不自动由无界 Poisson 次数和固定费用保证；本稿局部一致性不是完整 viscosity/HJB 定理，也不使当前模型自动随机化 |
| known-target copy V3 | 已知 frame 的合法复制在同信息/动作/费用条件下可支配不必要重建；有限逆推误差须含所有阶段 | 当前四负优势使“复制基线”成为必要比较。只能复制真正已知信息，不能泄漏未来 target；未来视频不能套已知图像证明 |
| structured context identity V1 | 零 head 时 E+C 的函数与 θ 梯度在实数结构上复现原模型，新增 head 可有非零梯度 | 实际 finite64 容差、原参数／RNG恢复仍独立核；E/C 持久性不等于 z0 learned initialization；不自动提高质量 |

这些条件相互兼容，但它们尚未被一个新实际共同任务全部满足。尤其：受界条件 law、按原信息集合法的 action catalogue、实际费用、独立保存 gate、固定评价偏好，不能由同一个“joint/global”名称替代。[E17–E19及方法索引]

本次没有发现足以根据已读范围直接否定这些限定主张的必修新数学错误；这不是全论文形式化证明或所有相关函数的完整 peer。报告保留原文自己列出的未知统计／浮点／最优性边界。

## 5. WSP/HIA 次要变化：有窄域进展，不扩大机器或模型承诺

WSP 的本次审阅覆盖八份具体报告全文、顶层 README 完整 diff；没有把该域 315 个 blobs 全部重新进行语义审计或原工具运行。[W01–W08]

1. **Controlled fresh-process recovery**：报告实际完成一次固定 patch/source fencing、原 native EOF、Python exit 76、fresh Python/Rust 恢复及来源核对。它是已知流程的受控恢复，HIA/model 调用 0、quality null、production eligibility false；不是任意故障、未知请求效果或真实外部服务的通用恢复证明。
2. **NDU box monotonicity native**：9380 个五-u64 ABI cases 与固定整数参考匹配。实现的是一个 bounded rational box inequality gate，既不计算完整 NDU value，也不认定实际模型概率或 float 参数有效。有限 cases 本身不是完整 all-input proof。
3. **机器证明资源 V2 与 structural refinement**：旧过程前四义务通过、第五实际 UNKNOWN/out-of-memory，旧失败保留。后继对固定已保存差式作 rewrite/ROBDD 得到局部 refinement 结果；限定同一 Core/ELF/x86/caller 语义。不能把它提升成通用 backend／硬件／全部 HIA 程序证明。本审阅只全文读该公开证明范围及运行报告，没有重新执行 solver、构造新证明或将该证明借给本线程其他 kernel。
4. **reconstruction curvature**：报告只读已有 16 份 tensor caches 的 1,884,700 个 valid coordinates，图像存在 negative-curvature 坐标，语音限定域内无该反例；padding 排除。单坐标的输出曲率并不是共享参数 Hessian、NDU 总目标凸性或训练收敛证据。
5. **selected numeric profile**：固定读取的 HIA profile 只有 integer/bool/buffer，没有 f32/f64 native opcode。已有软件数值构造可另行研究，但不能将其冒称真实 dense float native 路径；这个读本也不代表所有未来 service release。

WSP 新 README 同时保留外部 hepta-runtime CI 与历史 parity 状态。它们与本仓库 unchanged `codex-rs` 不矛盾：外部仓库的 CI 报告不是本仓库产品源码改变。后续如果需要使用该外部运行时，必须按其精确 commit/provider/library 再做本任务来源绑定。

## 6. 对本线程冻结实验的具体影响

### 6.1 研究叙述需要更新

不能再将“真实 encoder 参数从未经 NDU 更新”作为一般缺口：历史四臂有限训练已经做过。准确缺口是：**在本线程冻结的同输入／同原 ordinary paid-J、current-parent、同 W、Stop/reset 和完整风险图合同下，真实参数更新与动态组合是否共同产生经独立 reader 接纳的严格改善。** 主线已存的 task-mixture 训练与 selector 实验没有回答这个问题。[E01–E03,E08–E12]

也不能把“E+C 有非零梯度”解释成 encoder 语义质量已提升。新资格解决的是可达梯度和结构一致性；质量、计算成本、长期持久状态、训练缓存释放和跨模态语义仍须独立实验。若未来采用 E+C，需要新 source/input/profile 并保留原参数快照，不能补写到旧 W／joint actual 中。[E04–E07]

### 6.2 当前真正动态份额实验仍有独立研究价值

新 selector 做一次十计划选择，且四次选中同一个固定计划；没有 state-dependent 连续 portfolio 或 learned shared actor。本线程的动态 forward／fraction schedule 若完整保留同父实际状态、法则、费用、Stop/reset、固定 W 与独立物理 reader，研究问题不同。但 hard-oracle target-backed value table 不能因此称 online inference；也不能把只前向 finite dynamic graph 标成已做 dynamic reverse 或联合训练。

最直接的方法提醒是：必须纳入与信息集相符的 copy／wait／Stop 基线；区分固定未来输出、条件平均、观测后的 policy、实际 latency 与生效成本；把不利逐模态结果和最终 objective 一起保存。已知图像 copy 的四负优势说明这一比较不能被功能 PASS 掩盖。[E08–E12,E19]

### 6.3 可复用什么，不能直接继承什么

可复用 source-level 设计是：完整 law 首遍与同世代 cotangent 重放、分块覆盖与前后参数 fencing；零 residual E+C 的恒等资格模板；owner generation、成本票据、真实失败付费与 fresh process source/control；新旧模型／bank／critic 的明确版本迁移；限定 moment/interval 误差后再比较。

不能直接继承的是：私有模型／数据身份、native ABI release、目标与成本单位、统计 independence/calibration、旧 trial acceptance、source-after 缺件的失败结论、同样标签下的不同 profile。当前三份 HCSN tools 改动尤其要求新版本 pin：旧冻结包保持原字，不能因为 main 前进而自动放宽其 load/source 门。[E02,E09,E14,E20–E23]

没有证据要求重跑本线程旧科学。已经完成的 DS source-only peer 与 main 增量审阅也不是 DS actual admission；两条身份与结论必须继续分开。

## 7. 本审阅的证据等级和未闭合项

已做：完整两版路径／tree 哈希差异；104 份精确 Git 正文共 6,051,004 B 的 whole SHA/Git-blob 校验；37 份新提交 Python 正文全文语义阅读、3 份旧 Python 的完整差分、12 份核心理论／架构稿、五份实际路线 README、八份 WSP 范围报告；40 份 Python 的 AST 元数据检查；完整保存 JSON 解析和明确关系复核。

`VERIFY_SAVED_OBSERVATIONS.py` 是本次独立标准库数据检查器。3,188 项通过，包括关键原件 SHA 连接、24 case 网格、11 native attempt 结果、50 plan/1,150 group 内部保存区间关系、1,560 root 记录 residual 汇总、四负优势、1,012 E+C SHA 连接、FD／恢复计数、52 metadata cases、direct loader/forward/reject 账以及历史 24 更新／72 试探关系。它只用已保存数字作有限整数／Fraction 比较，不调用科学源码、参考求根、sqrt、模型、Tensor 反序列化或旧 checker。检查数量仅解释覆盖量，不代替第 3–6 节的语义判断。[M05]

未做：完整 31,924 blobs 正文审查；全部 research 新源码闭包的执行资格；私有自然输入／权重／梯度逐 Tensor 重算；完整私有 archive 重新核验；远端实际作业/authority 即时查询；统计 law 校准；非凸全局最优或全部浮点 primitive 形式证明。公开 root receipts 的来源已与已取正文相接，但其未下载私有原件不冒称本地全读。WSP 窄域实际和证明主要按明确公开报告阅读，不能计入本次完整 native 复资格。

`SEMANTIC_READSET.json` 逐文件区分全文语义阅读、完整差分、保存 JSON 关系核查、仅全文字节可用。`EVIDENCE_INDEX.md` 给出本报告编号的完整固定路径、Git blob 与 SHA256。所有原 Git 返回保存在 `originals/`，所有取回正文保存在 `fetched/`。最终包保留公开原件，不搬取本次未授权的私有权重，也不修改任何父冻结源。

## 8. 给 root 的后续决策点

- 将真实 encoder 的叙述改为“已有历史有限 NDU 参数更新；本轮新 E+C 只有资格，没有新训练改善”，保留历史负质量表。
- 当前动态份额研究继续按自己的 source/normal/target/reader 合同推进；不以新 selector 的功能 PASS 或新的理论文件数量替代实际 graph 和独立接受门。
- 优先保留合法 copy／Stop／wait、费用/latency、固定评价版本；任何共同 law 或 shared actor 后继都应明确参考 law 是否随 W 改变及相关导数是否覆盖。
- 如接纳新的 HCSN V2 loader/source profile，独立新身份桥接精确旧／新 model/config/ELF，不动旧冻结实验。
- 全仓路径变化与实际研究状态已可用于更新科学总账；这里没有提出必须覆盖 main 的补丁，没有派发任何后继科学任务。

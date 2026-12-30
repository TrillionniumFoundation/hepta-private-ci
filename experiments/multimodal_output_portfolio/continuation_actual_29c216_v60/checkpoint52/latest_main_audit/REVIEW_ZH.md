# main 8f76f942：NDU 架构与实际集成增量审计

## 1. 结论与固定范围

**本次 main 的进展主要是研究证明、有限资格、实际接线与原件保存，产品 Rust 树没有新增变化。现有产品代码确实实现了共享特征、Cell 生命周期、NDU 候选组合和有界模型消费；它们尚不能与研究中的固定小模型、有限 law、HIA 标量谓词合并成一个已经训练、部署并证实全模态质量的统一系统。**

本报告固定 `TrillionniumFoundation/hepta-private-ci` 的 commit `8f76f94205906ce70aeb6d8c558cb5b1524d609b`、root tree `79bf0d39197a33d7b6c34f9e4bb69474bed9b583`。这是本轮取得的 main 截点，不继续追随随后变化。原 API 保存的 commit 时间为 `2026-12-30T18:54:08Z`，这里只记录仓库字段，不把执行宿主时间当用户当前时间。父提交为 `c5640bd08e74b944f2b2c72a78545908a0313a41`。精确旧基准来自已有原索引：commit `025e3b3fd4ab83b703ba1e8a26ee711d2ec8303d`、tree `40b846325699923ad7128ee37512cd3313a78937`，没有猜测缩写。

主要可核结论：

1. 完整新树 39,619 路径，34,216 blob、5,403 子树项；含 root 的 5,404 个 Git tree 对象全部由直接子项按 Git 格式重新构造身份并匹配。相较旧树新增 1,701 路径，另有 3 个祖先 tree 身份变化；1,410 个新增 blob，无旧 blob 改字或删除。全部变化在 `research/ndu_portfolio_continuation_20261229/`。
2. `codex-rs` tree 仍为 `899b9ba2c526fecd19c99c462736d79f7cbf3166`，全部产品原件逐字不变。不能把新研究 actual 当成本轮产品集成修改。
3. 三成员 setup 已有真实图像/视频/owner/native 失败与恢复路径的有限 actual。其普通 fixed 与 analytic 两条策略产生相同输出；ordinary `one_native` 未观察到，完整成本与自然条件误差仍 unknown。实际不是只有文稿，也不是全动态策略完成。
4. 历史全 law 训练已有 24 次真实更新和 384 次模型反传；本报告明确保留这些进展，同时保留 NDU 臂不优于 mean、语音终态逊于静音等不利结果。不能说“仓库完全没有训练”，也不能说“训练功能 PASS 说明质量完成”。
5. HIA 已发布固定 16 例标量 admission 的真实 VM/native 一致结果；same-artifact 对照 `unchanged`、未 adopt，完整 owner 事务仍由另一层负责。此证据不覆盖 HCSN 前反向或全模态 NDU 内核。

本轮只执行自有元数据、字节、Git tree 重建及 AST 分析。项目 import/函数、数学求解、模型、训练、H、Git 写操作均为 0。没有新运行资格结论，也没有修改 main 或在用源。

## 2. 覆盖：完整树与全文语义是两种不同工作

| 范围 | 本轮实际覆盖 |
|---|---:|
| 完整路径/type/mode/blob-or-tree SHA | 39,619 |
| 独立复建并核同的 tree 对象 | 5,404 |
| 保存完整文件读本 | 666 路径 / 633 唯一 blob / 20,385,077 B |
| 本轮全文语义阅读 | 68 文件 / 518,465 B |
| 两份大 RESULT 的明确字段阅读 | 2 文件，完整原字另存 |
| 仅保存/比对字节，未本轮全文审读 | 596 文件 |
| 新增 1,410 blob 中已取完整原件 | 146 |
| 新增 blob 中本轮全文阅读 | 44 |
| 保存 Python 的 AST-only | 208 文件，无语法错误 |

`CURRENT_FULL_PATHS.jsonl`、`CURRENT_TREE_OBJECT_VERIFICATION.json`、`FULL_PATH_DELTA_FROM_025E.json` 是整树证据。`SOURCE_READSET.json`、`SEMANTIC_READSET.json`、`CHANGED_BLOB_COVERAGE.json` 逐文件区分新全文、字段摘读和仅字节。旧报告全文阅读不因复用 blob 自动升级成新审；所有复用文件重新核 Git blob 身份等于本截点。

原 `main` ref、commit、root/research/NDU 直接 tree，以及 9 份完整变化子树 API 内容与工具封套在 `originals/`；原 API 均无 truncated 标记。未变子树来自已保存旧完整索引，先独立复建旧 root，再以当前直接子树身份接回新树。不是用不完整 recursive 返回冒称全仓覆盖。

模式枚举为 34,120 普通文件、95 可执行模式、1 symlink blob。`TYPE_AND_ROLE_INVENTORY.json` 的 product/research/test 分类是路径规则，**不是对所有文件功能的语义裁定**；例如 Rust inline tests 不能只凭文件名全部归类。文件看起来可执行也不代表已经实际运行。

主要模块规模：`codex-rs` 10,502 blob、research 19,661、tools 1,675、qualification 683、experiments 696；余下顶层均在完整清单。root 56 个直接项中只有 research 的树身份变化，research 173 个直接项中只有 NDU 子树变化。新的完整 inventory 与旧 025e 报告同时保留，不把旧截点称最新。

## 3. 产品正式调用路径：已有实现与尚需接线之处

### 3.1 输入、共享 encoder 与 Cell

`multimodal_stem.rs` 的 `MultimodalStemProjectionV1::project` 是实际有限 Q24 实现：逐已声明模态执行有界 affine projector，缺失模态输出零向量并追加 mask；宽度、参数、世代、来源和 manifest 全部入门。它不自行读取像素、波形或 token，也不训练 projector。它的输入是已给定的 `features_q24`，不能据此推断跨模态语义 encoder 已训练。[C01]

`shared_encoder.rs` 的 owner 会调用外部实现的 `SharedEncoderDriver::encode`，保存同世代、同输入摘要的共享 `Arc` 特征批，限定特征与 Cell 个数。真正实现了“一次 encoder 结果被多 Cell 消费”的类型与身份路径；具体学习模型仍由 driver 提供。本文件没有训练器，也没有证明特征是控制充分状态。[C02]

`cell_kernel.rs` 已有封闭的 checkpoint/transition 适配。默认 `SparseConfig` 仍调用原 `sparse_tick`，readout 包含 activation/active fraction/prediction error。`cell_worker.rs` 则管理队列、共享特征缓存和 generation high-water。后者是进程内 worker 路由合同，不负责创建真实 OS worker 或取得模型/效果权限。两者不是空 placeholder，但功能范围不能混写。[C03][C04]

`cell_inference.rs` 在 control call 前做 durable owner admission；未知物理结果保留 pending，由 `recover_cell_inference` 查原请求，不重新派发。`cell_sequence_bridge_v1.rs` 将 staged pending、异步 acquire 和真实 worker 返回接到 owner commit，明确先有普通 owner assignment；它不会自己授予执行权。这里生命周期接线是具体代码，仍要有满足同一 contract 的实际 driver/control backend 与部署输入。[C05][C06]

### 3.2 NDU、Bellman 与输出 portfolio 并非一个无差别算子

产品 `hepta-control-plane/planner_ndu.rs` 确实调用 `evaluate_candidates_with_policy`：先接完整 owner contributions、utility/evaluation/scalarization profiles，再核候选与 owner coverage，并绑定计划。它是正式产品候选组合路径，不能笼统说“NDU 从未被产品调用”。[C07]

但 `hepta-ndu` 的有界多轴效用、Pareto/feasibility/profile 门，与研究中的 entropic、cubic paid J、moment variance/logcosh 算子是不同对象。`recursive.rs` 的有限 zero-noise Q32 递推也不是任意随机控制求解器。应在每一桥接层固定完整 operator/profile/单位/时钟，不能只凭名称 NDU 合并证明。[C08][C09]

`progress_tail_table_ndu.rs` 是真实 finite table solver：逐动作计算 optimal interval，同时按已选动作自己的 child policy interval 回推部署值，最终 gap 用 optimal upper 减 own-policy lower；cold table 构造计费、未剪掉的 WAIT 保留、同树各 action 均有记录。这是已实现的有限表优化，不是任意模型在线学习或全局策略最优。[C10]

Agentd 的 `ResearchJointPortfolioV1` 明示为 opt-in research seam，**不安装到普通 Agentd dispatch**。它消费冻结 `JointWorldModelV1`/entropic target、有限 refine/emit actions 和外部终端估计，效果仍由 owner/ACK 完成。`agentd/lib.rs` 导出它说明可被显式接入；导出本身不证明普通路径使用它，`main.rs` 也没有建立该研究 portfolio。[C11][C12]

### 3.3 学习与 HCSN 的产品能力已存在，但域很窄

`shared_terminal_bound_training.rs::train_bound` 使用 owner ledger、数据集 snapshot、Generator 单独签发的 Decision replay 绑定，拟合固定 terminal-cell tabular artifact 并重新验证。它是具体学习入口，不拥有签名密钥，也不扩充生产 Decision 支持集合。[C13]

`hcsn_pen_model.rs` 则是具体的已发布 HCSN 模型消费：限定 HCSNPD01/10,664 B、raw u8 8×2、24 cells、10 logits、固定 normalization/runtime/device/objective；load/predict 前重新核 current registry、Replay 许可与撤销/世代。该模型输出 `DENY_ALL` advice，源码明确不证明训练或授予 adopt。一个真实特定 HCSN 家族 loader 不能代表通用四模态模型已经落地。[C14]

### 3.4 HIA 的实际证明与 owner 执行仍有接口边界

本次 product/tool 树无新增 HIA 修改。已有 `hia_generation_admission_v1` 的六 u64 谓词只核 mask 范围/子集、正 neural_calls 费用与余额、revision 相等。固定 16 例各 native/VM 两侧一致；baseline 与 candidate 为同一 13,720 B artifact、outcome unchanged、adopt false。[H01][H02]

其 addendum 正确保留了真正 owner 门：四轴 checked accounting、epoch/revision/state、pending/failed、期限、操作数、retention/cleanup，并在原 `JointOwner.admit_batch` 原子事务再核。仅 revision 相等会漏掉 restore 后 epoch 改变；这正是文稿给出的反例。标量返回 1 只能作为必要预检，不能直接触发模型执行。[H03]

core admission、encoding 与 lowering refinement 是不同 claim；源码/实际资料限定 unsigned profile/caller/checker/loader 模型，并明确全局权限 false。本审没有运行 VM/native/solver，也不重新验证那些原证明。完整搜索成本和旧过期 context 的工作仍 null，不补零、不声称速度收益。

## 4. 新增 main 研究证据带来了什么

### 4.1 新增条目与强度

| 新增组 | 新 blob | 已保存证据支持的范围 | 未闭合部分 |
|---|---:|---|---|
| compute-choice theorem | 18 | 同输出 extra fee 严格损失、有限停止充分条件 | 不是实测完整计算成本控制器 |
| continuous NDU control | 26 | 有界有限状态率、共同 box 的特定离散族→连续误差 | HCSN 真实 generator/全网络控制未识别 |
| controlled lumping | 17 | 共同动作与逐 action 跨类率/收益条件下闭合 | encoder labels 本身不满足这些条件 |
| finite benchmark census | 16 | 固定有限 index law、逐样本费用与风险目标 | 数据取得不等于预测/calibration |
| interval census qualification | 133 | 48 固定例、38 正/10 拒绝，Q256 有向整数区间 | 不是真实自然 law 或模型 policy |
| finite jump qualification | 92 | 108 固定例、有限控制/误差/反例数值 | Decimal 比较非完整 machine error bound |
| HCSN mean-generator theorem | 9 | frozen-input 线性平均动力学、缺失 second-moment 的证明 | 未识别真实 jump covariance/risk |
| B07 acquisition | 41 | 30 capture、240 JPEG 原字取得及前后身份 | 0 像素 decode、0模型、0训练 |
| pure Fraction prefix | 284 | 20 固定例、8正/12拒绝、0新模型/native/root | actual_owner_route_qualified=false |
| retained storage | 98 | 210固定例、3真实owner、6Torch存储roundtrip | 不等于真实decoder/selector已执行 |
| three-member setup actual | 666 | 固定 bear 的真实模型/owner/恢复及有限失败链 | 普通 one_native、全成本、反馈学习未闭合 |
| theory reviews | 10 | 独立原审阅保存 | 不是新增实际模型结论 |

条目数来自完整树差分；有限例与 actual 状态来自本轮全文阅读的已发布 root gates、lifecycle、README 及明确字段摘读，未新跑其中任何检查器。完整路径见 `CHANGED_BLOB_COVERAGE.json`。[A01][A02][A03][A04][A05][A06]

### 4.2 三成员真实调用链不是只有 fixture，也不是全部方法完成

已全文跟踪其实际快照中的 `setup_planner → paid_query/prefix_bounds → native_value → three_session/three_bridge → execution_guard → image/video delegate`，以及 `qualify_three/tq_run/tq_cases/tq_numeric`。关键合同如下：[T01]

- setup 先有真实 owner pending/ticket/当前 model-bank-source pin，再读取训练 bank；没有先读未来 target 再补票。
- fixed route 直接固定计划；prefix route 对有限 15 plans 做 Fraction 支配/费用界，copy 子集剩一个时解析直达，否则才调用一次真实 native。请求尝试 once-only，失败 poisoned，不自动 replay。
- 保存的计划是固定八 slot 的有限 open-loop action sequence。每步核当前 owner、完整 bindings、epoch、revision、phase、剩余四轴和进度；不能把该实现叫作已经训练的每状态动态反馈 actor。
- image 为实际 copy/learned 委托，video 为真实原 delegate；raw 输入只在 admitted initialize 之后首次取得。原 tree/value/plan anchors 再次核对。
- setup 之后真实 Torch forwards、原子 owner commit、输出本地 ACK 与 crash/fresh restore 均有已发布 actual。fresh 恢复不带原 raw/native/bank 能力，不重新 setup。
- 所有 choices/faults 先 seal，之后才导入独立 Decimal reference；243 根不能回流到当次策略选择。

本轮从原 QUALIFICATION 字段读到：25 neural calls、7,309,312 dense MAC、1,600 events、156,864 逻辑 output B，0 training updates。ordinary fixed 与 analytic、恢复轨迹都选 `copy_video4`，两普通路径的声明完整 setup-model NDU 相等；保存差是 `0E-102`。因此不是“新方法净效用提升”。[A06]

两个 native invocation 是一份 malformed 实际失败和一份完成 work=55,810 后的 persistence 注入失败。后者可资格化读取已完成结果的失败保全，**不能替代普通 one_native 分支的观察**。原 `complete_algorithm_branch_coverage=false`、`normal_one_native_branch_observed=false`、total failed native work/null、full host price/null、conditional error/null 全部保留。[T02]

### 4.3 规范 main 路径与实际科学快照有可数的距离

对 three-setup `original_public/science_repo/` 下每一 blob，去除 snapshot 前缀，逐一查本截点规范 repo 路径：**227 文件，53 exact、174 absent、0 different**。完整映射在 `SNAPSHOT_TO_CANONICAL_MAIN.json`。这是路径/字节事实；227 是该目录全部 blob，不能与文稿别的“科学源223”等不同 scope 计数混用。

当前 actual entry 通过 snapshot repo 自身的 `sys.path` 布局启动；这些原件可以在其冻结环境闭合。规范 main 缺少174对应路径，故不能只把 README 成功摘要贴到普通入口，就声称 canonical imports 与 deployed artifacts 已闭合。缺件不是已存在模块被破坏，也不推翻冻结快照 actual。

最小工程后继应选一个明确任务，先固定 canonical source/fixture/source-identity map，并证明所有导入与 schema 相同；然后用既有 owner 进行一次无额外权限的受界完整轨迹。不能借测试根路径、运行时 sys.path 猜测或宽松来源白名单掩盖缺口。

## 5. 理论、训练、自然数据的结论不可混淆

### 5.1 连续极限取决于准确离散族

新 continuous 文稿明确使用 `E[v] − β(√(1+Var(v))−1)` 的离散聚合，连续风险项为 `−βΓ/2`；它与旧 `−βδ(√(1+Var/δ)−1)` 的极限 `−β(√(1+Γ)−1)` 不同。两者 δ=1 相同并不说明时间细化相同。有限 jump 证据保存 implicit clock 非半群 `1/18` 反例、risk/discount 不可换序等观察。任何新训练或 runtime 对接必须明确选哪个族。[P01][A01]

controlled lumping 要求每个共同合法 action 的收益与跨类率保持，max 后偶然相等不足以资格化所有 action；HCSN mean 理论进一步给出相同一阶均值、不同 family-size 二阶变差的构造。共享 encoder 的输入压缩和 HCSN mean ODE 均不能自动提供真实 NDU 风险率、Markov充分性或自然条件law误差界。[P02][P03]

### 5.2 确实做过训练，结果同时暴露质量差距

旧 main 已有 `global_ndu_training_round_v1`，本轮重新全文读其 README、训练执行及 update 源，并摘读原 RESULT 的完整 work/status 字段：four arms 各6更新，共24；384模型 backward、72候选试探，完整 fixed128-atom law 的 cotangent 经同世代 replay 反传。它不是仅有静态训练设想。[L01][L02]

然而这两个数据源是独立图像和语音任务，development heldout 已被既往工作访问。当前更新在固定 F 上回溯并核 U 同向，不代表递归动态策略已经联合优化，也不代表 rho/lambda 独立改变该实数更新轨迹。

原结果保留：两种结构的 NDU 臂 validation/test 共同 U 略低于对应 mean；original 语音误差更新后上升；四终态语音都差于静音/训练均值语音。共同 U 上升可由图像改善抵消语音退化，不能声称各模态质量均改善。原 initial-only long speech 的8项 `WEAK_SIGNAL_UNRESOLVED` 仍是独立未通过结论；局部初态链通过不说明末端信号可分辨。[L01][L03]

### 5.3 自然数据与条件 law 尚需真实接线

B07 新 actual 已取得固定30capture×8frame，240 JPEG原件，30 GET，保留 past0–3/future4–7 分离；它报告0 JPEG pixel decode、0 model、0 training。该工作不是失败，也不是30capture质量/校准实验。[A03]

目前 three-setup 的 nominal bank/support、固定 capture 与 bound 是一个有限经验模型，不能给当前自然请求的未知 conditional law 一个事后为零的误差。配对样本 census、独立任务混合、随机 kernel mixture、真正同噪声联合输出应分别注册，不能只在主文中换名。现有固定支持21的 native ABI 也不能不经新合同直接承接30支持或任意模态条件树。

## 6. 可实现下一步，按实际阻断排序

### A. 先闭合一个 canonical research→product 源与 owner 接口

选三成员 fixed-capture 路线作为最小目标，固定 snapshot-to-main 的227文件映射，补齐实际需要的174缺失规范路径或正式冻结一个独立可安装artifact；禁止静默混用两个版本。将完整 model/input/profile/owner state 与 effect ACK 接到受界调用入口。验收应包括来源、完整同轨迹输出、被拒的旧epoch和不明确返回不重发；不以 root 导出某struct作为已部署证据。

### B. 独立资格化尚未观察的普通 one_native 路由

先声明一个有限合法输入使 pruning 后确有多个 survivors，保留固定费用、同一生成 law、完整 native W 与后续普通状态 commit。该新输入是独立 experiment，不能伪装原 bear 成功的缺失分支。比较应同时给 generation utility、setup费用、native已知W和完整主机成本未计部分，不把后验 oracle 最优当实时选择。

### C. 训练目标与推理输入合同对齐

把当前可部署 state 显式定义为 observed input features + budget/phase/epoch/pending + persistent outputs/history，并做行动集合一致性和alias诊断；teacher训练可以看终端reward，部署actor不得读未来target。固定μ、完整 own-policy children、optimal upper 与 own lower 分开；当前研究有限表可做oracle/reference，但不是已训练actor。补新的有限闭环模型/actoractual前保留不利 speech 与 mean 对照，不以更多fixture替代质量指标。

### D. 从 finite经验law走向有条件可用的真实风险模型

针对已采30capture，先注册无漏项的paired outcome与time/fee单位、失败保留和初始law，再给有限census结果；推向自然条件分布需要单独可检验 model-error/coverage 假设。HCSN first moment 仅给均值，不给Γ，需真实二阶对象或保守误差界后才接NDU控制。新 continuous 族必须显式区别旧moment/cubic/entropic算子。

### E. HIA只接真正被证明的控制子函数

若使用已资格的六u64预检，保留原owner原子admission、四轴资源、epoch及状态fencing；缺省不adopt。未来新HIA内核须自身core/plan/ELF/ABI/profile/ownedruntime完整资格，不能继承这个16例谓词的结论，也不能把 proof 在手当效果授权。

这些步骤是工程与实验建议，本报告没有派发、修改源码或预填新actual。它们也不使本线 f4/473a/DS 的独立 source/actual 自动进入 main：本树无这些字面命名空间，亦未建立其数学、模型、owner/profile 与 main 的等价映射。本报告不根据路径缺名推断字节绝不曾以别名存在；准确结论是**尚无本次读集支持的集成桥与实际验收**。

## 7. 证据使用与未审范围

本报告不承诺全文审过全部1,410新增blob，不将保存的666文件都写成语义通过，也不把root旧审阅/历史actual当作本次重新执行。大QUALIFICATION与训练RESULT完整原字保留，仅摘读字段的范围在相应extract文件。没有取私有模型权重、Tensor或完整远端89.6MB实验目录；发布root gate描述的全archive审查是原审阅的结论，本次只核其公开原字与仓库身份。

未全文的 science helpers、全部host/transport关闭细节、完整HIA实现、所有product dispatch路径均留在覆盖清单。观察“产品树未变”是全树身份事实；“未证完整通用全模态模型”是当前证据范围判断，不是断言所有未读文件都没有任何实现。

完整 deliverable 包括原 API/旧基准/文件读集/全部路径差分/AST-only清单/报告/封包校验；没有Git写或H调用。

## 精确源码与原件引用

以下链接均固定到同一 commit；本地完整字节、SHA256与Git blob在 SOURCE_READSET/SEMANTIC_READSET中。

[C01]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/codex-rs/hepta-neuron/src/multimodal_stem.rs
[C02]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/codex-rs/hepta-neuron/src/shared_encoder.rs
[C03]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/codex-rs/hepta-neuron/src/cell_kernel.rs
[C04]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/codex-rs/hepta-infer-core/src/cell_worker.rs
[C05]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/codex-rs/hepta-neuron/src/cell_inference.rs
[C06]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs
[C07]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/codex-rs/hepta-control-plane/src/planner_ndu.rs
[C08]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/codex-rs/hepta-ndu/src/lib.rs
[C09]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/codex-rs/hepta-ndu/src/recursive.rs
[C10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/codex-rs/hepta-bellman-operator/src/progress_tail_table_ndu.rs
[C11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/codex-rs/hepta-agentd/src/research_joint_portfolio.rs
[C12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/codex-rs/hepta-agentd/src/lib.rs
[C13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/codex-rs/hepta-agentd/src/shared_terminal_bound_training.rs
[C14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/codex-rs/hepta-agentd/src/hcsn_pen_model.rs
[H01]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/research/ndu_portfolio_continuation_20261229/hia_generation_admission_v1/README_ZH.md
[H02]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/research/ndu_portfolio_continuation_20261229/hia_generation_admission_v1/actual_v2/public_readout_v2/ACTUAL_SUMMARY_V2.json
[H03]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/research/ndu_portfolio_continuation_20261229/hia_generation_admission_v1/OWNER_INTEGRATION_ADDENDUM_V2_ZH.md
[A01]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/research/ndu_portfolio_continuation_20261229/finite_state_jump_ndu_qualification_v1/reviews/root_finite_jump_actual_review_v1/ROOT_ACTUAL_PUBLICATION_GATE_V1.json
[A02]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/research/ndu_portfolio_continuation_20261229/finite_census_interval_qualification_v2/root_and_peer_reviews/root_interval48_actual_review_v1/ROOT_ACTUAL_GATE_V1.json
[A03]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/research/ndu_portfolio_continuation_20261229/natural_inputs/b07_testdev2017_acquisition_v2/actual/SAFE_SUMMARY_V2.json
[A04]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/research/ndu_portfolio_continuation_20261229/natural_inputs/compute_choice_prefix_fraction_v1/reviews/root_compute20_actual_review_v1/ROOT_ACTUAL_GATE_V1.json
[A05]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_copy_retained_storage_v1/reviews/root_actual_review/ROOT_ACTUAL_PUBLICATION_GATE_V1.json
[A06]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_three_setup_actual_v1/original_public/results/QUALIFICATION.json
[T01]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8f76f94205906ce70aeb6d8c558cb5b1524d609b/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_three_setup_actual_v1/original_public/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_three_setup_compute_v1
[T02]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_three_setup_actual_v1/root_actual_review/ROOT_ACTUAL_GATE_V1.json
[P01]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/research/ndu_portfolio_continuation_20261229/continuous_ndu_control_v1/CONTINUOUS_NDU_CONTROL_THEOREM_V1_ZH.md
[P02]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/research/ndu_portfolio_continuation_20261229/controlled_lumping_ndu_theory_v1/CONTROLLED_LUMPING_NDU_THEOREM_V2_ZH.md
[P03]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/research/ndu_portfolio_continuation_20261229/hcsn_mean_generator_theory_v1/HCSN_MEAN_GENERATOR_THEOREM_V1_ZH.md
[L01]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/README_ZH.md
[L02]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_updates.py
[L03]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f76f94205906ce70aeb6d8c558cb5b1524d609b/research/ndu_portfolio_continuation_20261229/natural_inputs/initial_state_content_qualification_v1/README_ZH.md

# 固定 ffcf 提交：真实 checkpoint 编辑源码与已存证据独立审阅

## 1. 结论与范围

本提交推进了真实 Laya checkpoint 的特征工件合同、受保护行编辑云入口、有限数值拒绝门和第一层非线性候选理论。进展有具体源码，也有范围明确的小型控制记录；但此固定提交仍明确声明双父模型的 98 次完整特征前向和后续真实云候选尚未执行。不能据此写成模型质量提高、完整权重恢复、多主机训练提速或生产采用。

旧 0053 审阅的三项问题仍在：terminal 写入失败无有界回执 fallback；returned 计数仍被文档称为成功计数；expected_package_versions 可缺省为空。新增 base preactivation hook 没有修改这些路径。它们不会让整体状态自动变成假成功，但首次真实执行前仍需修正或由完整冻结合同明确承接。

另建议显式补齐主 batch-one 保护 PRICE 漂移门：已计算的主路径值未直接进入最终 AND，而依赖另一条二维检查路径。本轮没有执行或证明真实假接受反例；建议用于消除未单独固定的跨 shape 数值等价假设。

| 固定对象 | 身份 |
|---|---|
| 仓库 | TrillionniumFoundation/hepta-private-ci |
| commit | ffcf216beeeaf0f251a36930e5d9987844fa99d3 |
| parent | 282ad249236cb474307e215a56a27b6f8074b9a7 |
| tree | 163c29292dc652c77a3513d5512a0bd7e377794e |
| 主目录 | research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/ |
| 本轮范围 | 29 个变更文件，加 3 个依赖文件，共 32 文件、231,315 B |

29 个变更文件均已阅读全文/源码。额外完整读取当前 margin_edit.py；当前 admit_extract.py、verify_admission.py 从固定 commit 取得并与 0053 已完整审阅版本逐字节相同，复用原语义审阅。精确 Git blob、SHA-256、字节数和阅读范围见 SOURCE_IDENTITIES_V1.json。目录枚举不计为源码审阅。

本轮没有执行这些模块、测试、求解器、模型、forward 或云任务，没有读 NPZ、真实权重或私有输入 payload。只使用公开 Git 源、作者已存公开结果和先前公开审阅。另一条 Pythia 实际链不改变本报告对固定 ffcf 的判断。

固定入口：[ffcf commit](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ffcf216beeeaf0f251a36930e5d9987844fa99d3)。

## 2. 实现推进到哪里

| 部分 | 当前实现与范围 |
|---|---|
| freeze_cloud_run.py | 接收已完成的双父 terminal 和三份 NPZ；核状态、父/输入/源码身份、数组合同及预算；生成六模块代码 bootstrap、四份独立私有输入和 manifest。自身不派发云任务。 |
| runner_body.py | 两父各做 equality 与 margin 两条 scorer.3 行编辑；检查保存后因子、原范数、PRICE/action suffix、训练 margin 和保护行为。新增 encoder forward 为 0。 |
| input_contract.py | 同一已校验 raw 的 NPZ 解码、canonical binding、父/来源/行序/标签隔离、F32 shape、原始输入和 head 对齐。 |
| row_obstruction.py | 数值选类别差，再用精确二进制有理数复核理想行范数必要条件；不证明原 F32 或完整模型不可行。 |
| nonlinear_first_layer.py | 固定 B、选一个可达方向，将 GELU 标量根与共同受保护插值连接；未嵌入六模块云 runner。 |
| extractor 增量 | 同一次完整前向捕获 scorer.1.base 输出前四行，未新增 forward。 |
| protected solver 增量 | local_statistics 新增全局权重和有限性拒绝；独立检查器只改说明和 scope 标签。 |

“六模块 bootstrap”不是“本提交新增六个云 Python 文件”。cloud_experiment 新增五个 .py；实际嵌入 runner_body、input_contract、row_obstruction、既有 protected_row、independent_checks、margin_edit。非线性模块没有被加入这条执行入口。

| 关键文件 | SHA-256 |
|---|---|
| freeze_cloud_run.py | 6cac30123be916274e5a2c3211a6b6cca976d62784476c73646ca96867a47042 |
| runner_body.py | e51a47710e4cf2b1b1f3757f62be182a15a0e23fb2761dca314b67ab74523f52 |
| input_contract.py | 2b36d00d6cf59d3d56dbeabb232a1df33460dce3e1bde06b6a4a6b949e6ea1fe |
| extract_features.py | 730b1aeedcb3467e3c6528e8ce0b8edd28c80fd0aaf6de23b8cb24bac3d74e28 |
| protected_row.py | 5c760078a732361f7d7ad1dd0c8fb40d1c4939ba2134da52d9fe3d4abde7d933 |
| margin_edit.py | 115ab678cf59d3d7f65acb5a63f762355e22c9e24b9807fd88311f922123db36 |

来源：[cloud 目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ffcf216beeeaf0f251a36930e5d9987844fa99d3/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/cloud_experiment)、[extractor](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ffcf216beeeaf0f251a36930e5d9987844fa99d3/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/feature_extractor/extract_features.py)。

## 3. 原结果支持什么

下表是固定提交的作者记录或明确标注的消息衍生摘要。本轮没有复跑，也没有重新取得其私有过程材料。

| 记录 | 可以支持 | 不可扩大为 |
|---|---|---|
| extractor VALIDATION_SUMMARY | metadata-only preflight；Torch/load/forward 均 0；未变 admission probe 被复用 | 完整 base 重验、模型载入或 98 前向 |
| WEIGHT_SUM_GUARD_CHECK_RESULTS | 新 overflow 回归+既有 weighted-shard 回归，2 项通过；NumPy 2.3.5；测试体 wall 0.039078301 s、CPU 0.041766005 s | 当前版本全套 11 项、Torch 行路径或真实模型 |
| 原 11 项 solver 报告 | manifest 明确归属修改前源，原件未改 | 当前源的新执行结果 |
| 两份 row-obstruction JSON | 各保存三个小型边界/短缺/相同特征案例 | 六个新的真实样本或完整模型不可行证明 |
| norm_boundary_regression | 派生 cap 与原 Python 表达式末位可异判的标量反例 | 已观察真实候选触及边缘 |
| nonlinear 初审和同例复核 | 同一人工构造在保护输出界修复后由接受变拒绝；两次保存候选相同 | 两个独立样本、当前第三版重跑或真实模型结果 |
| cloud 打包/失败说明 | 作者记录打包、受控依赖导入失败和 metadata-only terminal 拒绝 | 已完成真实抽取后的双父科学执行 |

SAME_FIXTURE_RERUN_MESSAGE_SUMMARY 明确 is_original_rerun_json=false，是环境丢失后的已观察消息摘要，没有假造原 JSON hash；本轮不提升其来源强度。首次构造 CPU 0.096120503 s / wall 0.097064234 s，同例复核 CPU 0.039311597 s / wall 0.039347649 s，均属于该人工例子。

RECENT_HCSN_EVIDENCE_RECONCILIATION 引用另一条 168 参数规则网络恢复链，记录两候选均未过预声明质量门。其中 248,832/247,680 forward、wall 300.874901 s 不属于 Laya 编辑；本轮只读说明，没有重新读取/审验两个被引用 Library bundle。

来源：[solver manifest](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ffcf216beeeaf0f251a36930e5d9987844fa99d3/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/protected_solver/MANIFEST.json)、[非线性审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ffcf216beeeaf0f251a36930e5d9987844fa99d3/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/review/NONLINEAR_FIRST_LAYER_REVIEW_ZH.md)。

## 4. 云 runner 已修好的五项源码问题

以下按当前字节独立核对，不直接继承旧 peer 标签：

1. 最终范数：F32 分别合并父/新有效权重，各自转 F64 后相减、平方和，用 Python `(squared / denominator)**.5` 比较 .005/.0025；全局分母使用原顺序 sum(parent_norms.tolist())。派生 cap 仍是求解/额外门，不能替代末端原式。
2. ZIP/NumPy 解析均来自已核大小/SHA 的 BytesIO(raw)，不再按同一路径重新读取另一份内容；禁止 pickle、重复成员、超额解压、complex/nonfinite 等门保留。
3. 主 scorer 每样本采用 [1,7,768]，action 亦逐行，不把 32/16 分区合批当原路径。独立检查 shape 的范围见 N1。
4. protection 的 PRICE/action argmax flip 均须为 0，另要求 action logit 漂移≤1e-5；小漂移不会自动解释成近 tie 行为不变。
5. NLL 从实际 F32 logits 转 F64 后做 log_softmax，避免 F32 softmax 先下溢再截断 log；Brier 亦使用该 F64 概率，输出说明精度，不是原 F32 softmax 的逐位统计。

每父分别绑定 hidden features、恢复因子和 norm reference。原四/六项 mask 保留；配置父额外观测的零有效 action 因子可重放，但不会伪称为原四项 artifact 已有值。protection/development 无目标字段，唯一 development 已曝光，independent_evaluation_qualified=false。

来源：[runner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ffcf216beeeaf0f251a36930e5d9987844fa99d3/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/cloud_experiment/runner_body.py)、[input contract](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ffcf216beeeaf0f251a36930e5d9987844fa99d3/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/cloud_experiment/input_contract.py)。

## 5. 遗留阻断与最小闭合动作

### R1：terminal 写入失败仍可能丢失部分实际计数

Receipt.terminal（第 125 行起）exclusive-create terminal.private.json。成功路径写入失败进入 main except 后再调用同函数；若首写留下部分文件，第二次会因已存在失败。预算、编码、ENOSPC 也可使两条终态路径都失败；没有有界 stdout/stderr fallback。

新增 cloud bootstrap 的失败 RESULT 不修补上游 extractor：两者是不同进程/合同。此问题不把失败变成功，却可能丢失已做阶段与 counters。

最小修补：新版本保留原件，为 terminal write 添加独立受限回退记录，含原错误、已观察计数和阶段状态，投递已保留日志。SIGKILL/OOM 仍由外层记录未知/失败，不把未观察计算填成 0。

### R2：returned 与 validated 仍未分离

full_forwards 第 228 行增加，在 shape/dtype/finite/action consistency 前；model_loads 第 262 行增加，在 CPU/F32/identity/安装代码检查前。失败 receipt 中准确含义是 API 已返回，README 仍称“实际尝试与成功计数”。

新 freezer 同时要求完成终态和所有 stages completed，所以正常完整成功链不会只靠两个 returned 数字放行；问题主要在失败解释及独立成本审计。建议保留原 returned 字段，新增 validated_model_loads/validated_full_forwards，在检查后增加并绑定下游；至少应修文档，不把失败记录中的 returned 称 validated。

### R3：最终依赖锁仍需实物

第 405 行仍为 plan.execution.get(expected_package_versions, {})。记录实际版本不等于强制完整期望集合。Laya CODE_BLOBS 不自动固定 Torch/NumPy/Transformers 等所有依赖。cloud freezer 锁六模块 SHA 和输入 bytes；公开 runner 记录 Torch/NumPy，却没有本批源码内完整数值依赖准入。

正常外层云 profile 可能另有固定环境，但此提交尚无真实请求/完整环境回执可核。首次执行前应固定版本键集合、类型、精确值及实际 CPU 路径，保留实际 readback。资源 admission、metadata preflight、源码 SHA 各有作用，不能互相代替。

### N1：主路径保护 PRICE 漂移建议直接进入 AND

runner 第 234 行记录 scorer_change_max_abs；第 246–251 行直接检查 action 漂移和两类 flip，却未检查 protection.scorer_change_max_abs≤1e-5。现有 batch_one_port_check 使用独立检查器的 k.T，即二维 [7,768]；主 f32_logits 为三维 [1,7,768]。

理想算术相同，很多具体 Torch 路径也可能逐位一致；本轮没有独立固定/证明跨 shape、版本的等价，也没有运行反例。这是显式接受范围缺口与补门建议，**不是已观察的假接受**。把已计算的主路径值接入 AND 不需新增 forward，同时保留二维检查为附加门。

### N2：未执行证据与失败成本不能由源码补齐

completed terminal、98 returned calls、全部 completed stage 与 artifact SHA 的联结有用，但自洽 JSON 不认证其生产者。真实链仍需原 source/plan、外层 frozen request、资源 receipt、输入 attestation、终态和完整产物共同绑定。

若某父/方法失败，FAILED JSON 保存错误和进程 CPU/wall，却不自动保存此前全部 method report 或每个 F.linear attempted/completed 计数。不能把“没有成功 RESULT”写成此前计算均为 0。可增加有限阶段记录；否则未来报告保留相应未知项。

## 6. 独立数学核对

### 理想行的必要范数条件

对目标/竞争类差 d、父有效行 w0、残差 b，若 d·Δ≥b 且 ||Δ||₂≤ρ，Cauchy–Schwarz 推出 b≤ρ||d||₂。源码数值选 pair，再由原 F32 值的精确二进制有理数重算 d、w0=base+B·A、b 和 b²−ρ²||d||²。只有 b>0 且后者>0 才报告阻断，符号方向正确；d=0、b>0 亦正确。

没有 witness 不表示可行，pair selection 不穷尽。ρ 是给定 binary64 值代表的实数半径，不构成原 F32 因子执行或 merge norm 的严格误差连接。scope 已正确限定为已知 ML 端口的理想行条件，不涉及一般计算困难性或密码学问题。

### GELU 与联合更新界

精确 G(x)=xΦ(x)，G′=Φ+xφ，G″=(2−x²)φ；全局 Lipschitz 常数可取 L=Φ(√2)+√2φ(√2)≈1.128904145185155。仅 S 内第一层行改变 E、输出行改变 v，encoder/LayerNorm/bias/其他坐标冻结时：

|s′−s| ≤ ||v||₂||h||₂ + L (||w0,S||₂+||v||₂) ||E||F ||u||₂。

由输出行变化与局部 hidden 变化分解、逐元素 Lipschitz 界得到，方向正确；不自动给 F32 rounding、可行构造或 rank-two 因子的全局最优。

### 固定 B、单方向第一层构造

对 B∈R^(4×2)，选单位 v∈range(B)，c=B†v，A′=A+c zᵀ，则精确算术下 E=B(A′−A)=v zᵀ、||E||F=||z||₂，完整 B A′ 秩≤2。F32 保存后增量不必严格 rank one；源码从保存 A 与原 B 重算 E，不能把舍入前等式当作存储结果。

单点 f_a(t)=wS·[G(a+vt)−G(a)]。|G″|≤√(2/π)，故 |f″|≤M=√(2/π)Σ|w_s|v_s²。若 c0=f′(0)≠0、r0≤|c0|/(2M)，区间内导数保号且至少 |c0|/2，相应小目标存在唯一该区间根；M=0 按仿射/常量退化处理。

65 点网格+sign-change Brent 只找部分根；逐点最小绝对值已发现根也不保证存在共同受保护 z。当前 NO_BRACKET_FOUND_NOT_INFEASIBLE、NO_SELECTED_DIRECTION、selection_complete=false 保留这些范围。w 与 range(B) 正交不意味着所有非线性方向无效，局部梯度还含 diag(G′(a))。

保护输出界 1.13 max_j Σ_s|w_s||(EK)_(s,j)| 在理想模型中放大关系正确；浮点计算值不是严格向外舍入区间。已有人工例子关闭了“preactivation≤1e-5 自动推出 PRICE≤1e-5”的错误；真实 F32/action/profile 仍待实际验证。

来源：[GELU 推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ffcf216beeeaf0f251a36930e5d9987844fa99d3/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/cloud_experiment/SCALAR_GELU_INVERSE_ZH.md)、[联合界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ffcf216beeeaf0f251a36930e5d9987844fa99d3/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/cloud_experiment/NONLINEAR_SUFFIX_AND_OBSTRUCTION_ZH.md)。

## 7. 新捕获与工件预算

同一次完整 [1,7,768] base Linear 输出选前四行，避免 F32 中“总 preactivation 减旧 adapter”反推 base，以及用四行小 GEMM 替代原完整 GEMM 的不保逐位问题。每次只允许一次 hook，最终 keys/shape/dtype/finite 检查包含新增捕获；目标、父和 forward 次数未变。

| 声明元数据 | 标准库整数核对结果 |
|---|---:|
| 每父数组 | 53，旧版 50 |
| 每父 payload | 3,038,457 B |
| 每父新增 payload | 5,488 B=(32+16+1)×7×4×4 |
| 共享 head | 30 数组、966,372 B payload |
| 作者声明每父 DEFLATE 上界 | 3,054,715 B |
| 作者声明 head 上界 | 975,710 B |
| 两父+head+256 KiB terminal 加总 | 7,347,284 B |
| 距 8 MiB 余量 | 1,041,324 B |

本轮只核 shape×dtype payload 与上界加总，未执行 NPY/ZIP/DEFLATE 上界生成、未构造数组。Unicode row ID、token/binding/原始 JSON 上限仍为声明前提。实际序列化有真实 bytes 拒绝门，不裁数据过关。

8 MiB 不包括完整 base、安装依赖、原始私有输入和外层日志，不是整个研究 I/O。cloud freezer 另核四个精确私有输入的 4 MiB/file、8 MiB total、9 MiB equivalent transport；没有实际工件时不能把预算称为传输量。

## 8. 成本与原目标

两父各 32+16+1 个 batch-one forward，共 98；900 s、8 GiB、外层 960 s 是准入/上限，不是观察成本。metadata-only 没有完成这些科学调用。

cloud through_result 从主要数值 imports 前起，含两父/两方法、验证和 proposal 序列化；不含原 encoder 抽取、上传、资源申请、解释器启动及计时后 RESULT 写盘。equality solve_wall 含 row_candidate；margin 在 choice_constraints 后开始、F32 存储/独立验证前结束，不能直接作同口径端到端速度比较。

ACT 错误 3、ESCALATE 0.5 是预测决策 surrogate，不是利润或全局 NDU。历史 development 不是独立 holdout；本地 shard 统计代数不等于真实多机通信/训练收益。

该路线的价值是在已知 parent、实际 frozen hidden features、可写端口和保护约束下构造有限维编辑。它未增加从一对未知模型 input/output 唯一决定整个权重场的可辨识信息。GELU 标量反演只针对已知局部端口，不是完整 parameter-field 反演。

## 9. 审阅完整性与保全

32 个 source 身份逐 Git blob 核验。三个 manifest 中已取得的 25 项 bytes/SHA 全匹配；protected_solver manifest 另列五个未取旧文件，未称再次核过。EXTRACTOR_0053_TO_FFCF.diff 只含新增捕获/描述，旧 R1–R3 未变。

本轮元数据整理的一次先行失败亦保留：通用 manifest 读法把 cloud 的 name 键误当 path，得到 KeyError，预算结果尚未生成；随后按实际 schema 分别读取完成。METADATA_REVIEW_ATTEMPTS_V1.json 保存两次状态。首次工具观察 wall 0.006573698 s，进程 CPU 未独立计量为 null；成功 body 成本在 STATIC_METADATA_CHECKS_V1.json。没有改作者源、跑作者测试或数值模块，不将整理成本当科学实验。

公开白名单限本报告、精确身份/范围、静态元数据与差异，不含真实 State、权重、NPZ、私有路径或输入。完整包另含公开 source、Git 原响应和先前公开审阅快照。Git 发布由根代理统一进行。

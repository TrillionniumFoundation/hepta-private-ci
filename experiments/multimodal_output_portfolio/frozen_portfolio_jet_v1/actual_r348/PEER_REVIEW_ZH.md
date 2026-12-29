# FrozenJet actual：完整保存记录的独立审计

## 结论

**现有 actual 在本报告规定的范围内通过独立保存数据核验。** 完整审计为 **6,453 / 6,453 项**，无失败检查、无异常、无 cleanup 错误。本 peer 未导入候选，未调用模型、优化器、native 叶、参考 oracle、区间候选或 H，未写普通 Git ref。

实际闭合的是：给定二维状态、二维共享噪声、二维 simplex 控制和原始 dyadic jet，完整协方差系数组装进入局部凸目标；host 提案经 P160 的完整三顶点 support-gap 门接纳；同一 caller work port 保留费用与失败前缀；8 个发布动作接到已绑定的真实 HIA residual/division ELF，16 次调用都有完整页、u64 状态和 MXCSR 记录。

这不是新 Torch/encoder 训练，也不是完整原生优化器、真实条件 law 标定、HJB/PDE 全局解或生产调用迁移。本轮原 NodeOwner 的所有 F/B、ingress、root 与 leaf counters 均为 0；其存在证明 caller work/native port 的对象接线，不能代替实际节点前反向调用。不得把其他轮次的 full20 或 Torch 成功计入本次菜单。

## 1. 原件、来源与本次实际工作

原 H：`rog/1a2c34ef5b4-49c7-1966b`。原 request digest：

`013b7e923493cedf603f0e272fb58d98a951e403657791b2defa839b5af06ee1`

保存 START 的 fingerprint 为 `88803784076283615`，精确 Python 整数读取；与 digest 前 64 bit 检查相同，差为 0。该检查只核保存内容一致性，不把推导值冒充另一个服务器回执。本包保留 START 全文不改写。

原状态 exit 0、succeeded、output_complete / output_durable 为 true；stdout 833 B、stderr 0 B，固定 offset 0 的完整双 EOF。唯一 child / runpy 入口为 1，解释器 `/usr/bin/python3.14`、版本 3.14.4、`-I -B`，原 launcher 明确记录 stdlib_only 与第三方导入 0。原科学 elapsed 为 `0.21283805900020525` 秒，outer 为 `0.6078991819958901` 秒；这些是原回执中的时间，本 peer 没有重新测量科学。

| 原件 | Bytes | SHA256 |
|---|---:|---|
| SOURCE_BUNDLE.original.json | 354165 | e746f18199e43c030398f7b8319f54141675a013b0168bc4a45d83c9d7964bee |
| SOURCE_FREEZE.json | 3542 | 52e7cf85cc1ed588b14a67fbdece59b3dd65e42f699b97722b71a068c3d78932 |
| RESULT.json | 30569 | 0bb169b9dcc731da75365bcf9cc984260cb6eb3edcdfe9742e2fc43bfa63a4e5 |
| NATIVE.json | 28500 | b1f16750c894ded2071be58153a60cce3cdeb7c7558c6eb6d5a0ac0ddc41a44a |
| OUTER_RESULT.json | 57289 | 7238b2b7bdeb73cd16e86662c45a42f76e75da8421259531ded9bad1e5961220 |
| FROZEN_JET_COMPLETE.tar.gz | 310708 | 15a0000f14d162e581b62ca97e210f861811c0a817afd6c5b51694459111c03e |

从 START 中实际传入的 `-c` 源文本作 AST 提取，得到原 owner 48,478 B / `3c8fe76a7fe16327040e3f604e5c188678d8ee3b27222d8202cfd322ca308d34`；只作文本提取，没有执行。其 CFG 绑定科学源 Git blob `15b5c310e3e410f97a735c73911f91b772d0c62c`，本 peer 对已保存 354,165 B 计算 Git blob 身份，精确相等。提取结果见 `PROVENANCE_EXTRACT.json`，完整 owner/CFG 另保存在 `authority/request_source/`。

本次先独立复制 **37 个原 archive 成员 + 8 个父目录原件 = 45 件**，输入共 2,208,953 B。原 archive 有 5 个完整版本绑定页；逐页 base64、chunk SHA、offset、next_offset、size、version 和 EOF 接合后与 whole SHA 相同。解压后的 tar 为 1,310,720 B；37 个文件的实际内容合计 **1,281,382 B**，每个成员的完整字节均与 Root 已恢复文件一致，未只核文件名或摘要。

源包 **44 成员**全部逐字核 bytes / SHA 并展开；SOURCE_FREEZE 列 **25 件**（24 Python 与 PARENT_NATIVE_BINDING），实际部署为这 25 件再加 freeze 自身，共 26 件。24 个 Python 只做 AST；12 个本地 frozen_jet 文件另与源包逐字接合。源 freeze 的 SOURCE_ONLY 字段是原冻结时状态，保持原字，不把它误读为 actual 尚未执行。

完整 audit 前后核对 147 个本地路径观察（原件、独立副本、展开源与本地源），同 fd / path metadata 与 SHA 均稳定；两遍总读 9,702,004 B。本地完整保存算术审计 elapsed `1.8311059809930157` 秒。这是本 peer 实际执行的 stdlib 检查，不是新的科学入口。

### artifact index 的准确语义

ARTIFACT_INDEX 与 outer.artifact_rows 各为 **37 条记录**：**36 个存在文件的 pin + 1 个显式缺席的可选 OBSERVATION_TIMEOUT.json**。归档把 ARTIFACT_INDEX.json 自身追加进去，因此是 **37 个实际文件**。本包不伪造缺席超时文件，也不声称它被下载。

本审计器 V1 最初误把 37 条都当成含 path 的文件，完成 649 项前缀检查后在可选缺席行出现 KeyError；其中 1 条错误的“index 应为 36”检查失败。它未到达任何 packet 系数或证书算术。V1 源、380,395 B 原始 partial result、exec 回执均保留，结果 SHA 为 `a822825252e7eb313532d8ffa3c2bfbcd42d481d88bdb54fb354948da78d10dc`。只按原 schema 修正自有读取器、另立 V2 输出后完成 6,453 项；`AUDITOR_SCHEMA_FIX.json` 和最小 patch 给出精确变化。此错误属于本 peer 的读取器，不是原 actual 失败，更没有通过修改 actual 来消除它。

## 2. 系数与数学对象

本轮原 packet 是固定数学 fixture。context 绑定 declared public state、预算、clock、动作、law/sigma 来源、偏好/单位、参数快照与 jet 内容；它明确写 `not_encoder_forward=true`、`declared_mathematical_fixture_only`、无真实 jet 校准。R2 试图提升为真实 law，R3 修改 expected clock，分别被拒绝。内容 hash 的作用是绑定输入，不是证明 law 真实或信息公开。

独立审计从原 hex words 取精确 Fraction。完整两个噪声列保留：

\[
M_{ij}=\operatorname{tr}(S_i^T H S_j),\quad
h_i=\operatorname{tr}(S_i^T H\sigma_0),\quad
R=K-M,\quad \ell=B^Tp-d_c+h,
\]

\[
a=\sigma_0^Tp,\quad G_i=S_i^Tp,\quad
\kappa_0=b_0\cdot p+\tfrac12\operatorname{tr}(\sigma_0^TH\sigma_0)-c_0.
\]

每个完成 assembly 的 9 份原记录均与独立精确组装相等。原始成本中的 `c0 + dc·u + uᵀKu/2` 各只出现一次。24 个原先保存的固定 probe，另从 sigma(u)、b(u)、c(u) 原数组收缩，逐式核常数、投影、梯度与成本值；没有用候选 assemble 函数作自己的真值。

最小化的对象为

\[
F(u)=\tfrac12u^TRu-\ell^Tu+
\beta\bigl(\sqrt{1+\|a+Gu\|^2}-1\bigr),\qquad
Q=\{u\ge0:u_0+u_1\le1\}.
\]

原准入要求精确 R PSD、beta 非负，因此该 F 凸。正定时 `det(R)/trace(R)` 是可用曲率下界；奇异时只报告值 gap，不据零 lower bound 宣称整个 norm 目标必然无曲率。本 peer 逐份核对 R 的对称性、对角与行列式、保存的曲率及 Lipschitz 常数。

N0 的完整共享噪声使 M 与 G 同时抵消；N1 使用不同的、错误对角化后的物理模型，因此得到约 0.168 的控制而非约 0.5。两者是必须区分的模型反例，不是同一模型的合法近似。N3 的非零 sigma0 与 cross 项也实际存在并被保留。

## 3. 接纳证书的独立核验

对原来已保存的每个动作 u，本 peer 没有搜索新点、求新根或重跑 AFW。它检查 exact primal feasibility、P48 网格与原动作/提案一致；从精确 a、G、u 得到 x，直接验证保存 norm 区间的正端点满足

\[
s_L>0,\qquad s_L^2\le 1+\|x\|^2\le s_U^2.
\]

随后只用这个已有区间的有理倒数与精确系数，独立构造 F 与完整两维梯度的有理范围；保存 P160 区间包含它们。对 3 个顶点逐个做带符号区间乘加并取 max，核对保存 gap 的 lower/upper 和原 `≤10^{-8}` 门，未放宽阈值。包括 R6 的故障前缀，一共 **9 份证书、27 个顶点**。

凸性给 `0 ≤ F(u)-F* ≤ Γ`。若曲率 m>0，最优点的一阶条件与强单调给 `Γ ≥ m‖u-u*‖²`。本 peer 通过保存 distance 上端的平方检验它至少覆盖 `Γ_upper/m_lower`；没有重新开 sqrt 搜索。Q2/Q3 的 distance 必须为 null，原件确实如此。

| 正例 | 原动作约值 | P160 gap 上端约值 | native receipt |
|---|---|---:|---:|
| Q0 interior | (0.25, 0.25) | 0 | 1 |
| Q1 budget | (0.75, 0.25) | 0 | 1 |
| Q2 flat | (0, 0) | 0 | 1 |
| Q3 rank-one | (0.5, 0) | 0 | 1 |
| N0 shared cancel | (0.4999999998835847, 0) | 1.1641532185403987e-10 | 3 |
| N1 diagonal countermodel | (0.16818826354574412, 0) | 8.506656061859958e-11 | 3 |
| N2 two-active norm | (0.2577973072091311, 0.25779730769956544) | 8.61825915098199e-10 | 3 |
| N3 offset full covariance | (0, 0) | 0 | 3 |

表内十进制只是可读显示；接纳用原始大整数 / 2^160 和精确 Fraction，不以这些舍入显示作判定。最大上端约 8.62e-10，低于固定 1e-8 门。

原 5 次 QP 前缀（4 正例加 R6）中的全部候选、保存目标值与 P48 向下量化通过恒等式检查。原 4 AFW 合计 **1,500 次保存查询、48 次 outer observation**，其中 N2 为 1,429 / 43；本 peer 只核它们的结构、给定 step 到下一 P48 点的恒等式、连接和费用，未重新计算查询的浮点梯度。N2 原独立多项式记录 64 行的 midpoint / polynomial / 最终 bracket 均按已有行核对，不生成新查询或延长二分。

### transcendental 与 native 的精确范围

support gap 的独立核验不需要新的 log/exp。保存 logcosh→reaction→Hamiltonian 另核区间代数；继承 P160 的固定 degree exp/log1p 尾项代码已全文审阅，但本 peer **没有再生成一个独立 logcosh 数值包围**。故对 Hamiltonian 的表述是“原算法来源与保存代数已接合”，不能把它冒充另一轮新的 transcendental oracle 执行。

## 4. native、ELF、journal 与费用

五个实际 ELF 的完整字节都在本包里，共 **72,760 B**；它们不是仅路径或父件 hash：

| ELF | Bytes | SHA256 |
|---|---:|---|
| MXCSR.so | 13728 | f928d9c81bb65d988cf565214d4c47437f50577e591667eb5bfaeeac610abc42 |
| residual.so | 13736 | 2a38c499d695fe6d11d949b9cb3068272b200f847692dd5601402501371073d5 |
| slope.so | 13728 | 4c90580f6053a2f031d51b577610e69f7c0c96dfda2ee2308fb2b350c87adedc |
| scale7.so | 17832 | d7a56f3c08f5df5f56235aab2bf6625de2ed22f9c539c5eb1bca31b242422431 |
| division.so | 13736 | b4c94863f44486525bc6f69165b5ff9cf3683b9677a051df45988555f2885634 |

每件 ELF 与 actual binding、outer 前后 metadata/SHA、journal load receipt 一致，ELF64/little-endian/ET_DYN/x86-64 header 相符。原 loader 的 sealed memfd 记录 seals=15。这里没有重新 dlopen、执行或反汇编这些 ELF。

16 次原 native return 全为完整十进制 u64 `0`，ABI/core 均 0；8 residual、8 division，slope / scale7 调用为 0。每次 4 个完整 4096 B frame，共 **64 页 / 262,144 B**，fill/block 解码、完整 SHA、输入 words、返回 words、页外 canary、source before=after 均通过。完整 MXCSR before=after，RNE、no-FTZ、no-DAZ 位门通过。

reaction 叶输入与原 packet 的 rho/lambda/v、原保存 host logcosh witness 逐 word 相同；这里 residual 的 rhs 是 0，非零结果是反应项，**不是求根收敛**。division 两叶各对应同一 noise column 的 x/s。保存 mixed gradient / reaction / Hamiltonian 对 P160 端点的 error_upper 以 Fraction 重算一致。本 peer 不重放 native RNE 算法，亦不把 host hypot/logcosh 说成 HIA 已实现。

NATIVE 的 16 行与 8 个 case 的 receipts 展平后逐字一致，再与 76 条 journal 的意图/返回对齐。全部 event ordinal 连续；image load、admission、certificate retained、native intent/outcome、ready、refusal 的完整顺序相符。ready 仍为 `published=false`，真正 publication 在最后状态赋值后；R6 的抛错 callback 没有被伪造成一条成功 certificate journal 写入。

实际计数为 image load attempts/loads 5/5、native intents/returns 16/16、mprotect 32、shim get/set/mask 85/35/1。计数与原源码调用结构相符；没有据成功回执补算未发生的 leaf。

结构费用合计 **119,683,152 / 200,000,000**。所有 episode 都用原 caller 的同一个 charge/checkpoint/reject port，费用不退还、不为失败重建账户。逐项重算 setup、construct/retain、admit、assembly、QP、保存的 AFW 查询/迭代、certificate、native leaf、independent check 与实际 spent 完全一致。这些是明确的 host phase 报价，**不是 CPU 指令数、每个 bigint 乘法价格或物理生成服务费**。

原 admission 声明 H600 秒、CPU100、2GiB；科学门 480 秒、每例 45 秒。实际 archive cap 24MiB、decoded 32MiB，owner read/write cap 384MiB / 64MiB；实际 outer 读 19,464,302 B、own write 1,053,268 B。science 的保存计数为 read 813,626 B、RESULT 写前 write 705,859 B，均在原 512MiB / 16MiB 门内。RESULT 的 read_bytes 捕获在最后 journal read 前，而 read_records_before_result 包含最后这次 read；扣掉 journal 的 58,312 B 后精确相等。本 peer 区分这个捕获顺序，不把它误报为漏读。

上述 H/CPU/内存是原请求/Root admission 的约束；本包没有另一个内核实时配额测量，因此不声称新增的 OS 资源观测。

## 5. 七个拒绝与副本范围

| 拒绝例 | 原错误码 | 已发生费用 | 保留的边界 |
|---|---|---:|---|
| R0 | UNPROVED_CONVEXITY | 6450000 | exact R 非 PSD，未进入 solver/native |
| R1 | ASYMMETRIC | 6250000 | H 非对称，不静默对称化 |
| R2 | FORECAST_TRUTH | 6250000 | 预测 law 不被提升为物理真值 |
| R3 | CONTEXT_CHANGED | 6250000 | expected clock/context 逐字不等 |
| R4 | COST_DOMAIN | 6250000 | 负成本域拒绝 |
| R5 | EPISODE_BUDGET | 6050000 | cap 6249999，admission 预费在复制 packet 前被拒 |
| R6 | INJECTED_JOURNAL_FAILURE | 8550000 | 证书完整保留，未发布，native 0 |

每个拒绝的 case / attempt / meter first_error 一致，cleanup_errors 为空；拒绝后没有动作或 native receipt。R6 保留完整 q、QP、P160 gradient/gap 与 interval work；其 phase 为 certificate，journal 只有 admitted→failed。这是固定 Python caller callback 负例，不是本 peer 新注入的 OS 故障。

原资格对每个 owner 的 report 做两次预付 deepcopy 读取，第一份副本进行嵌套污染，保存第二份及 `report_snapshot_independent=true`。本 peer 全文审阅 deepcopy/snapshot_check 源并核第二份完整 source/work/error/certificate/native 字段及 ordinal=2，没有发现污染。第一份污染前的完整 report 与 old_digest 没有单独写成原件，因此这里只能准确称“原已执行的副本测试回执与源码接合”，不能声称本 peer 从保存文件重新运行了 alias 故障或认证了任意并发 mutation。

## 6. 源码语义覆盖和剩余范围

本 peer 的全文语义阅读覆盖 frozen_jet 的 11 个非空核心模块（packet/config/fixtures/coefficients/optimize/certificate/owner/port/checks/work/qualify）、enclosure arithmetic/transcendental、evidence_io、native、identity，以及 MATH_JOIN / RESOURCE_AND_MENU。NodeOwner 只读到 constructor/初始 stage：本轮并未调用其 F/B。其余继承 root_loop、pullback、scalar_control 与包标识文件做全字节身份 / AST，未把它们说成新方法的全文数值复核。全部 44 成员仍完整提供，Root 可复核任何未在本轮作语义结论的父源。

可复用的进展是“可审计的、完整共享噪声局部 Hamiltonian 控制接口 + 有真实 native 叶返回的严格 gap 发布门”。尚需另立任务才能连接真实 encoder/critic 的 calibrated jet、真实动作/clock/law、实际媒体产物与完整 paid work，并从局部条件推至动态控制或训练结论。本 actual 没有补上这些未知条件，本报告也没有将它们默认成立。

## 7. 交付件与审计状态

- `AUDIT_SAVED.v2.py`：57,509 B / `b7868cf66f4cdc919cf81c16d295018aef4e326f78b74e313ce84637aeb5fe4f`。
- `AUDIT_RESULT.v2.json`：2,111,176 B / `5246c371f2646bb822949a176e4ff4a2b275dcb17dd700a8aba1b59f633766b6`，完整 6,453 checks、全部精确 case 量与前后身份。
- V1 审计器、部分失败原件、schema 最小修订、AST 与实际 exec 证据全部保留。
- `authority/actual/` 保存 45 原件（包括原 archive 及完整运输页）；`authority/bundle_files/` 是原 44 成员的全字展开；`authority/request_source/` 保留从实际 START 提取的完整 owner/CFG。
- 包装归档是本 peer 对已有字节的存储操作，逐成员 whole-byte roundtrip；不新增任何科学成功或替换历史原件。

# 当前 NDU 数值边界与 HIA 的最小兼容接线

## 结论与本次范围

当前 58b6 同点流程所调用的 Rust worker，并不是整个 400 维生成器或完整 C0 求解器。它负责两原子、一个增量维度、一个 utility 维度的加权条件矩与其解析 VJP。R3 的 HIA F64 Core 已具备同一类六输入／十三输出、176 字节 tape／两种子／八输出接口；C3 又覆盖了混合协方差前向 tape 的两个单位种子。现有 R3 包中其实已经包含 `HIALawClient` 与 `modal_hia_adapter`，本包原字复用它们，不另写一套数学。

本次补的是两个具体调用端缺口：

1. `boundary_origin.py` 将原 58b6 实际保存的 71 条 callback 全部接成 8 个有来源的输入／种子／Rust 返回行；`boundary_replay.py` 用实际 HIA 新前向及其新 tape 作 8 次 VJP，对照 168 个原始 F64 输出词。它不启动原 Rust，不重算模型、codec、目标、C0 cubic 或 CE。
2. `gc_hia_objective.py`、`gc_hia_reverse.py` 仅改原 GC 的 import 接线；`gc_hia_port.py` 为真实 fresh live rows 提供一个明确的新调用口，并单独验证 HIA 的 131 条 callback。旧 58b6 的 exact-type、HELLO 和 71 条 Rust callback 门完全保留，不能用新包冒认旧正常完成。

**本包尚未运行任何函数或资格。** R3/C3 的实际生产者调用 `Gateway` 和 public consumer，没有调用这里继承的 `HIALawClient` 或 `ModalNativeAdapter`；因此不能从那些成功推断本适配器已经实际通过。新包没有新的实际 PASS、normal、lease 或性能结论。

## 1. 逐字段 ABI

原件依据：`provenance/native_c0_client.original.py` 的 `linearize`、`vjp`；`source/hia_law_client.py` 的同名方法；`source/two_atom_core.py`。所有字段顺序都是协议的一部分。

| 部分 | Rust 原接口 | HIA 接口 | 对齐范围 |
|---|---|---|---|
| 前向输入 | 6 个 canonical finite F64 hex：q,p,x−,x+,u−,u+ | 48 字节 readbuf，little-endian F64 | 与 Rust 的数值词逐字对齐；传输端序显式转换 |
| 前向返回 | 13 个 F64 词，附 handle/request/law/estimate/receipt digest | 104 字节 mutbuf + 176 字节 mutbuf，u32 返回 0 | 13 个数学字段对齐；digest、handle、receipt 不伪装同一后端 |
| 反向输入 | 原 context handle、原 request digest、mean_y 与 Z 的 2 个 F64 seed | 同一 HIA forward 的 176 字节只读 tape + 16 字节 seed | 不把旧 Rust 或预期值生成成 HIA tape |
| 反向返回 | 8 个 F64 词 | 64 字节 mutbuf，u32 返回 0 | 独立 raw-weight 两列保留 |
| 生命周期 | HELLO 后新 handle；QUIT 或失败终止 worker | root 公共接口取得真实 lease；client 内部登记新 tape；root 公共接口释放 lease | client.close 只关闭本 Python issuer，明确不等于 release_slot |

13 字段依次为：mean_increment、mean_utility、covariance、cross_moment、z、normalized_weight_minus、normalized_weight_plus、maximum_weight、scaled_total_weight、normalization_residual、condition_estimate、increment_eigenvalue_lower_estimate、maximum_relative_residual。

8 字段依次为：weight_minus、increment_minus、utility_minus、weight_plus、increment_plus、utility_plus、duration_seconds、maximum_relative_linear_residual。

176 字节是 HIA 的 22 个 64-bit tape word，含 marker、六输入、十三输出、factor、matrix norm。Rust wire 并没有返回一份 176 字节 tape；其内部 context 的对象布局不能冒充 HIA tape。

## 2. 当前可接入的数据域

当前 wire 固定两个原子、d=u=1、Increment、duration_micros=1000000；p 在 [1/16,15/16]，q 的 bit pattern 必须等于 binary64 的 1−p；x−<0<x+，|x|≤4，children 在 [−0.35,1]。HIA 还逐次检查协方差/因子/条件数/残差及有限范围；VJP 对种子、中间 K 和返回设有有限上界。原 NDU 由 x−=−sqrt(p/q)、x+=sqrt(q/p) 构造增量，但两个后端仍计算实际协方差，均不能假设返回 C=1。

原 `modal_native_adapter` 的实际输入还包括 400 个 state word、八个 feature word、owner/input/tree/node/kernel/resource 等身份和 current fee。它们通过完整 conditioning digest 固定当前点；这些都不是六词 numeric kernel 的额外 native 输入。

当前下一矩阵直接使用 **8 组真实已保存六词和真实上游混合种子**。不能用 F0/C3 的两个单位种子代替这些混合种子，也不能因单位种子输出正确而推断任意 binary64 线性组合的逐字结果。对照要求 168 词全部相等；若有不同，完整保留差异并拒绝该次兼容结论，不临时改容差、重试或切回 Rust。相等是这八个实际点的性质，仍不是 all-input refinement 或通用误差定理。

## 3. 数学链与费用位置

设原始正权重为 w_i，总质量 S，π_i=w_i/S，a_i=x_i−Eπx，b_i=u_i−Eπu，C=Eπa²>0，B=Eπab，Z=B/C。对 mean_utility、Z 的上游种子 μ、ζ，令 K=ζ/C、A=−ZK。实函数的对应导数为：

- x̄_i = π_i(K b_i + 2 A a_i)；
- ū_i = π_i(μ + K a_i)；
- t_i = μ u_i + K a_i b_i + A a_i²，w̄_i=(t_i−Eπt)/S。

这解释为什么 raw q 与 raw p 仍有两列导数。原外层再用 q=1−p 以及 x±(p) 的实际定义合成 p̄：w̄_plus−w̄_minus+x̄_minus dx_minus/dp+x̄_plus dx_plus/dp。不能在 wire 准入归一后删去 q 列。这里是实条件律的解析导数，按冻结的 binary64 算子次序求值；不是 IEEE 舍入或量化函数的导数。

`modal_hia_adapter.py` 原字保留原 C0 方程：(1+ρ)v+κv³=mean_utility−amplitude·tanh²(Z)。给 v 的上游 bar 时，分母为 1+ρ+3κv²，传给 numeric VJP 的两 seed 分别为 bar/denominator 和 bar·g_z/denominator。ρ、κ、amplitude 的偏导以及 sigmoid/feature/state 链仍由原 Python driver 完成。

费用顺序由 `gc_objective.original.py`、`gc_reverse.original.py` 和两份 import-only 新源固定：

| 费用 | 原位置 | 反向位置 |
|---|---|---|
| terminal P_m | 两 child gross utility 各先减一次，再进入 C0 | −(child_bar_minus+child_bar_plus) |
| current fee | C0 implicit root 求出后外减 | −该 C0 上游 bar |
| dynamic_root | 每个 paid action 的 net C0 后外减 | paid action bar 的负和 |
| static15 | stop terminal 外减 | stop action bar 的负数 |
| critic | 每行 J action CE 后外减 | row posterior seed 的负数 |

H 四列采用原 normalized CE，原费用不搬入 H。六词 HIA numeric kernel 不识别或再次扣除任何费用。局部 `StatePullback.full_state` 已包含 ψ 的八维 feature→state 链及 392 个 +0；GC 仅加一次。`coefficient_bars_diagnostic` 仍为诊断，不再另加到 state。完整 child physical、generator、readout、initial、input 和 encoder 边界反向继续在 host 上，不能把这段局部 400-word 返回称为完整 400-state native 图。

## 4. 生命周期、真实来源与固定调用数

原同点会话是 1 HELLO + 8 LINEARIZE + 8 VJP + 1 QUIT，共 18 command、8 context、71 callback。此前 paired 的 42/167 不能套到这里。

`boundary_origin.extract_boundary` 不仅抄数值表：它核全部 wire LF/SHA 规则，request→return→原 scalar step→原 reverse seed→原 raw-weight 返回的次序；核完整 400-state conditioning digest；核原进程成功 terminal、全部 stdout byte 数、原费用词与 full_state 的 392 个 +0 尾。callback 必须来自已有完整 typed/alias/dense-tuple 解码，不能由 RESULT 摘要或 expected 列拼装。normal/index/independent saved-reader/root-review 的 descriptor 必须来自 root 已核原件；本小模块不是另一个全归档/normal 验收器。

HIA client 校验真实 HIAAgentService 类型、当前 installation、两个真实角色的 build/Core/image/typed signature 和原 official artifacts；每次只调用 public invoke_lease。root 仍负责正式 registry/adoption/current lease 权限，不能复制旧 lease 字典或跨服务 state 假借所有权。R3 已释放旧 leases，本包不默认它们仍有效，不自动重新注册、重启或取得权限。

完整 live GC 接口成功时新 callback 为：registration 2；numeric request/return 各16；buffer 48；primal8；pullback8；client terminal1；host scalar request/return 各8；host reverse request/return 各8，合计131。使用新标签 `gc.hia_callback`，不把它计入旧 `gc.native_callback`。GC 其它原标签和实际原算术未变；完整外层新 caller 必须显式采用这些真实新计数，不能修改或复用旧58b6完成门来假装旧 Rust 会话成功。

## 5. 可执行入口与剩余实际条件

第一步最小数值桥的 Python 入口是 `boundary_replay.replay_saved_boundary(callbacks, origin, client, retain=...)`。它先重新做原 callback 全连接，随后恰好8个新 HIA forward、8个新 HIA VJP；不启动 Rust/model/codec/target/CE/cubic。retainer 必须使用已准入的完整持久化与绝对期限，所有返回先保留再检查；primary failure 不被二次保存错误替换。client terminal 记录不代替 root 的 lease release 原件。

第二步真实 GC 接口是 `gc_hia_port.run_generated_n2(...)`。它接 **本次 fresh、仍 live 的两个 row**、已放行的原 hard provider 与实际服务/lease；调用原18 terminal-provider返回、原47 CE及完整五列反向。不重新生成 rows 的意思只限该 wrapper；调用方取得 fresh rows 本身仍是新的科学生成，必须计真实成本。不能反序列化旧已消费图来冒充 live graph。该函数返回原 column values、完整 reverse、graph identity 与新 HIA 回调计数，供明确新 caller 继续同点票据流程。

现部署差异仍是真实剩余条件：当前通过的 HIA isolated backend 在 x230；现 NDU 58b6 的实际运行环境在 desktop。第一步可将小的71 callback原件迁移到已准入 x230 后端，仅跑数值边界；第二步需要 root 对实际同进程 HIA＋NumPy/原NDU依赖环境另行绑定。此包没有静默换 host、安装环境或启用生产 owner。下一实际结果只有在完整 public lease 与原字留存成功后才可准入。all-input machine refinement、全400-state native执行、完整累计硬件费用、速度提升仍不在本次结论内。

## 6. 源码变更范围

原字继承三件 R3 数值/客户端文件，保留完整父 MF 与 R3/C3 实际 result/receipt。本包只新增三个实现模块及两份 import-only GC fork；精确差分为 `metadata/GC_IMPORTS_ONLY.patch`。原 58b6、R3、C3 及其所有实际原件均未修改。作者检查仅全源静读、文件身份、AST/compile，不导入任何候选模块，不执行提取器、对照器、GC函数或 native。

# 实际联合 NDU / proper-risk 门：直接随机流与持久控制器接口

这是 a733 数学门的显式执行接线候选。原 `joint_gate.py`、`positive_rr.py`、`proper_kernel.py`、`risk.py` 保持不变；runner 必须在启动前明确配置并核验这些冻结依赖的来源。此文件不能替代真实神经 callback、完整输入准入和新 source seal。

## 接口与执行顺序

`gate_streams.issue_case(freeze_sha256, index)` 使用默认 OS 源，返回一个完整新 input block。顶层字段严格为 `schema`、`draw_mode`、`freeze_sha256`、`block_index`、`profile_sha256`、`mask`、`public_seed`、`target_seeds`、`root_streams`。四个 root 按 index 0..3 固定，每个有完整 `shape`、`shape_sha256`、`counts`、`core_seeds` 与 `emission_seeds`；map 的 key 为非根地址的点分隔整数，例如 `0.1.0`。每条 core 边和每个真实 terminal 恰有一枚整数种子。

所有四棵外生 capped RR shape 在任何 encoder/model 调用前独立抽完，然后逐地址独立抽全部 core 与 emission 种子。old/new 对应 root 共用同一 shape 与 maps 做 CRN；一个模型内部四个 root 的随机源彼此独立。这里没有四个 root 的共同随机 prefix：允许复用的 encoder 必须是同输入的确定函数，不能夹带未登记随机性。固定三次 shared 与 STOP，不能把此执行合同无声改成随机 actor / STOP profile。

`validate_case(case, freeze_sha256=None, index=None, require_fresh=False)` 核完整 shape、exact coin 整数回执、逐地址全覆盖和整数范围，返回实际四 root / 双模型的完整计数。注入 `randbelow` 和 `randbits` 只供纯组件，结果明确标 `deterministic_component_control_not_scientific`；生产控制器要求 `fresh_os_exact_independent`，拒绝控制样本进入资本。

`gate_controller.run_joint_gate(plan, proposal, callback, kernel, output, family_directory)` 保持原 a733 调用签名。流程为：一次性 family/candidate claim → 完整 FREEZE 刷盘 → 新 case 全量 ISSUED 刷盘 → callback 完成八棵实际树 → 原 interval evaluator → 原资本方法 → 完整 OBSERVATION 刷盘 → 提交内存资本。所有 JSON 使用排他创建、文件 fsync 与目录 fsync；不覆盖旧历史。不完整 block 不计完整统计样本，不重抽，不退款、不复用 alpha slot。

默认 plan 是 `maximum_blocks=2048`、family alpha=1/20、`maximum_candidates=None`、tau=0、rho=13/20、QQ upper=1。原候选支出 alpha_j=alpha/[j(j+1)]：index=1 的候选支出为 1/40，两门各 1/80、阈值各 80。后续候选只能使用新的 index 和更小支出，不能给每个新目录重开同一家庭。

## 精确随机 law 与信息边界

mask 是 `secrets.randbelow(15)+1`。public 与两个 target seed 是相互独立的均匀 63-bit 整数；每条 core 与 terminal emission seed 也如此，全部有放回。辅助几何每个有理概率直接使用 `secrets.randbelow(denominator) < numerator`，没有先抽短 seed 再用 hash 推导整棵树的独立性假设。达到 cap 的最终概率质量包括完整尾部，不能丢尾或再抽。

实际输入总体应命名为 **nu_seed**：固定 public renderer 对均匀 mask 与 63-bit public seed 的 pushforward。它不自动等于项目的解析 latent prior。实际生成 law 是这些独立有限 seed 经已封 Torch/native forward 得到的数值 pushforward；不把有限 PRNG 输出称为理想连续 Gaussian。OS 源的随机性契约仍是外部假设，内容 SHA 只证明身份。

合法 seed 相等不代表失去独立抽样：独立有放回随机变量可以取相同值。代码不得拒绝、去重或重抽碰撞，包括两个 target seed 相等。原 target guard 若拒绝该测量，则保留该 issue 并终止；不能条件于运行全部成功再声称原无条件 error bound。生成 law 本身存在数值拒绝时的 totality 缺口，仍与 target/IO 测量 guard 区分。

所有 63-bit seed 只在 Python 整数和 Python JSON 读写之间传递。不能经 JavaScript Number、双精度浮点或小整数数组转运；测试覆盖 2**63−1 的精确往返。地址、auxiliary count/shape、research tree 总预算不能进入模型的 logits/state 特征，只可用于 RNG 查表和证据命名；每 child 必须保留同一原 conditional transition kernel。

## callback 必须满足的具体合同

1. 先核完整 model / buffer / forward numerical profile / codec / population / target / kernel / objective / source / backend 绑定，保留原 grad-enabled 数值路径及完整 requires_grad 状态。门无需执行新 autograd，但不能用 `no_grad` 改变原 custom forward 数值分支；模型不训练，不更新 Adam。
2. 显式 fork 仅将 core 与 emission seed 来源替换为 ISSUED 的完整 map；不 monkeypatch、不过滤样本、不按模型输出派生随机数。每对 old/new 共用同一输入、相同 shape 和 maps；八 root 的完整原生四模态交付完成后再读目标。
3. 每 root 的 designated output 固定为 `(0,0,0)`，该路径始终存在，并确实完成三次 core、STOP、decode/emission 与原生媒体 roundtrip。四个原 guard 输入必须来自四个独立 root，不能从一个 root 挑四个共享 prefix 的 leaves。
4. 风险使用这些真实 sampled-text/native-media 输出的 full-QQ proper U4；不能将训练中的 Rao–Blackwell 文本 risk_bridge 数值冒充这一 gate 的 observation。full-Q 的所有正权重、完整 QQ 和 native interval 算术保持原门原义。
5. `RootRecord` / `Block` 使用 a733 原类型；root shape 精确等于对应 ISSUED shape，全部实际 receipt SHA 由真实已完成原件形成。控制器再次比对完整 issue、shape 与计数，避免 callback 静默换树。metadata SHA 不能单独证明神经执行，实际 fork 资格必须覆盖。

## 必要资格与结论限度

真实 3-mask parity 应先在独立资格中用原 schema 产生的种子 map，对显式 fork 与原 d5b7 的每个 core packet、emission、完整媒体逐值/逐位比较；此控制不进入 fresh capital。另需直接 OS 合同的真实 8-root 完整 callback 资格、完整 QQ、target 时序、来源/shape/seed 覆盖负控制，再冻结实际执行 source 与模型后 reserve alpha / 抽主门样本。

纯组件只核精确采样数据结构、最小/最大完整 cap、全等种子不重抽、63-bit 端点、shape/map 篡改拒绝、原 downward capital、已 crossing 资本冻结、失败前缀、single-use alpha 及 durable history。合成 controller fixture 实际调用 OS issuer，但没有神经模型、真实候选或训练数据，回执会明确计数，不能当科学 gate 结果。

如果同一冻结 input law、相应数值 kernel 的 totality、独立创新、有效 native interval 与实际 callback 合同成立，原 Ville 家族界适用；STOP 时序、finite-seed law、target 测量失败和拒绝边界没有因此获得全域证明。接受仅代表该冻结候选在该 input law 上同时满足全局逆值改进与 proper-risk cap 的家族错误控制条件，不代表全模态大模型已全局最优或对自然数据泛化。

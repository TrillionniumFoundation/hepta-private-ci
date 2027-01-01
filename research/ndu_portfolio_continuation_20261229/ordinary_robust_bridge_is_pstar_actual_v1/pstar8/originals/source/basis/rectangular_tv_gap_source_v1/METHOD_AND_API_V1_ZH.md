# 矩形 TV bound → 原 Gap22 的同点 paid-face 接线 V1

状态：SOURCE_ONLY。新独立 namespace rectangular_tv_gap_v1；原 42 件 bound 和 16 件 Gap core 完整逐字继承，未修改。
本包没有新求解器、oracle、runner、模型调用或执行授权。普通测试也仅为源码，actual=0。
本增量实现此前源核对 21c7cb4f9263c7684962e846d3a9497e9fc17d83 的方案；不重新宣称已有凹性/CDF/gap 结论为新定理。

## 1. 有限 API 与实际调用链

入口 evaluate(problem, *, expected_scope, epsilon, work, progress) -> Result。
problem 与 expected_scope 是已接受 tv104_joint_bounded_dag_v1 的真实名义类型；没有新虚构 law。
work 是原 joint_bounded_score_v1.inherited_work.Work 或受信子类，progress 是全新本包 Progress。
epsilon 是严格规范 Fraction，分子/分母各<=512 bit，先查位宽再 gcd；bool/float/子类不代替。
旧 shared Work 的 100,000,000 units 与最多 300 秒绝对期限不变。

链路只有一次原 rectangular_tv_joint_bounded_v1.bound：
完整原 admission → 一个完整 P0 → 同一图的矩形 lower → 显式 paid face → 一个原 compute_gap。
不再次调用 leaf、不重做 P0、不运行旧量化器、不建立第二 owner。
Result.bound 保存该次真实返回的完整 Bound；source、expected_scope、fixed_p0、fixed_gradient 的引用关系在源中核对。
本入口不接受外部手造 Bound，避免把名义 dataclass 自身当作来源认证。
这仍是固定输入的数值组合 API，没有真实 controller/producer 或持久化交易接线。

## 2. 原依赖与导入根

完整原 42 件位于 basis/rectangular_tv_joint_bounded_source_v1，原 16 件 Gap core 位于 basis/approximate_inner_gap_source_v1。
两棵原树的内部路径、正文与控制元数据全部保持；新文件只在本包 science_repo 和 tests 下。
受控导入根按顺序是 science_repo、basis/rectangular_tv_joint_bounded_source_v1/science_repo、
basis/approximate_inner_gap_source_v1/science_repo。原模块名无替换或假名义类型。
原 bound ROOT 接受为 4aa351b8f3726d2a7ac194a3b879b20f0938c523；原 Gap 核接受 d1b0b3238f5fd66f281f12ae42bdff2e4132935a。
完整父包 f745dca35685f1c714326f7792d8c3ab9c40e697、原 Gap core 来源资格包 28892789db6e76fc87d64dcaecc3e12a669e202b。
本包附58逐字继承比较，不重新执行或升级父包的历史通过范围。

## 3. 目标和完整绑定

目标始终是固定图/策略上的 R(w)=inf_{P in C}J_P(w)，C 为字面保存的 node TV 集合之积与固定行。
图、完整观测轴、叶报告、gamma/eta、fee、时钟和 C 均在整个权重域上不依赖 w。
原 Bound 保存完整 P0、所有行 count/radius/原轴/scope、原点与逐叶 context/report/outcome；新 Result 直接保留它。
CallerScope 仅兼容映射 task/law/joint_model/fee/point/epoch，不能代替完整绑定。
具体映射取 expected_scope.dag_scope 的 task_id/law_id/fee_catalog_id/point_id/epoch，model_id 取 joint_model_id。
旧 TV104 的 joint_model_id 可含 ASCII 空白或控制字符；原 Gap 不接受。新桥显式 GAP_MODEL_LABEL 拒绝，不 trim/改名。
其它完整 objective_id、report_version、model/modal/label axes、paid_mask、gamma/eta、图/fee 内容都在 Result.bound.source。
返回仍不认证采样/物理生成律，不证明任何外部声明真实。输入/Work/回调须由同一受信、隔离、非并发调用方持有。

## 4. Paid face 与合法零权重

固定 I 为 paid_mask 的递增置位索引；A_I 把 I 上坐标嵌入完整 K 维，未付费坐标恒为0。
原 admission 已要求 unpaid weight=0、全部权重非负且和1；代码不重归一化。
PaidFace 保留 full_model_ids、paid_mask、indices、model_ids、full_weights、weights、epsilon。
所有 paid 坐标都保留，包含已付费0权重；仅对 unpaid 恒0坐标作明确的坐标嵌入。
当前点要求 0<=epsilon<=1/|I| 且每个 paid weight>=epsilon，否则 PAID_FACE_EPSILON。
epsilon=0 才覆盖完整闭 paid face；epsilon>0 只覆盖这个明确截断域。
paid zero 不符合正 epsilon，必须拒绝，不能删掉它来通过准入。没有跨支持集费用优化或免费扩大 face。
I 单点或 epsilon=1/|I| 不导致强制零 gap：U0-L 仍可能非零。
输出 target 是 FIXED_GRAPH_PRODUCT_TV_PAID_FACE_WEIGHT_GAP；global_policy_gap/cross_paid_set_gap/coupled_target_gap 均 None。

## 5. 与原 Gap 定理的精确关系

固定同一完整 P0，原 bound 给 L<=R(w)<=J_P0(w)<=U0，且 fixed_gradient 包含同一点的完整有号梯度。
在显式 face 上，Jbar(x)=J_P0(A_I x)，梯度为 A_I^T g；因此仅索引原梯度坐标是精确链式关系。
旧凹性/坐标单调条件仍由原 M9 profile、固定法则和非负固定费用给出，不由本桥重新拟合。
任意可行 x 有 R(A_I x)<=J_P0(A_I x)<=U0+g_I·(x-w_I)。
原 compute_gap 的所有 epsilon-simplex 顶点支持函数上界 S_G 给 Delta=min(0,U0+S_G)-L。
源复用原符号选择/完整顶点/8192 bit 安全算术，保留每个方向、乘积和累计。
原 returned inner_error_upper 必须精确等于 Bound.inner_gap，source 必须是本次已保存 GapInput，否则 GAP_INNER_LINK。
不从 lower 极端行提取 gradient；不把它当活动最坏律。P0 的上界和 gradient 不可跨模型、点或epoch拼接。
对控制策略取 max 通常不保凹；本输出不扩到全部动态策略、神经参数、跨face目录或真实 coupled uncertainty。

## 6. 位宽与参数保持

S=2^256；lower_units/fixed_upper_units 在 [-9S,0]，直接 Fraction(units,S)，分子<=260 bit、分母<=257 bit。
原 signed gradient端点在 [-S,S]，相应 Fraction<=257 bit；所有单位转换先核真int和幅度，不接bool。
原权重<=128 bit；epsilon<=512 bit；payoff_range=Fraction(9)，均满足旧 Gap 输入512 bit门。
epsilon 与原权重的比较交叉乘法最多640 bit；epsilon<=1/|I| 的乘法最多515 bit。
原 Gap 的精确8192 bit中间量证明完整沿用，不放宽旧 law/fee/prediction门，不调用float或Decimal。
反序 L>U0 在旧bound及新profile检查拒绝；没有 max(negative_gap,0) 修饰。
M9 的原 rho/beta/lambda/Delta 二进有理数、原 inverse 宽度和所有叶/费用域保持不变。

## 7. 同一预算与期限，保留两层实际计数

原 compute_gap 要求真实 GapWork；新桥严格调用原构造器与函数，没有 subclass、duck-type或替代kernel。
通过原 Trace.atomic / outer.atomic 先不可退地预留128 units，再构造 GapWork 和进入 compute_gap。
GapWork.deadline_ns=min(同一个 outer.deadline_ns,GapWork.started_ns+5秒)，局部上限只会更严，不会延长期限。
每个 Gap checkpoint 调用同一 outer.check；完整记录 hook attempts/completed。
外层的 units/attempted_units/by_kind/library_observed 与 Gap 的 public/primitive/checkpoint/trace 分开保留。
128 是原 Gap 算术硬帽；k=|I| 的成功步数 4k²+7k+22<=114，checkpoint为其两倍加2<=230。
Gap pure Fraction 不更新 P256 f/e 库计数；不把0个 f/e 变化误记为 Gap 没工作。
实际 CPU、内存、宿主保存费用不等于这些逻辑单位；physical_cost 仍 None。

对新桥自身成功路径，除原 bound 外，Trace/atomic 收费精确为 640+7K+16|I|，最大732。
其中包括 epsilon8、clock1、bound入口1、引用核8、paid轴K、face条件2K+4、face保留4K、model字符64、
scope6、profile4、值转换16、梯度转换16|I|、input8、plan64、Gap预留128、inner8、accounting256、return64。
固定 bookkeeping 与原 Work 内部读钟/观察遵循其原逻辑计量口径；该式不是Python/C++指令或CPU时间上界。
计划保守使用额外1024，加到原 bound 的 reserved_units_upper_bound；实际仍按步骤收费。
每个有限失败前缀也不超过该额外预留上界；可信外层异常/截止/预算可以更早中止。
原 bound 全形状纸面上界104373208已经大于100000000；连接后可更早拒绝，绝不重置Work/抬高原帽或承诺全形状完成。

## 8. 原件与第一异常

Progress 在任何计算前保存原problem/expected_scope/epsilon/Work；各阶段原件在后检查前挂接。
bound 返回即保存 bound_result，GapInput构造即保存 gap_input。
GapWork构造成功即保存真实实例；原 compute_gap 末检查失败时，其完整 provisional_result/trace/primary 仍在该实例。
Gap返回后即保存 gap_result，早于外层 atomic finally；局部 public_returns=1 不自动等于组合成功。
gap_outer_completed 仅在外层 atomic 全部后检查通过才置True；独立记录 gap_outer_returns。
之后保存完整 Gap accounting 快照，再构造组合 provisional，最后原 Trace.step 后检查通过才 returned=True。
所有生产异常保留原对象和 traceback 后 bare raise；不执行IO，不在异常路径调用可能替换首错的serializer。
原 outer.atomic 的 secondary 类型记录行为保持；本桥没有新的清理步骤或伪造 traceback。
Gap accounting包括原始trace/pending/计数/旧primary与secondary，Result中的 tuple快照不因后续错误复用而改写。
它不是源码真实性认证；未准入巨大非法输入只保留引用，不复制成无界序列化原件。

新增 Gap 记录仍受原4MiB wire观察界，但完整组合对象包含原Bound，不能宣称整个组合也只有4MiB。
本层不新增wire或保留runner；实际运输必须单独绑定其容器/文件容量并保留完整已有字段。

## 9. 普通测试入口与有限预声明

tests/test_rectangular_gap.py 有11个 unittest 方法，11次新evaluate：3完成、8预声明拒绝/回调失败。
所有方法使用同一 class 绝对300秒期限；每例独立 caller-owned Work，例内bound与Gap同一Work，不跨例假称共用预算。
计划 bound尝试10/返回9；其内完整P0尝试10/返回9，leaf18、fixed backup9、lower backup9、TV extrema9、enclose18。
因此原inverse18/Phi27/moments36；这些是纸面调用账，未执行。
计划 Gap尝试6/返回5，外层Gap atomic完成4，新组合返回3；Gap完成293步骤，checkpoint598尝试/597完成。
原Gap中只有一次预声明 final hook失败；另一次是Gap已返回后outer检查失败，最后一次是组合最终检查失败。
11案包括paid0、非相邻paid轴/正epsilon/保留费用、单paid仍有inner gap、paid0不能删、label差异、原scope拒绝、
共享预算不足不构造GapWork、以上三种末检查状态以及bool epsilon先拒绝。
不执行原42包的9tests或原Gap22资格，不追加第二候选调用/参考/根/有限差分。
正常部署入口仅 evaluate；普通 unittest 是有限源验证，不是新自然数据实验或全策略最优证明。

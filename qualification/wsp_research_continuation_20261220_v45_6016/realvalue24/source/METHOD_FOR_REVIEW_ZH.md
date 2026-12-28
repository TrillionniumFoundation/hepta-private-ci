# 三个已保存负根场景的 dyadic 值势与原生逐行验收

## 状态与固定对象

本目录是新的源准备，尚未计算任何值势、调用独立参考或调用 ELF。唯一已完成的新操作是原件字节提取和结构/行数统计；其原件为 INPUT_METADATA_ADMISSION.json 和 SELECTED_ORIGINALS.zip。旧 raw-mass 36 项合成功能资格已经完成，本任务不重跑、不编译、不修改该 ELF。

固定世界按原 177 世界顺序取 ordinal 8 的 old33_08_train_07（319 状态）、ordinal 10 的 old33_10_train_09（311 状态）和 ordinal 95 的 exposed128_iid_46（991 状态）。它们来自先前已冻结、实际观察到的六个负根 world/law 成员，不重新选目标。每世界分别使用原 independent、learned 两个共同 law。两策略是 reference_r3 和原单轮 native_final；后者 SHA 为 fcfcab250494f24bdbf63d086aa6b8246ac35e13f4978cfb432eb033feb29348，绝不是累计八轮的端点。

这给出 3 世界、1,621 个不同状态、12 个 policy/law 保存值向量（6,484 个有理数），以及两种 lower/upper 模式共 24 张图、12,968 个原生行。已读取的实际结构计数为 6,676 条 selected edges，最大单图 991 状态、439 边、每行最多 3 边；这些数字是原件结构事实，不是新数值运行结果。

## 原法则的逐字含义

冻结 evaluator 为 4,912 B / b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314。原 prepare_law 对每个终端 reward 直接执行 stored_word，后者先要求有限 int/float，再将该 F64 原字转为 Fraction。动作 0、4、5 的 _row 直接返回所选 reward；没有在此处对终端 reward 作概率归一化。

动作 1、2、3 的原 row 使用三元组 (raw_mass, child, raw_fee)。mass 和 fee 也各自来自原 F64 字；只有概率执行 p_j = m_j / sum(m)。因此新接口可以保留原质量 m_j 与每边 fee_j，不将归一化的一般有理 p_j 先舍入为 F64。后继必须 child > parent、tick_child = tick_parent + 1。新 source 对每个被策略选中的终端另行要求保存有理 V 与原 reward 字精确相等；不靠原结果布尔值替代这项逐值绑定。

JSON 中浮点词恢复使用冻结 CPython/FE_TONEAREST 语义；int 必须能精确表示为 F64，bool、非有限值拒绝。最终 driver 必须在读入包含数值的 JSON 前核实数值 profile，不能把任意 caller fenv 当同一来源。unused reward、posterior 和未选动作不重新求值；完整 law 原字保留于输入，旧全 law 资格由实际原件绑定承接。

原 fixed177 与后续 saved-residual 诊断的完整 RESULT、PROCESS_RECEIPT、ENTRY_RESULT、原列表/manifest 均保留。两个 parent 必须真实 success、child_exit_code=0、collection_complete=true。先前 307,936 个保存 Bellman 残差行的实际结果并未在这里重算。两 law 是共同评估 law，不改称任一候选自己的 law。

## 固定值势与数学依据

固定 eta = 2^-45，h_s = 6 - tick_s。对每个原保存规范有理数 V_s = n_s/d_s，仅调用一次有界整数解析，分子/分母均不超过 1,024 bit，分母为正且 gcd=1。观察到的 794/806 bit 不是全域实现证明；本次 1,024 bit 是显式拒绝容量。Python 整数乘除保留完整精度，不调用 Fraction 或任何价值递推。

一次 divmod(n_s*2^45, d_s) 同时给出 floor 和 ceil（负数采用数学 floor），再定义
W_s = eta (floor(V_s/eta) - h_s)，
U_s = eta (ceil(V_s/eta) + h_s)。
每项都检查 W_s <= V_s <= U_s，并以纯整数构造有限 F64 字；若 z*2^-45 的 significand 不能精确容纳，直接拒绝，禁止舍入、clamp 或改 eta。构造后独立解析整字回 2^-1074 格，要求等于 z*2^1029。

若原 V 是固定策略的精确 Bellman 值，delta_s=V_s-W_s 满足
h_s*eta <= delta_s < (h_s+1)*eta。
每条正质量后继都有 h_s >= h_child+1，故 delta_child < h_s*eta <= delta_s。用非负归一化概率加权，得到 W_s <= T_pi W_s。upper 的误差 U_s-V_s 有相同区间，给出 U_s >= T_pi U_s。终端则直接由 W<=reward<=U。这个论证允许负价值和每边费用，且不要求把费先从状态中抽出。

真正原生验收不依赖上述构造“应该通过”的推断。对任意送入的有限 F64 势，原核精确计算
Z_s = sum_j I(m_j) * (I(W_child)-I(fee_j)-I(W_s))，
其中 I(x)=2^1074*x 为整数。lower 要求 Z_s>=0，upper 要求 Z_s<=0。sum(m_j)>0，因此该符号与原归一化 Bellman 行的符号等价，无概率除法、无近似相消。终端计算 (I(reward)-I(W_s))*2^1074。全部工作量是一次逐行验收，不递归构造新 V。

原核的 66 个 u64 magnitude limbs（4,224 bit）与独立符号容纳 degree<=64 的全中间结果；其旧源/36 项功能资格不因本输入改变。每个输出仍完整保存 row sign、magnitude、通过状态及最终 workspace。

## 实际输入、标头和来源边界

selected archive 共 32 个完整原 payload + 1 个清单。原 source inventory 的 414 名字和 result manifest 的 2,904 名字完整保留；本步骤仅消费三世界子集，没有假称重新读取整个 9.65 MB 上游 bundle。所有被选原 gzip/actions/value 文件逐字匹配原 manifest。world、mask、tick、action、value row axis 和原 root=0 都必须一致。

每张图按固定顺序 world -> law -> arm -> lower/upper 编码；所有 CSR 边保留，包括零质量边。每个节点包含本图共享潜势、所选终端 reward 或 continuation 的 +0、原 action/mask/tick、CSR begin/count。每边保存原 mass/fee 的 F64 字及 child。source 只生成字节，HIA 不推断源码来源。

八个 32 B 承诺分别绑定 source/world、原 policy/model、共同 law、保存 V/旧 residual、潜势原字、旧 ELF/资格、这次新 protocol/run contract、实际 numeric profile。完整 header 由 host 另一个不可变不重叠 buffer 传入。摘要相同只证明声明一致；来源、动作、law 和完整终态仍由 host 独立核验。原核输出 SOURCE_QUALIFIED、WHOLE_DAG_QUALIFIED、NDU_ADMITTED、PRODUCTION_ELIGIBLE 四位始终应为 0。本次新 source 不修改这些位，也不提供 production owner。

## 24 张图的计划与负结果语义

预定复用 ELF 75,904 B / b4583ade25928955507dbbc588dc8e0eb2770d335ba153530d9c91fbf50b4d6a，原 qualification protocol 892e5c1c7744b60c2984fe8eb7a27670108ad9a2383708a9a914085508b9d250。仅其原 3-buffer / 6-u64 export；完整 u64 返回、高 32 wrapper、低 32 core 分开记录。无重编译或 scalar helper 资格。

若最终获准，固定 6,484 次规范有理解析和 floor/ceil 对、12,968 次潜势精确 F64 字验证、6,484 个 selected source rows、3,338 个 source edges（lower/upper 共用一次），预期 4,414 个 terminal V/reward 相等绑定。随后固定 24 次独立 unbounded-integer reference 和 24 次原生 target，各覆盖 12,968 行。新增值递推、Actor/body/head、law构造、优化器、训练、RN32、新候选、owner/MCP、旧36/32资格均为0。

每张图保留实际 input、不可变 expected header、完整 reference output、完整 target output，包括 workspace；不得只保存汇总。完整源、只读输入/canary、返回值、MXCSR 恢复、reference 等字和所有 row signs 都通过后，才对对应 world/law 的四张图做一次固定根比较：W_R3(root) > U_nativeR1(root)。最多六个比较，差值保留为有符号整数乘 2^-45。

若分离成立，它证明这两固定策略在该原共同 law 的严格损失下界；不是新能力提升。若任一行或环境门失败，或根区间重叠，保留 false/unknown，不改 eta、不换策略/世界、不重试。精确零根差本来可能落在重叠区间，所以此充分条件不承诺覆盖零差，也不从24图推广到177世界或Actor全原生化。原46,686结构失败与先前值失败始终保留。

## 新证据和资源封套（尚待最终 driver 冻结）

按已实读拓扑，24 inputs 999,392 B，24 headers 9,216 B；一套完整 outputs 7,527,168 B，独立 reference + actual 两套共 15,054,336 B。三者总计 16,062,944 B。额外独立潜势向量共 103,744 B，故固定原字主体 16,166,688 B。最大单个 target output 573,216 B、input 74,344 B，都在原单 buffer 1 MiB cap内。

新协议拟单独规定 32 MiB 总证据上限，各原件 create-only、partial tail/unknown 明示；原 36 项的 6 MiB 封套绝不扩大或复用。stdout/stderr/事件/结果各须有显式子预算，任何打包失败不得删原字或把功能通过冒充完整收集。无需依赖压缩率。此步骤默认复用原资格 host，而不是假设换一个云平台就有相同 glibc/fenv ABI；最终场地、host pins、1 GiB地址空间及有限 CPU/wall 随具体请求交根审。

当前只有 source/AST 与原件 metadata；所有新 rational/floor/reference/native 计数为0。此文不是可执行请求。


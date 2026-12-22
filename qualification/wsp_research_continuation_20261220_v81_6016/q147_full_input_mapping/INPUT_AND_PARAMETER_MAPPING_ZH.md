# Q147 全量约束输入恢复与真实参数接口映射

## 已完成的结论

原 18,545 条约束的保存输入现已完整可读，不需要重做原 LP、rank、LU、模型前向或目标选择。固定的 7,448,981 B preparation 原包包含 373 个成员，其中原 base-input 合同的 335 件、32,821,034 B 全部逐字节核对通过。177 个世界的原 gzip 也已在本地既有归档中逐件匹配。

这解决了数据可恢复性问题，但尚未把 V78 新语义列变成现有 Q147 模型中的可编辑参数。下面给出两者之间的明确边界，以及源代码已经支持的最小扩展接入点。此次只读取保存字节和整数身份元数据，没有生成新特征、响应、权重候选、模型前向或求解器结果。

## 1. 固定原件及访问方式

| 内容 | 现有位置与固定身份 | 本次状态 |
|---|---|---|
| 全量 LP 准备包 | `recovered_preparation/Hepta_Q147_Exact_Opposed_Diagnostic_Frozen_Preparation_20261221.private.zip`；7,448,981 B；SHA-256 `6244df490305fd8d4dfa388a32414fcf933e9daf807191217d1f1a683b1fee54` | 从已保存的 version 0 原件单次恢复；Library ID/version xattrs 完整核验 |
| 全量准备包成员 | 373 件，展开 34,983,664 B | 全部 CRC 读取及原 SHA、长度匹配；没有执行包内源码 |
| 原 base-input | 上包 `original/input/` 下的 335 件；32,821,034 B | 与既有 `neuron_q147_multiline_obstruction_proposal_v1/INPUTS_FROZEN.json` 的 base_input_contract 全部匹配 |
| Common 原数据 | 上包内 `common/COMMON_REST.zip`；2,940,015 B；SHA `2e4589999abd36797794f11bba39407f42c5dd5974da5ddfad61290fc9875025` | 8 个原成员完整可读 |
| 精确合同 | Common 内 `original/SHARED_EXACT_CONTRACT.zip`；1,147,800 B；SHA `5c98e38ec7a741fe3e5489934a26b87a01908bef0355d71db0a7559b3b17e7fb` | 7 个原成员；本次只解析分组及合同元数据，没有解析 38,483 个精确标量 |
| Packed row IDs | `metadata_originals/SHARED_ROW_IDENTITIES.i32le`；263,300 B；SHA `9aa272c6d0e38e082be5684f2c5392a782eb0b64926bc47d83fbd431cf8e7487` | 13,165 × 5 个 little-endian int32 已完整读取 |
| 世界原输入 | `neuron_q147_support_feature_library_recovery_v70/Hepta_All177_R3_E6_Envelope_Original_Input_Provenance_20261221.private.zip`；5,311,128 B；SHA `4ee81b59db1f7fec8b48be9a5fd8046450b1a5e9561b9fe6108327ec3351db88` | `recovered_inputs/worlds/<case>/INPUTS.json.gz` 共 177 件，压缩字节合计 2,338,333，均已匹配原 cases pin |

原 40,794,089 B joint LP 执行归档和 62,784,052 B 旧对偶证明归档没有再次下载。恢复包中的数值矩阵共有 72 个逻辑页、21,609,184 B；RHS 为 146,008 B。本次只核这些字节的 SHA，没有把它们解释成浮点数，也没有重算任何系数。

原件位置改变只产生新的本地访问映射，不改变原运行身份。新完整字节审计见 `COMPLETE_PREPARATION_AND_IDENTITY_AUDIT.private.json`，201,104 B，SHA `3694db68671079407a08c3aa99fe268aad13edc99025b299f5c379ad197d7e54`。该审计的 CPU 为 0.757469272 秒，wall 为 0.777892645 秒；执行工具原回执另存。

## 2. 18,545 条约束分别是什么

| 原联合行范围 | 数量 | 身份及固定语义 |
|---|---:|---|
| 0–13,164 | 13,165 | 继承 active 比较：old33 来源 8,865 条，fresh16 来源 4,300 条；每条可代表一个原 alias 组的多个成员 |
| 13,165–18,250 | 5,086 | root closure 中 1,569 个固定状态的比较；包括 2,506 strict、2,580 weak，其中 1,336 条是零 Q 系数的终止动作比较 |
| 18,251–18,544 | 294 | 147 个原 Q 坐标的 lower/upper box；没有世界或状态身份 |

Packed ID 的五列是 `(origin, original_row_id, group_index, witness, competitor)`。其中 `original_row_id` 是各来源筛常数以前的序号，不能等同于联合行号。origin 0 的 group_index 是原 8,202 个 old group 数组的下标；origin 1 的 group_index 是 fresh group 的键，不能误当作 fresh 数组位置。新审计对全部 13,165 个 ID 和保存的 joint reserve source_identity 逐项核对，而不是只检查 V78 的 99 条支持。

重编码后的完整 canonical ID SHA 为 `cccf1932ad2ff600c29de2f394854c437cda818089aa0db6d77e87da45dc6d78`，与原 Common result 一致。old active 与 11,094 个 old constant 原序号恰好分割 19,959 条比较；fresh active 与 6,022 个 fresh constant 原序号恰好分割 10,322 条比较。

这 17,116 条旧常数比较及 16,404 项固定 B trust 检查是数值 LP 之外保留的原合同条件。18,545 并不包含它们的重复副本。若扩展只改变 Q1/Q2 的得分而完全保持终止得分、Belief 和原表示，这些常数／B 条件的原固定输入不变；改变 body 或 Belief 后则不能直接继承。

本次还观察到两条 old selected 比较的 packed witness 不等于相应组的默认 witness。它们位于原追加目标比较的来源段，因此审计保留 packed identity，不把“默认 witness 一致”添加成新的强条件。fresh 来源完整 witness/competitor 则与其保存的原 witness 元数据逐条一致。

## 3. 新列必须面对完整组成员

原分组覆盖 8,202 个 old group／13,452 个 old state，以及 4,448 个 fresh group／7,140 个 fresh state。V78 只证明选中支持内五个 tap 在每个组内相同，不能把该结果推广到其余组。

对于新增列，保守的完整表示是每条原 active 比较保留其所有成员。此次仅依照已经保存的成员表做整数计数：

| 项目 | 数量 |
|---|---:|
| 继承 active 涉及的不同组 | 6,455 |
| 继承 active 涉及的不同状态 | 9,441 |
| old active 的成员展开比较 | 12,788 |
| fresh active 的成员展开比较 | 6,248 |
| 两来源合计成员展开比较 | 19,036 |
| 加入全部 root 比较与原 box 后 | **24,416** |
| 为上述 state 约束需要的唯一状态 | **10,740** |
| 涉及世界 | **177** |

24,416 是不丢弃原成员的展开行数，不是本轮运行的新 solver 维数，也不是已经证明新特征在所有组内不相同。即使之后发现若干组可以重新合并，也应由固定特征相等检查给出依据，不能选一个代表成员代替整个组。

Q1 影响 9,096 条继承原比较／12,765 个成员比较，Q2 影响 2,904 条继承原比较／4,082 个成员比较；root 部分对应 Q1 2,727 条、Q2 1,393 条。这些计数可重叠，因为一个 Q1–Q2 比较同时受两通道影响。

已有世界文件包含 76,984 个声明状态，gzip footer ISIZE 合计 45,033,579 B，最大单世界声明展开量 614,946 B。本次没有解压这些 world gzip，因此 ISIZE 只是已保存 footer 的预算提示，不能当作新的完整解压验证。按世界顺序一次只解压一件即可构造 10,740 个需要的 tap；不需要把 76,984 个状态都做模型前向。

## 4. 新列与旧 Q147 的关系：仅限固定表示的精确重现

设 A 是旧保存证明中这同一 99 条支持、同一比较方向下的 99×147 约束矩阵。原独立证明回执明确记录 `independent_all147_adjoints_zero=true`，即保存的精确正权重 λ 满足 λᵀA=0。V78 binder 将该独立回执、parent/index、全部 99 个权重及原 identity reference 完整绑定；本轮没有重新计算该伴随和。

新列的符号必须保持为

\[
c_{i,(f,r)}=(\mathbf1[w_i=r]-\mathbf1[u_i=r])\,\phi_f(s),\qquad r\in\{1,2\}.
\]

它与原 A 的“目标／witness 得分减 opponent 得分”方向一致。V78 已按每条支持的全部成员计算：五种特征在各组内恒定，因此所得 μ=λᵀc 正是这个 99 行新列的精确对偶响应，而不是换了一套代表状态或另一种平均方向。

若存在一个旧 head 改变量 d，使 A d=c，则

\[
\mu=\lambda^Tc=\lambda^T A d=0.
\]

所以 V78 八个 μ≠0 的指定新列均不属于 im A。**这只排除在原表示和 Belief 固定时，利用原 Q147 精确重现这些指定比较列。**它不排除旧 head 采取不同的行为修复，不排除修改 body，也不证明最优 NDU 编辑一定需要这组 tap。这个列空间推论不需要继承 rank=98；V78 单列幅度阈值的充分性另有 rank/unbounded-q 前提，二者不能混用。

信息是否已经可观察也是另一问题。例如 remaining_ticks=1−tick/6，而原 public feature 已含 tick/6；其非零 μ 表明固定 48 维隐藏表示的线性读出不能精确提供这个指定列，不表明环境没有提供时间信息。information_age 可由 Owner 已完成的观察历史得到，completion/broken 可由现有 pending/broken 得到，latency 由公开确定时钟表得到。

## 5. 真正的 policy 读取点

固定 `joint_deploy.py` 的 `NumpyPolicy.predict(public,state)` 已持有所需的两个对象：公开任务参数 public，以及 Owner 产生的 policy-facing state。它调用 `represent` 后按原模型计算

\[
h=\tanh(W_1[pub,mass,bank]+b_1),\quad o=W_2h+b_2,
\quad q=[0,o_0,o_1,o_2,1-2p,2p-1],\quad p=\sigma(o_3).
\]

现有 schema 强制 public_dimensions=43、head_dimensions=[85,48,4]。Q147 是前三个 49 维输出行，B49 是最后一行。现有模型没有这八个或十个独立 tap 参数。最小清楚的源码接入位置是在原 out/p 已算出后、返回 q 以前增加独立的 Q1/Q2 残差，既不把新输入塞进原 85 维向量，也不改变 Belief 那一行。具体结构与字段角色见 `SEMANTIC_TAP_ADAPTER_PROPOSED_ZH.md`。

原 `joint_task.Owner.step` 才在 due boundary 读取内容，将成功的 observation_tick 写入 history，或将失败写入 broken。残差分支只能读取传入的当前 state；不得自行打开 pending 内容、调用 Oracle、使用教师 Q，或把候选 READ 的未来完成误当成已经存在的 pending completion。

## 6. 已有 native 能力的准确范围

| 实现 | 已保存源码能证明什么 | 仍缺少什么 |
|---|---|---|
| F64-Q147 `artifact_transaction.py` | 完整 196-head、Q147-only、B49 不变、owner generation 及返回位型检查；产生不可变 CommitPlan | `publish_atomic` 是注入的 operator capability；离线核心没有实际文件发布或 MCP owner tool，不能凭 caller SHA 自证生产发布 |
| 新 cohort3072 源 | 对既有 F32 tensor 的 shape、extent、原 words、父文件 SHA 做有界替换；总改词上限 3072 | 不能创建列或参数节点，不能改变 header/shape/长度；也不是 Q147 结构扩展接口。构建/资格的后续状态须单独引用正式回执 |
| HIA retained read | 已有 server-issued 结果身份可读取原返回／测量等证据 | 尚无已绑定的 semantic tap artifact → 实际 owner → 行为/NDU gate 原子发布接口；caller 自填模型 SHA 不能补足这一点 |

这套 Q147 任务源也不能直接当作 Pocket4 A[4,768] 的参数布局。两者是不同的模型／工件合同，需要分别绑定。

## 7. 后继成本与明确的暂停点

下一次如只做完整 tap 输入表，固定工作量可以是：177 次有界 world 解压/JSON 解析、10,740 次状态特征函数、53,700 个特征值；每世界 7 个公开 F64 源值共 1,239 次解释；每状态最多 6 条历史、6 项时钟求和，分别不超过 64,440 次。之后用保存的动作身份生成 signed incidence，不必重新算 A、rank 或任何 body/H。

完整十列至多有 244,160 个逻辑标量位置；无需写成大稠密表，可以保留每状态五个精确值和每条比较的整数 incidence。数学零列与 box 行无需进行特征乘法。未来运行仍须先冻结源码、实际输入访问位置、输出上限和独立资源预算；这里的操作数不是 CPU 时间实测，也没有为新运行伪造 runtime pins。

在挑选候选以前，需先确定真实 branch artifact 的数值语义、实际读取器和新参数预算。原 147 坐标的 RN32 reserve 没有自动包含残差项的量化／求和误差，原 196-head 半径也没有自动给新增槽位分配预算。V79 的 raw-tap H=I 下界只是一种特征坐标几何，不能冒称实际模型权重范数。

固定 main `2ab6b604e32ba201ef10403bf54b60d6e3ac7a96` 的 `root_aware_edit/evaluate.py` 已在 compare 中要求候选、基线和声明状态数完全等长，并在世界读取时验证完整 state count。该源本轮仅静读，blob `2b19012e42f8787312eb435ec956a97d037fa0b3`，SHA-256 `25eac8a1b313ab67bc67e40a6f6b73d0b5aa3a422405934aefd491d62f30828a`。后继完整质量比较必须保留这种长度闭合，不能用 zip 截短掩盖缺失状态；本轮没有重跑其 14 项测试或三臂模型实验。

本报告的各个原件、源码和新审计绑定见 `SOURCE_AND_ACCESS_BINDING.json`。Git 与 Library 发布由根节点统一管理。

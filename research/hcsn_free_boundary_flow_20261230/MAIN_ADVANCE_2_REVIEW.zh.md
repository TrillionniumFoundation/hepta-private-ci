# 第二次 main 前进差量审查

## 1. 结论与固定范围

**两端完整路径差量为 920 件新增文件、0 修改、0 删除、0 重命名；与本轮四个数值模块、研究目录及 workflow 的变更路径交集为空。** 新增研究中，16 件重建缓存诊断与本轮使用的是完全相同的输入；HIA 第五项精化义务仍为 UNKNOWN；selector 的四项净优势均为负。这些边界必须随整合一同保留。

本次只读固定以下端点，不追逐之后的活跃 main：

| 端点 | Commit | 根 tree |
|---|---|---|
| 旧 main | 0b827fdb5ea2a6873b87e044af68d26e912bcf76 | 652b357396b68d1964d8dcfe3c8bd61d492903d8 |
| 新 main | f3fcce7363a40f408711cab88a21170b9c1a1712 | 198ff190d54de6d6769fc6226f372ee2bdabbfd6 |

Git commit 对象分别绑定上述 tree；提交时间是 2026-12-30 03:40:39 和 04:16:10（America/New_York）。原 UTC 字符串保存在 manifest。没有远端写入，没有改本轮已有代码、README 或索引，没有模型前向、训练、HIA 调用或 solver 重跑。

**这是完整端点路径差量加专项内容审阅，不是所有新增源码逐行审计。** 内容范围共 35 件：28 件报告、短源码或差异的全文阅读，6 件结果/声明的结构化字段与身份核对，1 件 x64 源码的 decoder/执行器相关区段。逐件 Git blob、字节数和审阅方式见 MAIN_ADVANCE_2_MANIFEST.json。

原“全仓 35,233 项”的统计仍严格属于 8de88fd39f823b7707b6906dbe7892b8855b20dd 快照。本次没有重新枚举整个新仓库，也不把 920 或任何中间差量加到旧总数后冒称重新全量盘点。

## 2. 如何补齐被截断的清单

GitHub compare 给出 ahead=51、behind=0、merge base 等于旧端点，但文件数组恰为 300，too_large 为 null。直接树核查得到 920 件，说明该数组缺少 620 件；null 不等于完整。已核实返回的 300 件都属于完整新增集合。

本次用 17 个精确 tree GET 完成差量：

1. 两端根 tree 各 56 项，唯一改变的顶层条目是 research。其余顶层条目逐个比较 type、mode、SHA 一致。
2. 两端 research 各 173 项，只有 ndu_portfolio_continuation_20261229 和 wsp_checkpoint_bridge_20261229_c072 改变。
3. 对上述两棵及 ndu 下的 natural_inputs 继续比较非递归 tree。旧有叶文件均未变，最终只发现 7 棵全新子树。
4. 对 7 棵新增子树读取完整 recursive tree，全部 truncated=false；并枚举其所有 blob 和 tree。没有依赖不完整的 compare 文件数组。

这相当于比较 5 对改变的既有 tree 节点（包含根），再完整展开 7 棵新增子树。同 SHA 的旧子树由 Git 对象身份排除，无须重复下载其源码。

| 全新子目录 | 新增文件 | blob 逻辑字节 |
|---|---:|---:|
| natural_inputs/shared_capture_conditional_selector_v1 | 762 | 15,255,520 |
| wsp…/alter_ridge_reproduction | 35 | 237,745 |
| wsp…/ndu_box_machine_proof | 21 | 151,501 |
| wsp…/ndu_box_machine_proof_resource_v2 | 34 | 269,899 |
| wsp…/ndu_marginal_geometry | 20 | 165,818 |
| wsp…/ndu_reconstruction_convex_domain | 40 | 1,238,728 |
| wsp…/rust_terminal_52692353131 | 8 | 684,240 |
| **合计** | **920** | **18,003,451** |

上表字节是 Git 元数据中的 blob 逻辑长度，不是本次下载量、磁盘去重后占用或源码行数。另有 153 个新增 tree 条目，含 7 个新增子树根；无 gitlink 或 mode 变化。完整路径、状态、mode、类型、SHA 和 bytes 均在 manifest，不用缩略路径作为机器清单。

commit 图独立核对与 compare 一致：41 个 selector 归档提交、9 个新科学证据提交、1 个 merge，共 51 个。读取的 commit 图在旧端点与新端点具有同一更早祖先边界；没有把科学分支上已由旧 main 包含的 1166f699… 再计为新增。

## 3. 与本轮交付的交叉核查

以下路径与 920 件完整变更集合的交集均为空：

- tools/hcsn/resolvent_flow_20261230/
- tools/hcsn/theta_variable_projection_20261230/
- tools/hcsn/time_ordered_flow_20261230/
- tools/hcsn/wsp_speech_line_20261230/
- research/hcsn_free_boundary_flow_20261230/
- .github/workflows/

tools 的整棵 tree SHA 在两端都是 423c9cd5649aef8a096e004e445f3c61bb857018；.github 都是 78c8be57b84e391d5530d267f87b303db63dfe07。根 AGENTS.md 也未变，blob 为 faa57cc0db48123e1011f1eb47692cd3bbbcfc3a。本轮 research/hcsn_free_boundary_flow_20261230 在这两个 main 端点都尚不存在，而不是被远端修改后又恢复。

**合并范围结论仅是没有路径交叉。** 整合应以新 main 的完整 tree 为底，再加入本轮明确完整路径；不能用 compare 的前 300 件重造新 main。不存在路径冲突，并不自动表示新整合 ref 已通过 CI，或新的科学证据没有内容重叠。

## 4. 九个科学提交与 merge 的专项审阅

| 提交 | 新内容 | 本次核对的结论 |
|---|---|---|
| 1b7e50017b719b619f1f48d0729a2295efb66b22 | ALTER ridge 复演 | 一次公开小矩阵例子通过；没有真实 Hepta 模型编辑 |
| b939b5d778aad7511cdd1f804ee83664915ae0f1 | 精确缓存域算术、输入绑定 | 对存储 binary64 值逐点精确判断，作用域不是预算全域 |
| 472bd73445563bd2db08471e76cc521e8b2de563 | 16-cache 实际诊断 | 同一批已暴露开发缓存；与本轮逐件身份重合 |
| cbc48fc61f48af0b274c8f5c6bb1567b4f0ed00e | 八份终值面板的 NDU 边际几何 | 精确名义函数后处理；不测参数梯度或新训练 |
| a93e9d96599355d141eb4b32658f7062602c622e | checked NDU 乘法及绑定 | 固定 Core 的 u64→u128 乘法与溢出语义增补 |
| 60b50cb89150e56625cb9cf9f75ce6f8223156b8 | x64 乘法语义 | 仅新增固定 48 F7 E1；不扩大为通用 ISA 资格 |
| 879d57845c2c97574aae10435f9df68351bb0e0f | 有界 proof runner、原导入失败 | v1 实际 0 query，保留 FileNotFoundError |
| affbba509503cdb2adcedbdfb891a6e96b220d47 | resource loader 修复与实际 UNKNOWN | v2 前四义务通过，第五项未证成 |
| e15259a3a22a2963ff1a4d927758f84f38040bca | 原 Rust CI 两条路线归档 | 固定源码的两 job 成功，不消除其他 required 失败 |
| f3fcce7363a40f408711cab88a21170b9c1a1712 | #8880 merge | 整合上述科学证据与 selector 归档，不增加科学运行 |

### 4.1 ALTER：闭式响应保持问题的有限复演

[README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/alter_ridge_reproduction/README.md)、[原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/alter_ridge_reproduction/qualification/RESULT.json) 和实际 wrapper 一致：固定作者 commit 770e482888011db216801645a3971f4627831254，输入/输出/因子宽度 24/16/4、合成 new/guard 行数 40/200、41 个 strength 点；作者例子实际执行一次，重试零，p1/p2/ge/fam/ok 全真。dense 解差约 6.27e−13，广义路径最大差约 2.94e−10。wrapper 在运行作者例子前固定加载 SciPy 路径，未使用 fallback。

[移植推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/alter_ridge_reproduction/PORTABILITY_THEOREMS_ZH.md) 的结论与所审 ridge_path 源码相符：对给定已学响应 S=BA、PSD 二阶矩及正则 μ>0，严格凸二次目标的有效权重解为 $W_*=SC_n(C_n+sC_g+\mu I)^{-1}$，可固定 B、只修改 A 表示。唯一的是有效 W；不能无条件宣称 A 唯一或数学秩不变。广义度量的收缩也不意味着普通权重范数或未覆盖探针响应收缩。

该包不产生正确任务标签，不直接优化非线性重建或原 NDU 目标；没有模型前向、真实 checkpoint、机器人任务或 GPT 权重生成。它与本轮对真实 speech 末层进行 train-only 方向构造、原 NDU 线搜、两臂冻结及完整模型回放是不同证据，但本轮也不把 ridge 线性代数本身计为新发明。

### 4.2 精确缓存域与 16-cache 结果：必须去重

本次将新增 INPUTS.declared.json 与本轮 NDU_DECODER_DOMAIN_PROVENANCE.json 逐件对照。按 arm/split/modality 对齐后，**16/16 的 SHA-256、bytes、generation 全部相同**，合计 20,055,024 B；source freeze 同为 d2a7ff63d64b1184e15fad59d71b2a96d658e7f37b09f172960c6584fad18cee。身份比较结果完整记录在 manifest，未读取或外发原 tensor。

新增 [cache_math.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/ndu_reconstruction_convex_domain/cache_math.py) 对 binary64 的精确 dyadic 有理数直接算整数分子：

- sigmoid 括号为 $-3s^2+2(1+t)s-t$；
- tanh 括号为 $1-3v^2+2tv$。

充分盒域端点以 Fraction 和相邻 binary64 检查，语音仅统计有效 mask，饱和端点单列。这是对保存输出所代表精确实数的点态算术，不是恢复历史 preactivation 或整个浮点网络的曲率证明。

[实际 SUMMARY](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/ndu_reconstruction_convex_domain/SUMMARY.public.json) 显示：image 401,408 个有效配置坐标中，141,548 在统一充分盒内，18,712 个目标相关括号严格负；speech 1,483,292 个有效配置坐标全部在盒内且括号严格正，613,860 个 padding 配置坐标排除。全部 16 件的正/负数量和“样本含负坐标”数量，与本轮 NDU_DECODER_TARGET_CURVATURE_RESULT.json 逐件相同；本轮向外区间没有未决点，新包精确整数计算没有零括号。

**这是同批数据的重复诊断和算术交叉核对，不能相加为独立泛化证据。** 新 main 的原任务 1a2c5ee2aab-49c7-1ef68 与本轮后来的诊断执行分别保留；不能把一方运行次数或样本数移记为另一方，也不能把 512 个“模型配置×样本”当作 512 个独立输入。每模态仍只有 128 个不同 VAL/TEST 输入，且此前已经暴露。

图像统一充分盒失败不排除目标依赖更大的可行域；局部负 logit 标量曲率不直接确定共享参数 Hessian。语音保存输出通过，不证明 train 或整个编辑预算。上述限制在新增结果报告中保留正确。

**本轮后续真正不同的工作**是恢复 original_ndu CURRENT，冻结真实 train/val/test 的 H、Z、targets 和原图像 MSE，按固定 train 支持比较 ridge/GD，并把两臂新私有 checkpoint 做完整 B8 模型回放。这些不能倒写成先前 16-cache 诊断已经执行。两臂开发结果仍未胜过零输出基线，见本轮 WSP_SPEECH_BINDING_REVIEW.zh.md；路径不重叠不构成额外泛化验证。

### 4.3 八份 NDU 面板：价值边际与实际训练几何分开

[几何稿](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/ndu_marginal_geometry/NDU_MARGINAL_GEOMETRY_ZH.md)、audit_marginals.py 与 [数值范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/ndu_marginal_geometry/NUMERIC_SCOPE_ZH.md) 明确使用八份原 final 评价，每份 128 个终值，且仅作已有公开数据后处理。原结果记录 0 新模型、0 backward、0 root、0候选。

所审脚本用精确有理数和 2^−128 网格的整数平方根夹逼计算名义 $\beta=1/10$ 下的风险边际；它显式区分名义十进制参数与原 Torch 存储浮点及求和、非线性、有限根迭代的误差。不能将这些区间解释为原机器程序完整误差界。

实际更新先乘回隐式根 denominator，再按参数组范数归一化。共同正缩放只有在同一点、独立参数组、非零方向且两边不触及 10^−8 分母 floor 时才会从方向中消去。小边际系数变化并不证明参数方向接近；样本梯度抵消因子未测。稿件对同一 Y 的风险惩罚与不同训练臂质量差值也有正确区分。它可解释本轮原目标绑定和基线设计，不是已执行的闭式编辑实验。

### 4.4 HIA checked multiply、x64 与 loader：第五义务仍未闭合

[设计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_proof/DESIGN_ZH.md)、checked_mul_core.py 及 [语义差异](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_proof/SEMANTIC_EXTENSION.diff) 限定唯一 canonical Core：五个 u64 参数、37 操作、12 次 checked 乘法。128 位零扩展完整容纳两个 u64 的无符号乘积；低 64 位为结果，高半部非零进入 abort。此处核对的是普通数值组件的功能正确性模型。

x64 对应区段只接纳 48 F7 E1，即以旧 RAX、RCX 计算 RDX:RAX；CF 由高半部非零决定，未定义 ZF 用新任意布尔值保守表示，后续 TEST 再重设。没有把两操作数有符号 IMUL 当作同一语义，也没有扩大到其他 MUL 编码或完整 ISA。

[v1 原失败](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_proof/RESULT_SCOPE_ZH.md) 是 loader 缺 get_resource_reader 导致 Can't open orphan path：0 solver 库打开、0 query、0 被审 ABI 调用。v2 [唯一 loader 差异](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_proof_resource_v2/RESOURCE_READER_ONLY.diff) 保存已绑定 package path 并提供 FileReader；树身份确认 checked_mul_core.py、checked_mul_x64.py、run_proof.py、validate_ndu.py 四文件在 v1/v2 完全同 blob。

但 loader 修复不等于精化成功。本次直接读取 [VALIDATION.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_proof_resource_v2/qualification/VALIDATION.json)，五项原义务为：

| 义务 | 实际结果 |
|---|---|
| 调用者合同非空 | SAT，达到期望 |
| 机器内存边界 | UNSAT，达到期望 |
| SysV 栈对齐与保留状态 | UNSAT，达到期望 |
| 所有输入到达模型终态 | UNSAT，达到期望；终态含 abort |
| Core→最终映像返回、abort、调用者字节一致 | **UNKNOWN，out of memory** |

VALIDATION 的 ok=false、complete=false、claims 为空。第五项耗时约 3.017 秒、剩余 timeout 59,289 ms；这不是已记录的超时或 SAT 反例，也没有 cgroup OOM kill 实测。原 9,380 次有限 ABI 资格仍是另一层证据。**本轮整合不得把第五项标为 PASS，或宣称固定组件全输入精化、整个 HIA、模型编辑质量已全部证成。**

### 4.5 原 Rust CI：固定 source 与 prospective merge 均通过，另一路失败保留

[归档结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/rust_terminal_52692353131/RESULT.json) 与 [范围说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/rust_terminal_52692353131/README_ZH.md) 记录 hepta-runtime run 52692353131 的两个不同 job：source 0d1ca654… 和 prospective merge d6ffec1b… 均成功，各自 all-features 为 3019 passed/46 skipped，no-default-features 为 2974 passed/34 skipped。相同数量不应替代不同源码的身份绑定。

本次读取了 RESULT 与范围说明，核对其 Git blob；没有重新解压下载两份完整 gzip 日志，未重跑这些测试。该归档同时保留另一 required workflow 52692353121 的 native 60 分钟 deadline 失败与聚合失败。归档时 PR762 尚未合并；这属于该原观察时点，不是本次查询了它的最新状态。Rust 两条路线成功不能替其他 workflow、之后修订或本轮整合 ref 赋予成功状态。

## 5. Selector 762 件归档概况

[selector README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_conditional_selector_v1/README_ZH.md)、[PUBLICATION_SCOPE](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_conditional_selector_v1/PUBLICATION_SCOPE_V1.json) 与 [原数值经济观察](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_conditional_selector_v1/reviews/root_actual/ACTUAL_NUMERICAL_ECONOMIC_OBSERVATION_V1.json) 一致：一次原运行，有限目录功能、数值、费用、拒绝、恢复与留存资格通过；四个请求的估计净优势和事后净优势全负，最强已列参考均为 known_image_copy_and_video。

762 件是整个新增归档目录的文件数；其中 actual/ 的 678 件公开副本与 94 件冻结科学源是该包定义的子集，不能混用。归档也保存源修订、失败准备历史、运输元数据、原结果和独审；41 个提交不等于 41 次新实验。

原包报告 4 个支持请求、24 条完整执行记录、162 neural calls、41,354,752 密集 MAC、7,980 计量事件和 0 训练更新；本次只是读取归档，没有增加这些次数。完整系统成本包括对照、恢复与资格路径，不应被每条所选计划的 10 次 neural call 取代。

同一 capture 仅绑定图像/视频共同来源，不是全模态共同语义资格。真实全过去条件误差界、独立统计置信度和普适最优性仍未建立。在线 full_setup_ndu_value 的 null、收费故障未知已完成工作量及负经济结果都保留，不能补成零或将功能通过改写为净收益改善。

## 6. 整合结论与交付

可以保留新 main 完整 tree，并加入本轮完整路径，消除 compare 截断造成漏文件的风险。此次内容审阅要求同步保留四条事实：**同批 16-cache 诊断去重、HIA 第五 UNKNOWN、selector 四项负净优势、Rust 其他 required 原失败**。新增材料不推翻本轮数值模块和真实末层回放的既有事实，也不自动证明端到端训练、全模态质量、Transformer 优势或所有 blocker 已闭合。

本任务仅新增：

- MAIN_ADVANCE_2_MANIFEST.json：完整 920 件叶路径、153 个新增 tree、5 对改变的既有 tree、17 个树读取覆盖、51 个提交、35 件内容审阅身份及逐件缓存去重核对。
- MAIN_ADVANCE_2_REVIEW.zh.md：本报告。

manifest 为 393,966 bytes，低于单件 512,000 字节限制，故不另建 gzip 清单。没有保存新增源码副本或原 tensor。最终 SHA 由交付后文件字节计算，另向整合负责人报告；本报告不包含自身 SHA。

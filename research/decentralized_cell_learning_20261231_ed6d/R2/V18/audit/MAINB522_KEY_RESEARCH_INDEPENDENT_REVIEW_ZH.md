# Hepta 65034801 → b522：新增研究与执行边界独立审阅

## 结论与固定来源

本轮补齐了固定 `b522bef4f0ada9ef69d2dd1d93fc8b44388cc7fc` 的完整路径/树身份和相对 `65034801a8272cc693b9fe8046a85ed397252dda` 的全部源码差异。以下语义审阅集中于事件合流、异构 Cell 组织、Gaussian/Gamma、已知模型下的跨 Cell 控制及 HIA 实际记录。所读数学在明确条件内没有发现需要先修的公式错误；存在必须在总报告中保留的执行与来源限制。

真正的新增进展是：有条件的信息合流与稳定性界、五种内核的类型化组织候选、Gaussian 更新的实际 HIA 数值路径、固定模型的多 Cell 控制有限验证，以及排除不合法隐藏参数 Gibbs 捷径的反例。它们没有证明一般网络权重编辑替代 BP、真实多用户闭环净收益、完整 foundation model 或无限递归自改进。

本轮没有导入项目或模型源码，没有执行求解器、参考算法、模型、编译或项目测试，也没有修改 Git ref。只运行了目录/归档读取、内容哈希、已保存布尔记录计数与树对象重建。下文的科学次数与成本均来自作者已保存的原运行。

## 1. 完整身份与实际审阅范围

| 项目 | 本轮实核 |
|---|---:|
| b522 根树 | `098685a02a38a36cfa90196d225ed3c22c50c9e5` |
| 完整树条目 | 63,106 |
| blobs | 54,112 |
| 含根的树路径 / unique trees | 8,995 / 7,295 |
| 新取树对象 / 旧树路径重验 | 86 / 8,934 |
| 缺树 / 重复路径 / 树哈希错配 | 0 / 0 / 0 |
| 相对 650 的 blob 差异 | 405 新增 + 27 修改 + 0 删除 = 432 |
| 完整取得并验长、Git、SHA256 的源码原件 | 432 后像 + 27 前像 = 459，15,882,179 B |
| codex-rs 差异 | 17 路径，其中 14 个 .rs、1 个 BUILD、2 个 JSON |
| 所有 .rs 差异 | 24 = codex 14 + research 10 |
| 本代理全文语义阅读 | 44 件、260,960 B，完整路径/身份见 READSET.json |

完整保全不等于逐行语义审计。根代理另负责 17 件 codex 源码；本报告不借用根代理尚未交付的结论。另两个 scripts 文件只读了完整差分及相关来源记录；446 成员 scientific archive 全部做了字节验证和保存记录计数，不把这当作对 56,989 个断言的独立数值复算。

完整原件 ZIP：`Hepta_Main650_to_B522_Complete_Delta_Originals.zip`，13,043,489 B，474 members，SHA256 `828b57c203a7b992116a6d5cd84e93f1a61a5d3fa39a5cdd5f970001846175ea`。元数据 gzip 包 Git blob `63dd3ad625efd36cebfab4b9c56df76d36bd8160`，231,954 B，SHA256 `6ed8a3dc7067489fd32a1fca6162048f7fbf13aa2252720a7c0fae19872bb73e`。591,726 B 原始 API JSON 保留，但不作为超过 512,000 B 门槛的直接 tree 文件提交。

## 2. 事件合流：信息合同成立，行为和生产闭环不随之成立

完整阅读 `research/cell_event_confluence_20270101` 的主理论、projective addendum、敏感度反例、两份结果和实际 HIA 小核。

主命题正确依赖固定先验、同一转移/动作历史、完整且真实的条件观测模型。以不可变 observation origin 去重，相同 key 的矛盾载荷必须拒绝；clone 不创造新观测。同一最终事件集合经 canonical replay 得到同一后验，并不保证不同到达次序下已经发出的动作相同，也不证明 owner exactly-once 或数据库恢复语义。晚到证据一般要求历史或充分统计量，不能仅凭末端 posterior 重建。

对缺失似然 `m ≤ L ≤ M`，TV 上界 `(sqrt(M)-sqrt(m))/(sqrt(M)+sqrt(m))` 及二点紧例成立。后续相同似然保持 Hilbert 距离，正转移可收缩该距离；这不等于 TV 对全部滤波更新收缩。保存的正时间 1 微秒反例确为 TV 从 1/8 增至约 0.1999996133，增益约 1.5999969067。

projective 附录证明的是固定 Taylor32/缩放平方/截止规则的精确实数解释，并列出了很小的公共严格收缩余量；不能把这一条件证明当作 binary64 舍入、任意时间域或完整分布式系统的共同收缩资格。

作者保存的有限控制有 180 种顺序、1080 个前缀 oracle 比较、360 次重复 NOOP、6 个合并顺序、165 个 TV 检查和 64 个延迟模式。HIA 小核在 `1≤m≤M≤4095, 0≤d≤2^24` 下比较 `m(Q+d)^2 ≥ M(Q-d)^2`；最大正中间量为 `2^62−2^50`，源码范围拒绝仍存在。实际 408 cases 被同一个 artifact 的 baseline/candidate 各调用一次，共 816 native calls，输出相同。保存的两段 FFI 时间约 0.734/0.767 ms，不能写成编辑带来速度提升。

来源：主理论 blob `b9ad3dd5820843fbeee83335921a074c5f604597`；实际 HIA 源 `cc7b8e5cc4338f53bbd9b23a658297ab8ba97784`；结果 `e18635aa0feb460ccd466fb88defd82fddf3827f`、`b37ec0e741f96588b2fc9675054f84ad46f321f7`。本轮未独立重做 ISA/Z3 证明或作者调用。

## 3. 五内核组织层：确有候选接线，仍是 source-only

`mixed_kernel_r1/source/cell_mixed.rs` 全文确认 Sparse、Temporal、TemporalV2、Program、PhaseBelief 五个变体。转换保留 definition 身份、runtime、候选表及资源参数；frontier/step 从 checkpoint 变体提取后委派原内核，变体不符拒绝；digest/sequence/encoded-size 委派原具体状态。内存 discriminant 由已绑定 partition table 恢复，不能被解释为可在原 partition 热切换内核。

条件组合引理和源码相符。它需要底层内核、journal、scope/witness/fence、重放顺序和读回合同成立。目录明确原编译/Clippy/crate tests 尚未完成，新增测试源码不能写成已执行的组织资格。五种内核、七个功能族、十一种角色是不同分类，不能混成一个已运行的“七内核”指标。

全文来源：引理 `ad8bc6b35e69b416967e12ababdf79158d2d75ec`、README `834442fa54a5ab594a2853f2b4cb259e2bb50b6d`、候选源 `2ea607e51b03818713ec5869bcaca66268f0fc4e`。其余七个 Rust 夹具仅完整保全，未逐行重审或执行。

## 4. Gaussian 与 Gamma：区分原生数值执行、入口重放和理论扩展

### Gaussian pairwise R2

作者先保留 R1 类型指令拒绝，再对 R2 做编译资格。compiler-only 原包有 21 成员，本轮独立检查 ZIP CRC，并核对 CLOSED.json 的全部 12 个产物哈希，包括 Core、object、ELF 和 machine text。保存的编译流程为 assemble 6/6、verifier 12/12、emit 2/2、compile 1/1；该阶段 VM/native 调用仍是 0。

后续 native R2 原记录确有 793 native calls：780 个正调用（12 seeds + 768 steps）、11 个 Core 语义拒绝、2 个 ABI extent/alias 拒绝。VM 是 23 calls（12 正 + 11 负），不能称全部 768 steps 均由 VM 重做。原结果针对 3 个已声明 prior、6 个已冻结规则、12 条 64-step 轨迹及固定网格；它不是任意 prior/任意规模的整体正确性定理。保存的 max host-mass 差约 5.55e-17，累计相对误差约 1.26e-15，应保持原误差口径。

重要原件缺口：b522 的 `RAW_CUSTODY_R2.json` 明确完整 `NATIVE_VM_R2_RAW.zip` 为 29,269,170 B、2395 members，SHA256 `b3390f57c3a75e2c1377e45704b62b9476ae5dc332bbf5c4830ac58fd2979fc2`；同时 `local_full_copy=false`、`private_library_upload_confirmed=false`。本轮取得的是仓内 small receipts 与 compiler archive，没有恢复这份仓外 29 MB 原包。报告可陈述作者保留的运行结果，不能称本轮完整取回该 native 全部原件。

### Gamma 默认入口与自适应推导

Gamma default-entry R1 的保存原终态为 exit0、wall 6.6036 s：原确定性六轨迹面板重执行一次，208 records、12 NPY 成员逐字相等、9 gates、6708 个 Fraction 坐标比较。它是同源入口重放，未增加随机数据、native/HIA 调用或 owner 采用资格。原其他 cloud UNKNOWN 保留。

新的 adaptive sampling/finite control V3 条件推导正确区分：

- 动作/采样间隔在完整过去与独立策略随机性下可预见；动作不可偷偷改变原环境核。
- 对固定实现的观测/删失模型，策略因子在条件后验中消去；保存的去策略化 evidence 不是完整自适应实验的联合概率。
- realized design 下的尾界不能替换成对随机 T 的未条件化平均界。
- 有限 NDU 的逆、残差、TV 传播及 greedy 性能界要求固定有界目标和共同模型；继续在线改策略或模型不能沿用一次 root greedy 界。
- 原均值—方差目标的单调性还依赖 `beta*M≤1`；entropic CE 是另一明确目标，不能自动等同原 NDU。

本轮所读这些 Gamma 自适应材料仍是理论与 API 边界，不是新真实 adaptive policy/online-edit/owner 验收。

来源：Gaussian 编译/原生报告 `32b1cd0bf0d27b24f9cff99cffc8dfcbc47a05e5`、`a669542d87a1c501b45332f8bdcb500521660314`；Gamma 默认入口报告 `705e0be3ebd5e0c947134f70536b3fbdb4b1ec7b`；自适应理论 `f4d7141af72b32402505db631cb5b72b092f4c9e`、`174407b039cdcf873c81af800fe31c6f6dd6e356`。

## 5. 已知模型的跨 Cell 控制：有真实新 core 对照，适用域仍有限

coupled-control 的已知参考动力学、正 refractory time、完整活动/年龄/计数历史与固定有限代价下，计数势的增量 telescoping、有限配分函数、`u*=2D∂x log Psi`、条件 Doob 转移和混合敏感度公式在所列条件内成立。HJB/FBSDE 需要匹配噪声—控制与真实可达性；这不是任意部分观察神经网络的参数全局最优公式。完整产品复杂度随各单元可达计数数目相乘，也不能忽略控制器自身费用。

exact-cost 修复确实针对 `J=2^53−1, n=63, kappa=-567453553048682432` 时精确 `63*J+kappa=1` 却被先舍入的浮点乘法算成 0 的取消现象：以输入 binary64 的精确有理值算代价再进入浮点接口。它没有把物理 CDF/指数求值全部变成精确有理算术。

### 精确物理余时：当前 b522 源的独立资格

完整阅读了 exact_elapsed 的报告、来源、原/新 RESULT、6551 B 差分及两份完整候选源码；两源与 b522 当前后像逐字相同。实现保存精确 E 和 h，在每层先算 E−n*h−z，再仅转换一次 binary64。层数/预算也从精确 E/h 得到；before/equal 的年龄语义、不可表示年龄拒绝和原密度/范围保护保持。这解决了先相减再舍入吞掉严格正窗口的问题，没有把全部特殊函数变成精确计算。

初始反例真实窗口为 5*2^-54、旧值为 4*2^-54；第二事件 E=1+2^-53 即便 E 的 F64 为 1，减去一个不应期后仍须保留 2^-53。保存的首达尾从旧 0.4795001222 修到约 0.5270892569；第二尾从 0 修到约 0.3173105079。完整质量和控制读出同时受影响，不只是时间 helper 的形式改写。

本轮按原 MEMBERS.jsonl 核了 47 成员全部字节，核 153 条旧记录和 966 条新记录的连续序号；只计数原已保存记录，没有重求任何积分或数值。旧过程 11 entered/11 returned、35 个流程检查全部 true，另 85 个原数值差中 69 个超过新门限，故其 PASS 是成功复现缺陷。新过程为 16 配置、34 entered、30 returned、4 指定拒绝，820 项 true，分类为 526 numerical、74 rounding、14 conservation、6 compatibility、4 reference convergence、196 structure。

新运行 wall 13.216184879 s、CPU 14.38877152 s；旧过程 wall 9.530620281 s，参考与记录工作不同，不能比较为新内核更慢或更快。新最大规定尺度误差约 1.0648336981e-15、门限 3e-12；最坏 age density 绝对差约 4.63，不能写成绝对误差 1e-15。参考只到两层、16 配置；此门不提供任意层数/参数的向外误差界。

当前两源 SHA256 为 `8cb1147c18e9562ee0926792226d8d9431e9d97091b32af4bdda6809f5544888` 和 `241a63496ae962724be3568aacfdb91ad10b4e9782b610c2f9ea3157e13b7abb`。下面 56,989 项 Colab 运行用的是旧的 `4bdadaf7d96d28bd394470d679a4b672bd54994e881fd859e913ae1baa0513d8` 和 `a3d967fb331c975a9a8f38d8eec6db12da9c5839d4410bcdcd2f88484c8e3594`，已从 archive 四个面板逐件核实。**不能把旧四面板成绩转给 b522 当前核心。** 旧 341/726/3265、Scheduled 299、rate-edit、FixedQuadrature、HIA、Rust 与业务 owner 也不继承该 820 项资格。

### 保存的 common-core Colab 四面板

旧 local v3、随后 common-core Colab 和上述最新精确时长修复的身份分别保存。当前 Colab 原包 `science_bundle.tar.gz` 的 446 成员全部按 ARCHIVE_MANIFEST 长度/SHA256 实核一致。本轮仅重新读取已保存结果，检查四份结果中全部布尔记录与计数一致：

| 原面板 | 保存的检查记录 / 全 true | entered calls | 原 wall s | 原 CPU s |
|---|---:|---:|---:|---:|
| single_cell | 3265 / 3265 | 92 | 2.124724 | 2.290730 |
| rate | 753 / 753 | 67 | 2.786310 | 3.007792 |
| coupled | 3216 / 3216 | 51 | 9.168697 | 9.162877 |
| tree | 49755 / 49755 | 75 | 22.103803 | 21.892139 |
| 合计 | 56989 / 56989 | 285 | 不以各行和代替全局 wall | 见各面板 |

原 receipt 记录一次科学 dispatch、四个原 qualifier child invocation、无自动 retry、四进程 reaped；global science wall 37.950648656 s，包含打包 wrapper wall 38.762898783 s。archive SHA256 `be41893978aace1df60c1896cf289a0563e0dbff09edd31fc6c5b0e3294328a9`，1,177,071 B；其中完整 tree RESULT 为 9,088,181 B，只在 archive 内，已按原 result hash 核对。

这些是作者这一次 common-core 有限面板实测。本轮原件计数没有重新求系数、参考值或控制策略，不能作为新的 56,989 次科学验证。实际小规模案例通过，不提供整个声明最大容量或所有多 Cell 场景的 uniform 资格，也没有 owner/支付/真实多用户收益验证。

## 6. 不完全观察的反例是必要边界，不是否定所有直接编辑

`partial_observation_20270101/THEORY_ZH.md` 的固定环境参数 Theta 要求合法路径密度逐 Theta 满足 `E[Z|Theta]=1`。全混合 Gibbs 密度一般重加权参数先验；即便条件配分函数相同，也可能依赖未观察到的隐藏模式而不属于原可实施策略。

两漂移过滤器中 posterior 与物理状态受同一 innovation 噪声驱动，HJB 的交叉项和 posterior 平方项不可省略。原控制只进入物理坐标，不能仅凭换坐标普遍恢复噪声—控制匹配。有限动作 Gibbs 仅解明确加入 KL 动作惩罚的有限优化问题。

该论证已由本代理及另一代理独立全文静审，无必须先修的公式错误。独立报告 blob `4f3abb0c6ce18c70a1d6d7b8992f3ff278a616f5`，3669 B，SHA256 `adf1968ae4f29b2d2668e6019b9124c557bf00fcd060c58227283c97dd880337`。Theta 是不可控环境参数，不是可读可编辑的已知 Cell 权重；因此不能将反例写成“直接权重编辑普遍不可能”。

## 7. 必须保留的失败与来源限定

1. **HIA serial renderer 只完成 context worker。** 原 worker exit0 后，客户端把 null structuredContent 当作有效对象，读取 job_id 失败；科学窗口关闭。新增 candidate/verify/emit/evaluate/VM/native/postcheck/adopt 全部 0。旧 prepare 的 12 oracle/4 artifacts 不属于本次成功。完整函数/执行成本也没有闭合。
2. **real-bank thin caller 是真实失败前缀。** 四模型材料加载返回、一次预声明编辑后，在首个 adapter forward 前被 `UNDECLARED_NEW_OR_REMOVED_MODULE` 拒绝；adapter forward=0、owner transaction=0。记录没有保存足以定位新增/删除模块名的差异，不可猜。121 计量入口、20,470,936/100,000,000 逻辑 units 不能换算成 FLOPs/钱，失败费用不退款。
3. **新的 scripts 差分没有更改 scanner 判定算法。** checker 只更新固定 ledger digest，ledger 刷新同一 URL 诊断的 blob/147→472 行并添加复核 metadata。本轮只审差分，没有再运行 scanner。但 metadata 再次把旧 targeted scan 输入记成 12,620 B 的 `19fca...`；此前原扫描实际使用 12,621 B、额外一个末尾 LF 的副本 `1f243753ee9e3ed8f79af447d2391e1d2f8b1a71`。此来源区别必须继续附注，不能称旧扫描逐字使用原 blob。该 LF 不移动第147行、不改变 URL/token/diagnostic digest；不能据此反向否定或扩宽该单一 URL 拼写例外。本轮未修改原 metadata 或重跑。
4. **未知任务不被新结果覆盖。** 原 UNKNOWN cloud/transport 状态、原失败日志和旧源码资格仍各自绑定。固定 b522 之后的 main、正在准备的最后 HIA current-binding 后像、其他 PR 的 CI 都不在本报告的实际通过范围。

## 8. 对“直接编辑替代 BP”目标的可用结论

可继续落实的接口是：固定版本/模型/可见信息集合，显式选择可控量，给出可行域、数值误差和实际费用；已知有限模型中可用直接线性/配分函数/有限控制算子，简单整数预算可以落到 HIA。事件去重、恢复和类型化组织解决采用时的工程前提。

仍缺的是：将实际观测数据可靠地转成可识别转移/偏好，保证部分观察下策略可执行，验证模型变更后原策略/误差域仍有效，并在独立前瞻任务上测净收益与完整运行成本。构造后验、把异构 Cell 放进同一 enum、通过同 artifact 的 baseline/candidate、或重放旧面板，都不会自动补齐这些缺口。

本报告及 READSET 保留这些界限。所有作者运行数字归原件，不记成本轮新实验。

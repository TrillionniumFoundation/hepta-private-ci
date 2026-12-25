# 固定六个 ray 物理端点：来源、子级与父级窄独审

## 结论与实际范围

本次限定源码审阅未发现确定阻断。结论覆盖 admission_v1、core_v1、parent_v1 的 28 件冻结业务文本，以及 10 件必要原依赖；不包含尚未交付的最终资格、装配、完整运行库入口或未来物理结果。没有执行候选 import、AST、NPZ/数组解码、模型、AD、LP、SMT、H 或 Git ref 操作。

38 件共 235487 B 已首末完整读取，字节和 SHA256 相同。新包 28 件为 181896 B；3 份源清单逐项吻合。十个实际修改目标的三个 patch 共 48 hunks，+151/−135，纯文本正反重建相同；反构父文逐件匹配原 external155 的完整冻结 pin。三件 external 子核另从固定 blob 全文读取并核等；没有重扫旧 155 件。

本报告使用 Git 不可变 blob 保存。逻辑目标目录为 /home/qian-qi/.cache/ndu-e96-ray-fixed-endpoint-independent-review-282018167c22-v1/core_admission_parent_v1；未声明该目录已在 ROG 物化。完整读取清单和机械差分结果见 READ_IDENTITIES.json。

## 1. 六点身份与原训练域

每个 profile 独立固定 (7103,0)、(8207,0)、(9301,0)，两个 profile 为 old 与 sharp_quarter。没有在这两者之间选择、形成新方向或执行新的字值搜索。

两份原 ray H_STATUS/ROOT_DISPATCH 保持原文本，分别绑定 1a2abbb50ee-d253-2380a 和 1a2abbb85d9-d253-23810。已核具体 job/digest/profile 与已保存终态字段、完整日志计数相接；没有重派 H，未把请求包经 JS Number 重编码。这里只消费原 ray 的已闭合身份，绝非新物理结果。

Inputs 核原 ray MANIFEST/RESULT、对应 source manifest、输入首末、24 forms/checks 完成、原数学结果仍声明 physical 未评。每个 seed 的 k0 form/check 原件 pin、原 ORIGINAL_WORDS、STEP600 与结果中的相同条目相接。旧 FIXED_MODEL_PAIRS 只提供 baseline 的 21 角色；旧 k4/k6/k4 候选没有被复用为本轮候选。

form.slot.reference_slot 原样传下去：原 schema、96 个实际存储位移、原 2048 行复核标志、同一 512 IDs、eta=5、epsilon=1/512、p 与 p/4 均保留。两组 original/proposed bias 的 canonical 字节和 SHA 接到完整 21-role identity，其余 19 角色不变。子级随后实际加载原 STEP600 并对照该完整 identity；不存在只凭两段 bias 声称整个模型来源相同的替代门。

原训练 archive 固定为 101091 B / 1acfc1baaf0c969c411521ea559f0c4526ea7c4b30f273c40efb4dbaec986c47。固定四成员 x.npy、target.npy、label.npy、id.npy 的 inventory、dtype、shape、extent、ZIP CRC/EOF 读门均显式。

98304 个有限 f32 值逐值精确扩大到 f64，并 roundtrip 核原四字节（含负零）；两整数数组原字节保留。原 payload 为 401408 B，扩大后为 794624 B。header 四次、widen 98304 次、逐行 512 次均有 attempted/returned 记录。范围、mask 和 512 唯一 ID 的检查与原训练定义一致，没有新归一化或教师泄漏；不额外假定观测必等于 target 乘 mask。

成功每侧 19 个原文件首末共 38 次读；由冻结 pin 求和 old 为 9136540 B，sharp_quarter 为 9156790 B，均低于原 64 MiB/64 次门。1 NPZ、4 NPY、2 MiB 解压帽未扩大。九次实际模型 NPZ 读及 source/runtime 扫描另计。

## 2. 子级原五门与同权重四门

ray_endpoint_pass 相对原 external_endpoint_pass 只有 StagedAcceptance 导入改回原 robust_staged_root；其余 512 配对行、320 叶、q+、独立 law、cheap→可选 CE、保存与费用逐字相同。每个 baseline 都经过本次 endpoint_row.attempt，没有旧 origin 或 hit；每点先执行原十 witness 并在首行与全部端点对照。

原五门使用既有 e96_staged_decision.assess：

- mean quality 不下降；
- mean pixel error 不增加；
- mean path MAC 不增加；
- 原均匀 root CE 的保存增益下端严格正；
- 同训练域、同实际 96 字位移的保存 root prediction p/4 Armijo 门。

p>0 和 p/4 由原 read_record/Work 独立读取与登记，不重新计算模型梯度，不将 nominal PSD 的标志代替实际 CE。原均值 cheap 拒绝时，CE、root 和 Armijo 保持 not_evaluated/None。

新四门仍由原 robust_staged_root 和 robust_decision 处理同 512 行的 (511/512)uniform+(1/512)simplex；不是 TV 球，不引入 per-context Armijo。负 quality 差、pixel 差与 MAC 差逐行精确累计；root 用两端同一权重的 moment 比值，不能换成两个分别最坏 CE 的差。

九门合取保留 False、True、None 三种值：原五门真且四门全真才接受；原五门真而 root 外包未决为 robust_unresolved；cheap 拒绝不会补造 CE。三个点的技术执行与指标接受分开，一个完整的负结果不跳过后两个固定点，真正异常立即停止后继并保留未运行。

## 3. 父端独立复核

父端独立执行 Inputs，核同训练数组、同原 words、同 k0 form/check、完整 21-role binding，并对照 child 的非时间读取账本。其输入首末没有依赖 child 的布尔值替代读回。

ray_saved_rows 从完整 TRACE、ARRAYS、可选 CE_TRACE 重折 512 行、负项与均值；原五门末段从 e96_saved_rows 复制的 3031 B 逐字相同（SHA256 7ed23072c9ef80d7b0d58a6d1527639886fcb490612828fe7ff35711941111e5）。父级 e96_saved_reference 独立读取同一 p>0/p4，比较子级 reference_reads 的非时间字段；额外观察保存在 PARENT_ROBUST_RESULT，不混进 forward MAC。

原 robust_saved_rows 从每个已独立核验的 TRACE 收集 cheap 值，从对应 CE_TRACE 收集 moment，两种序列都要求完整原输入顺序。每 trial 的 512 行及可选 512 moment 重折后，与 child 的 certificate、ROBUST_DECISION、before/after 算术账逐项相同。其 3072 次额外 Fraction 解析/trial 另有 attempted/returned；三点合计 9216 次，并非零成本。

父端保留完整库存与 37 个选中 NPY 成员/卷、baseline 26 个物理数组的逐行 SHA、双端全 count/reward payload 和整数 MAC 恒等式。完整双端 law 与保存 CE payload 相接；parent 不执行模型或新的 exp/log。原完整 roles/copy checker 未替换。

成功 child 库存为 133+16c，c 为实际 CE 已评的点数，最大 181；比外部父源只新增每点一件 ROBUST_DECISION。parent 九附件、outer 六件合计最多 196。完整 trace 为 51+16c 个，记录 1566+512c 行。数量与源码集合逐项相等，不凭成功布尔忽略未知文件。

## 4. 真实工作与失败边界

每 profile 计划上限为 3102 次 forward、1179894 次 dense、1986174720 forward MAC、12414 次参数 copy、48 个数组卷。它们是完整成功路径的计划，不能替代未来 observed_work。当前 reverse=0；9216 明确是原两个参考阶段的历史次数。

父级 SavedWork 核 endpoint/witness、q+ nodes、整数 MAC、实际 reward exp key、可选 CE 2050 次/trial 与新 robust 算术；失败部分仍按已尝试/已返回记录。三点都 fresh，baseline 1536 行、origin/hit 都为 0，不能把物理工作记作缓存命中。

两 bias 赋值沿原 E96BiasEdit；MODEL_ROLES 在成功计数门之前保存，partial/poison/恢复失败不抹去 copy 事件。完整成功每点 2069 次 role assignment、每次两参数 copy。model/observer/grad/输入首末恢复与输出 close 失败仍使本轮失败。

父 close_preserving、原 primary、独立 cleanup 错误、部分 robust/reference 观察均保留。数组/trace EOF、读回 SHA、完整最终 child inventory 和保存字节计数仍核；没有新增成功 meta 覆盖失败的通道。

时间和资源声明沿原每 profile child2400/owner2640/final2990/H3000 秒、2 GiB/CPU200、4 GiB 输出等帽。本次只核新源码与旧门接线；最终 SOURCE_FREEZE、实际 venv、请求解释器、publication、有限资格、outer H 与全部文件落地仍须在后继完整装配中独立闭合。

## 5. 未被本审证明的事项

本审没有把 ray 的 reference+nominal PSD 合格转为真实九门通过，没有把 old/sharp 结果作 profile 选择，没有认证任何未知 delta/futureB，也没有把训练域接受扩展到外部 USPS 或全网络总体目标。

本批标明 execution_ready=false 与真实范围一致。新格式/准入分支尚需作者后继已冻结资格与 Root 实际执行；原历史资格不自动覆盖这里的新接线。未发现确定阻断不等于该物理实验已成功，也不等于对所有外部输入的可行性证明。

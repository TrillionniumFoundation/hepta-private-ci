# Q4 十二候选保存消费者 43ac97：独立全文源码审阅

## 结论及身份

**HOLD_SOURCE_REVISION_REQUIRED；唯一确定必修项为 CE-L01：父目录隔离门晚于输出创建。** 本结论是源码失败路径的发现，不是一次实际运行失败，也不否定已准入的 Q4/Q128 父算术。未运行消费者、父验证器、模型、平方根构造、H 或 Git。

唯一 MF：4,898 B / 43ac97d94946ce4e23641598f93428764ceb4c4760e7c714317c06a3939e93ab。源码实际在 /workspace/library-files/hepta_private_ci_29c21622_work/ndu_theory/q4_candidate_enclosure_improvement_v1/source。最初给出的 restored/ndu_theory 路径本次不存在，失败原件保留，没有凭摘要重造。

SOURCE_ORIGINALS.zip 为 101,099 B / 8bbb64d0a1a6385b2fa06aade9e442bd10e0020fd7827d85917b086853006cd6，34 成员；完整交付 ZIP 为 288,109 B / 303b81c22483310a8212855022e2ac8b09796001369aec12b4f3a3cd4a4a990e，53 成员。两 ZIP 已独立全文读取，逐成员原字/MF/CRC/物理 EOF 核同。它们不是新消费者实际输出。

## 1. 完整读本与验证方法

七份活动源码全文共 65,141 B：

| 文件 | 字节 | SHA256 |
| --- | ---: | --- |
| RUN_CANDIDATE_RECORD.py | 4794 | 712502fdafd17c680037d993f983526518b90184911037766288e80cc34aa97b |
| ce_bounds.py | 11547 | e501c895f0a29c0cb76085cfa099d9a9fe0be47f250f1ede508af7ca32efe28e |
| ce_exact.py | 3742 | 85894c9892864561b66fb1b445ff1432755d1f6455d464a0725dfbaa0c826f00 |
| ce_extract.py | 10649 | 7b84e5b3d5f384e3e413c6fd4b04e49563340a6e2066ae2b45946e6607a6f5c5 |
| ce_local_origin.py | 6643 | d6b2992d8e344398d43c69975e27ca20b8b1f0a9253fefeaebf5efc246b0da8e |
| ce_origin.py | 11891 | eee499d3e2fffe0e6a0993fa88277195834b28230ce4f71f9618dc1c8bcf0994 |
| ce_runtime.py | 15875 | 78fab2626a9aa95a6d29772fe3ad8d944556a56ad6d0bd166a2568d4250f12f9 |

另全文读 PAPER_V2、实现合同、证明、资源合同、README、profile、normal/review/input 模板、负例计划、下一次 forward 接口，以及保留的 d09、全盒正支持和 Q128 理论。父数学资格来自精确 root admission，没有重跑父验证器。

初次四控制文件合并读取返回被截断；随后分别完整补读 origin/local-origin 与 runtime/entry。原截断返回也保留，不计为全文完成。40 份原始读本（34 source＋6 delivery）完整复制至 readset。82 份实际依赖逐件全文哈希与元数据检查，保留精确当前路径/pin/token，不额外复制那46.7 MB。

VERIFY_METADATA.py 仅执行标准库字节、SHA/CRC、JSON、AST、清单关系；没有导入候选模块。834 项元数据关系通过；这不是数学断言或候选调用次数。METADATA_VERIFICATION.json 为195,559 B / d62a271c28708cb02200fbac0f720d3f2bd637fd9e7a7c90381f2b1796d0bccd。

## 2. 同目标与四类证书

目标固定为 J(theta)=(V0^own+V1^own)/2，theta0=0，h=1/4、beta=1/2、gamma=4/5、P=1/2000，外部 mu=(1/2,1/2)。13 个点使用同一个历史策略，不把 OPTIMAL、beta 对照或初始 G+ 混入。完整564节点/814动作、reset origin/raw、随机post fee与合法预算依赖父Q4准入。

父全盒证明给净child振幅 D<=2007/2000、signed密度下界1993/4000，所以固定历史策略在参数盒及邻域内光滑。Q128是同一定义的另一算术结构，不是独立自然数据。有限差分相近本身不能建立导数资格。

**VALUE。** 每点取 Q4 own 根区间与三个 Q128 零阶区间的交。所有来源各自合法时交仍包围同一J；空交拒绝。候选增益取 [Lc-U0,Uc-L0]，不使用中点或optimal upper替代own。

**SEGMENT_D1。** 对 f(t)=J(theta0+sigma*t*ei)，原[-a,a]完整段一阶导数包含所需单向路径；sigma<0时交换端点。乘a是积分恒等式给出的合法增益包围，未把仅基点正导数当整段改善。

**TAYLOR_J2_J3。** 原jet约定j2=f''/2、j3=f'''/6。代码的增益为 a*d0+a²*j2±a³*B3；sigma只反转一阶项，二阶不变，三阶取绝对上界。条件d0.lower>0且a*max(0,-j2.lower)+a²B3<=d0.lower/2，正确推出增益至少a*d0.lower/2。因子6、函数值余项a³和FD余项a²没有混淆。

**CENTERED_FD。** 这是基点导数证书，不是第四个独立增益区间。源码先核原父的中心商、a²B3扩张、direct交集及全部记录；再以跨来源收紧后的端点值形成合法FD导数包围，与moment/reverse/oracle及两个半宽的证书一起取交。完整对称段的三阶界确实必需，不能外推新基点。

四模式在源码和profile中预先固定。所有13点、39点方向、6段、12候选及其原件都必须齐全。PAPER§9“缺少证书不参与”已被§13限制为冻结前未启用类型；本版全启用，不存在看结果后关闭不利证书。任缺、错schema、原件不符或任一空交均终止整次选择，不是丢弃该候选后继续。

最终gain=VALUE∩SEGMENT_D1∩TAYLOR，其中Taylor使用已经包含CENTERED_FD的d0。lower>0才eligible；否则HOLD_UNSEPARATED，不等于下降或驻点。最大下界选择，精确同值按注册序；全HOLD保留theta0。max(all gain upper)-selected gain lower（含current的[0,0]）仅是登记13点内gap，不是全盒最优，也不保证max-lower所选是真argmax。

## 3. Own与状态/后继范围

ce_extract精确核13份OWN的schema、beta、fixed mu、564/814、own_children_only和相同choices。它完整保存原件；新计算只用已准入的根/jet/gradient。完整图的raw/reset盲区仍由父physical reader负责，未以闭式oracle替代。

theta_before固定零，theta_after仅保存候选参数；parameter_updates_applied=0。FORWARD_HANDOFF的未来source、baseline、candidate和owner均null，execution_authorized/new_forward_executed为false。gamma=1的新目标不能复用本轮gamma=4/5值界；须另冻结目标、重建同目标基点/候选。J改善不自动等于原始质量上升，因为law、费用路径及风险项均可能变化。

## 4. 82份原件及准确的依赖边界

固定root admissions：Q4为3434 B /13a8d22e8ee85fb559efb65abe4b73b09e313af35d9c1f868c16956d2d63fdd3；Q128为21410 B /c28462575cbb234c9342f1bb1985c551e1697e9529a77d2993b3b576b949a1f7。

| 原件类别 | 数量 |
| --- | ---: |
| 两root admission | 2 |
| 四角色manifest/receipt/PROCESS/RESULT或SUMMARY | 16 |
| 两份同字fixed input | 2 |
| Q4 MATH_INDEX | 1 |
| Q4 own表 | 13 |
| Q4 moment/reverse | 2 |
| Q128数学RESULT | 1 |
| Q128点方向/整段case | 45 |
| 总计 | 82 |

本次全读取46,740,602 B，最大2,191,825 B。每件pin接回固定manifest；PROCESS全文接root所存对象；receipt接manifest/process/result；Q4独立reader接同一producer；Q128完整SUMMARY/FD/counts接相应root与数学RESULT。类型比较是完整JSON类型等价，拒绝bool/int混淆。全部82 JSON没有float，故当前禁float解析器对这些精确原件无确定兼容性失败。

消费者关闭前会全文复读82件和binding并核SHA/token。它没有重跑父checker，也没有重新资格化父目录其他所有文件、H或完整外部日志；这些明确依赖准确root admissions。当前来源body不是可随意更换的passed摘要。

## 5. CE-L01：写后才拒绝父目录重叠

ce_runtime.py:147–202先核out与source隔离，第156行mkdir(out)，继而写LOCAL、INPUT、REQUEST、review、source-before及完整source originals。构造完成后，RUN body:16才调用Originals；ce_origin.py:24–33此时才核两个parent roots与out/source双向隔离。

无需执行即可确定反例：source及签署binding/review保持正确，只令--out为q4_root下尚不存在的canonical子目录。它通过source/out门并创建文件，最后才报PARENT_OUTPUT_SOURCE_DISJOINT，失败处理还可能在该子目录写ERROR/FAILURE_PROCESS。没有覆盖旧文件，但已改变应隔离的父namespace。P07虽最终拒绝，却不是写前拒绝。正常分离out不因这个反例必然失败。

最小后继必须在任何mkdir/emit/source-copy前只读并严格核binding、两父根存在/canonical/互不包含、各自与source/out双向隔离。保留原Clock、source/input门和全部资源，不重新给失败加时。旧43ac不改，新身份交完整差分。root和作者均已接受此确定项；本peer不提前准入未审后继。

## 6. 生命周期与资源

dispatch先持有原Clock对象后初始化，Runtime也先持有再构造，构造失败不创建新1秒钟。work alarm先arm close再raise，并记真实signal/phase/rusage，不从异常文字猜CPU或wall。begin_close取原started+180、首次关闭60秒及已有截止的min，重复关闭不延长。成功stdout前未取消hard timer。

内部work120/close60/absolute180；外部timeout210加5秒TERM后KILL。CPU90/120、AS768MiB、FSIZE40MiB、NOFILE64、单CPU、nice>=15在源中设置并由self capture核对。self identity不等于调度证明；root仍需初始exec/全部poll/full stdout+stderr/exit和complete namespace。

写前不可退款发布(reserved_bytes,reserved_names)，O_EXCL后file-fsync和全文读回，失败/partial不退款。成功close要求reserved等于完整written；OUTPUT_MANIFEST不含自身/receipt，receipt分别接回。失败仅保证已完成前缀，不能要求未写完的成功manifest必然存在。

| 项目 | 边界 |
| --- | ---: |
| parent读入，含失败/复读 | 256MiB不可退款 |
| 固定两次82件全文和 | 93,481,204 B |
| 新输出 | 128MiB不可退款 |
| 单件/文件名 | 32MiB /256 |
| 本版source成员 | 34，硬帽64 |
| 成功输出结构 | 110+34=144件 |
| 失败附加槽 | 最多2件 |
| 明确Fraction helper | 50,000次 |
| 分子/分母位长 | 8,192bits |
| 十进制词 | 2,500字符 |

新证书/元数据保守<20MiB，加46.7MB父原字和268,450B源仍低于128MiB。以上是逻辑字节/硬拒绝合同，不是已测wall/CPU/AS完成保证；50000也不是所有Python或gcd调用数。超帽应保失败，不能裁证据。

**fsync范围。** emit只对文件fd fsync，没有目录fd屏障。已读合同承诺文件fsync、当前过程完整读回和hard-close的已完成前缀，没有断电/重启后目录发布定理。故不追加目录fsync必修，也不把当前“durable”措辞扩成跨掉电namespace保证。未来若扩此承诺须另立合同；当前完整外部读回仍由root完成。

## 7. 负例、未发生工作与接续

NEGATIVE_TEST_PLAN明确20项仅计划：8来源、8算术、4资源/外部。不是已执行变异suite。代码中的缺件/错theta/不完整段/空交等拒绝分支已纸面核，未运行任何负例。

七active不导入父数学/physical_model，无sqrt/isqrt、network、subprocess、H、Git或参数owner更新。source/profile/root templates仍actualnull、approvalfalse。本包成功的含义只能是同目标保存证书记录和有限候选选择，不能替代fresh forward、真实模型、训练、云或native资格。

先关闭CE-L01并独立核新MF/diff，再由root签真实binding/review/canonical shlex normal及实际执行。本报告不代root批准，不把选择一个正常out称为源码隔离门已修，也不把父成功actual改失败。全部原件/工具返回与HOLD保持。


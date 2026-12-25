# Mixed96 保存候选准入与有限搜索接线（源码）

## 固定消费，不重新形成候选

e96_endpoint_inputs.load_tables(root, checkpoint, observation) 读取最终 frozen root 的 execution/MIXED_INPUTS.json 以及其中明确列出的104件原始JSON。数据每遍6,116,642 B，104件首末各一次，加源计划两次，共210个完整读取；独立byte Book帽为256次/32 MiB/每文档1 MiB。这里不读取NPZ、不建立模型、不运行AD、LP、sparse constructor/checker或新的form。

104件包含原33件strict来源、实际sparse四原件×3及其总结果/清单、实际E96原身份，以及已实际形成的mixed96 24 candidate/24 verification/3 original words/总结果/清单。十进制大整数仅在Python原生JSON中解析，保持保存字节SHA。读取失败与close失败遵循既有e96_qual_owner_io.Book的原错/cleanup/实际返回量合同；finally对已成功读取的输入做末端复核，完整成功才要求全210次。

原strict的index/publication、三个完整proof、24原字值槽继续调用原admit/candidate数学接口。它们的30个proof arithmetic实例按原20,000 checked-return上限分别记录。再对全部24 mixed candidate调用已发表的e96_pair_slot.verify；每项10秒/50,000 Fraction/200,000登记操作/32,768返回位帽不变，原始稀疏行输入4096位上限不变。完整24项上界1,200,000 Fraction/4,800,000登记操作，actual只取各observation，不把上界当实耗。

此次输入表固定为已实际全部qualified的24项；任一文件身份/完整证明/字值门不一致属于当前准入失败，不把未知词表当新候选替换。先前20项有限边界源码可独立覆盖形成失败/舍入拒绝，本接口不再次执行它们。实际词表全56原件已由Root发布ddc5e121e7fc4487d1df76fde71e33c29566f29b；真实H0、三终态/双EOF是Root已核来源事实，由派发授权继续绑定。纯文件接口不查询远端H，也不以JSON自述代替Root终态审查。

## 模型基点和两组字值

返回的model_bindings来自actual E96_RESERVATION的完整21角色和actual ORIGINAL_WORDS。它显式绑定原STEP600 NPZ的bytes/SHA，但本函数没有重新展开NPZ。真正模型loader仍沿原admitted_model读取同三checkpoint；新e96_backtrack_prototype在任何物理trial前要求完整21角色、旧64字、新32字都逐字相等。新bias仍是原值，不接受此前64维接受模型或跨seed替换。

这是同一计算图中的两个image_refiner bias。draft、菜单、teacher、512训练行、实际全320叶、root风险参数和物理MAC定义保持原合同；新块实际图变化由双角色核心和原paired checks核验。本次没有encoder/continuation训练，也没有一般recursive NDU结论。

## 固定搜索与准入/实际成功分离

e96_search保持原k-major_then_seed_ascending、每seed八槽、first-feasible和错误停止语义。本固定表要求三seed各八项均为明确mixed96 schema且qualified=true，因此不继承原strict κ=0的no_common_strict_reference_direction分类。qualified只说明保存构造门，不替代真实五门。

每次trial的reservation先持久化，事件记录两个candidate bias SHA。e96_backtrack_prototype调用已修e96_backtrack_runtime，仍执行原10 witness、完整512行cheap、必要CE和全恢复。任一trial incomplete后继保留not_run_due_failure，不把技术失败改为拒绝。完整搜索必启动三seed，所以本次可复用原BaselineReuse.finish的三个origin约束；没有构造额外baseline凑数。

缓存首个完整trial的origin和后续hit、原32行卷/trace、实际完整读取、输入首末与最终模型恢复均不变。旧历史16个candidate等价比较不适用于新的mixed96；最终父核去除这一特定历史比较，保留实际同运行baseline的数组/状态/IO/成本核验。缺失旧TRACE不重建，不作为本次新candidate的物理来源。

## 账本和原预算

e96_work是已冻结staged_work的14行薄派生，仅把upstream_reverse_API_calls更新为9,216，并记录original_64_reference=4,608、E96_reference=4,608。这两批已实际发生，本次endpoint新reverse仍为0；这里不是整个项目训练累计成本的估计。forward/节点/cheap/CE/物理MAC计数算法和帽不变，两个参数copy另由MODEL_ROLES逐事件计数，不能算成MAC节省。

旧和新准入分别记录child、parent观察；compare仅去掉已检验非负整数的wall_ns/cpu_ns/elapsed_ns，再严格递归类型比较。父端再次复核费用不藏在child内，数学Book计数不冒称Python总指令数。

新增准入及模型API耗时占用原科学时限；没有扩大原3000秒、2GiB、CPU200或24trial/原输出帽。本批没有新owner或实际派发请求，最终装配仍须把新增imports/只读输入/恢复runtime/父端完整库存纳入原执行器。任何超限仍未完成，不自动增限。

## 源码与剩余项

4个Python分别是保存准入、有限搜索、原prototype的最小接线及上游成本字段派生。完整差异见SEARCH_DIFF.patch/PROTOTYPE_DIFF.patch，旧来源和已修双角色核心v2通过SOURCE_BINDINGS固定。原core、原模型、原64实验、实际mixed词表不改。

尚待交付：父端两块candidate NPZ/完整role复制序列核验、完整96维Armijo独立重算、实际费用合计、最终装配和有界请求。当前source_only=true/execution_ready=false。Root独占测试、科学与Git；外部USPS负结果不用于选择rho/k/seed，本次不产生新的holdout结论。

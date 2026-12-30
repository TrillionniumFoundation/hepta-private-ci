# 四路 340 位 law：Colab 载体与完整保存消费者独立源码审阅

## 1. 结论与身份

**结论：在下述明确范围内可作源码条件准入；未发现必须修改冻结源码的确定阻断。** 本结论不是本次云功能检查、保存消费者或 runtime 释放的实际通过。安装、root flags、账号可用性、唯一分配、功能返回、完整 collect、保存消费者和释放都仍须由根根据本次真实原件分别准入。

审阅的源清单为 `4b9587a148fd59c9303adeb8b4df519236415ad2f9b0ef605bed9bd08cae5d74`，7,517 B；完整原 ZIP 为 `1b3bd45bcf0e92abc48da66d89691d4ceecfc60db53873de29d5268e5aa6095b`，310,728 B，43 payload / 44 members。审阅未修改该目录或交付。九个活跃 Python 正文合计 **82,769 B**，加外部完整 installer 为 **92,844 B**；带分节标题的 ACTIVE_SOURCE_VIEW 是另一份浏览载体，不能把其大小当正文代码字节数。

审阅独立保存了 66 件源、交付、完整父档及协议原件。只执行 `VERIFY_METADATA.py` 的标准库字节、ZIP、AST 和字符串关系检查：565 项通过，19 份完整源 Python 加 1 份源外 installer 可解析。没有导入或调用候选、checker、sampler、saved consumer 或其 helper；没有 H、云、模型、native、科学调用和 Git ref 写入。审阅包的实际结果字段为 null。

## 2. 阅读范围与可复核依据

全文阅读九活跃源：`COLAB_ENTRY.py`、`controls/MAKE_PRIVATE.py`、`source/jc_budget.py`、`jc_io.py`、`jc_export.py`、`saved/READ_COLLECTED.py`、`jc_saved_moments.py` 及原 `four_modal_law.py`、`check_four_modal_law.py`；并全文读外部 `INSTALL_SOURCE.py`、全部六份 normal/template、root-review 模板、资源与执行顺序、两份完整父差分、当前完整理论。安装 normal 的较长内联源和 packet 通过完整 UTF-8/base64 原字比较，不用显示截断替代核验。

协议侧全文读保存的 `colab_private_cpu600.py` 与 `resource_profiles.py`；对 `hepta_compute_base.py` 完整保存/hash，并全文读本任务使用的 private profile 验证、plan/execute、唯一 allocation/ownership、effect reconciliation、全日志和 artifact collection、release/finish 分支。该大文件其他 provider 的全部语义不在本次全文审阅覆盖内。确切阅读范围另列 `READING_SCOPE.json`。协议原文属于已经保存的来源，不代表本次已查验当前远端运行文件或账号状态。

`METADATA_VERIFICATION.json` 逐项记录：源与 ZIP 的完整清单/CRC/长度/SHA/EOF；两个父 ZIP 的 34、18 个成员；原39dc七件；225继承件；六个 normal 的完整参数；唯一 checker 调用点；七个保存关系函数的完整文本和 AST；root flags 仍 false。上述元数据执行不是新的 114-case 功能检查。

## 3. 原件继承和新语义边界

原 reference 清单 `39dc0208ec7db964b9ae900bc1b5dd6ed64642dcb06af51006abce7e8a20f467` 的七件与完整 host340 父档内 `provenance/reference/` 逐字相同。两份原数学 Python 分别为 `50b2ac11…`、`e4403c05…`，没有输出 adapter、分片参数或科学调用替换。原225仅提供 IO、期限、官方 private CPU600 接线的来源；没有把其实际结果用作新的四路 law 通过。

host340 保存消费者的 `number/rational/grid/law/derivative_rows/case_family/cases` 七个完整函数文本和 AST 逐项相等；新模块只把外围 host normal/ZIP 入口去除，改为明确的 Colab 保存入口与 `jc_io` 依赖。旧 host 的 normal 准入并未被暗中沿用，而是由新的 platform attestation、private map、entry 身份和根的本次生命周期记录承担。`jc_io.py` 与225父件全部同字。

完整父差分独立重新生成后与 `PARENT225_TO_340.patch` 全字相等。实质变更为新 task/profile 身份、四路原 reference 映射、取消225的分片输出、一次直接原 checker 调用、完整单档输出、四路保存矩验证及保存消费者的完整读取前缀归档。没有修改225旧源或旧实际结论。

## 4. 六个正式请求与 source-only 门

固定 task 为 `ndu-four-modal-law-colab-29c21622-v1`；rog 根为 `/home/qian-qi/HeptaRuntimeTasks/ndu-four-modal-law-colab-29c21622-v1`。六个不同 key 分别承担 install-source、private-metadata、plan、execute、collect、saved-reader。没有同 key 异请求，也没有 `stdin_text` 与当前 `stdin` ABI 混用。

安装请求的 `args[-1]` 是完整 10,075 B installer，`stdin` 是完整 414,602 B packet，小于1 MiB。解码 ZIP 与冻结原档全字相同。installer 先核完整包/每成员/MF/AST，再建立新根；既存根即拒绝，不原位续装。文件 `O_EXCL`、显式 `fchmod(0400)`、完整写入、file fsync、目录同步和二次原字读回均保留。父目录在建根后立即同步，嵌套目录最后按深度闭合；成功前再核全部文件集与0400模式。失败保留实际已写前缀与错误，不能把部分安装计为成功。

MAKE_PRIVATE 再核整个43+1源命名空间，只把映射中的十件原字和根明确签署的 ROOT_REVIEW 作为11件 private inputs。不是把原全包误作为11件。十件固定42,004 B，另加最多128 KiB review，低于16件/8 MiB门。元数据输出目录 create-only，原 root review 文本按输入字节保留，并在最后再次核全源。模板 `passed=false`、四 flags=false、manifest 待根填写、actual=null，没有未来 PASS。

plan 使用原 `hepta-compute`、显式 colab/qiqian/cpu、timeout600、`private-ml-cpu600-as16g-art96m-v1`、`--colab-private-inputs-cpu600-v1`，source 与 PRIVATE_MANIFEST 指向同一新根；execute/collect 使用同 request-id。若根需另一已授权账号，须在首次 plan 前保存正式改后 normal；不能把实际 qiqian readiness 当源码事实。saved-reader 仍保留实际 artifact-directory/state-sha256 的明确占位，不能提前执行模板。

## 5. 唯一 owned runtime、绑定、释放及日志

保存的官方 router 以 request-lock 和 intent digest 固定请求；相同 request-id 的不同 intent 拒绝。effect 在远端调用前持久化，既有 started/unknown effect 走原身份 reconcile，不重新当新提交。allocation 的准入要求原 provision-key、owned_runtime=true、runtime_submit_attempts 严格整数1及非空 endpoint；不能借用旧225任务的 ownership。

private 协议将 task-id、intent SHA、account identity SHA、job/payload/endpoint/kernel/session、完整私有输入 manifest/文件 SHA、entry SHA 与资源合同接在同一执行上。carrier 在任何 reference import 前读全部输入、实际资源和两个平台记录，核入口和原件 pin，再降低资源。saved reader 会复核 before attestation 的 after 字段为 null，并只把该字段改为 true 后与平台最终 attestation 全对象比较，其他字段不能漂移；所有11件原字、全 source-before/after、实际加载的五模块也要相等。

**owned allocation/提交/释放的最终实际准入仍由根承担。** child 没有权限也没有代码为自己宣称已释放 runtime。保存消费者明确输出 `normal_status_owned_release_root_admission=null`；其数学关系通过不能替代 router 的真实 `COLLECTED`、原 allocation/bind/run、云唯一提交及原 key `phase=released`。官方 collect 先逐块核两条日志的 SHA/offset/EOF并完整落盘，再逐件核实际 artifact manifest、全文件 SHA/长度；释放未确认会保留 RELEASE_PENDING，不写 COLLECTED。成功收集还需官方 private before/after 和 process receipt 校验。

本次没有读取 live route、账号或创建任何 runtime。这一隔离是正式使用已有能力的条件，不是新实现/部署了云协议。根的最终审阅必须把本次 plan/execute/collect 原件与 child state identity 对齐，并保留完整 stdout/stderr；不得仅因 FUNCTIONAL_RETURN 或 saved `passed` 就宣称整条云链已通过。

## 6. 资源与一次功能调用

外层先设 task_start+240s 硬截止。官方 child 原合同仍为600s wall、CPU550/560s、AS16 GiB、单文件4 MiB、NOFILE64、CORE0、单CPU、nice≥15；没有更换资源profile或修改平台限制。carrier 读取实际 RLIMIT/affinity/nice 后再收紧为 CPU180/210s、AS256 MiB、FSIZE4 MiB，work180、close≤60、absolute240。功能调用单独 alarm≤120s且不得越过 work 180；只有一个 `checker.run(work/'functional')` 调用，没有二次尝试。

work或功能 alarm进入关闭并抛 WorkExpired；关闭 alarm直接 `os._exit(124)`，不能被保存前缀的异常捕获延长。CPU soft alarm同样走该处理。硬截止时只保证已经耐久的前缀，不保证尚未完成的完整九产物；文稿与状态明确这一限制。资源门是约束，不是120秒必定算完或256 MiB足够的性能定理。

原 checker 每行≤32,768 B，最多114行，完整流上限3,735,552 B。新 STORED ZIP仅 descriptor与原 JSONL两成员，开销≤5,120 B，故≤3,740,672 B，严格小于4,194,304 B。无需分片、跳行或减少输入。九收集产物是1个case ZIP、1个≤2 MiB完整provenance ZIP、5个own JSON和2个平台JSON；总帽6,755,328 B，低于16 MiB collect cap及原96 MiB artifact cap。原source18,535 B亦低于官方256 KiB code cap。

saved consumer另为本地纯读取合同：work60、close15、absolute75，CPU60/75、AS256 MiB、单CPU/nice15，最多16 MiB读取原件/20 MiB前缀归档，FSIZE32 MiB与normal512 MiB/90s一致。它不会继承云4 MiB限制后却误写20 MiB本地证据档，也不改变云端原profile。

## 7. 全部保存数学关系与范围

四路顺序固定为(T,A,I,V)，原项目(T,I,A,V)置换另在原接口合同中明确；本次只检law，不调用项目packet/drive。每个词通过独立指数分箱映射到整数格，16质量严格正、和为2^340，逐边缘及六对完整边缘均核验。15累积阈值的每个六limb均由保存质量求和重核；每例47个互不重叠边界含0、末点及每阈值左右邻点，按半开CDF核对。

保存矩验证使用16个中心多重线性基。对每坐标，{1,b_i-u_i}在两点上的变换可逆，四轴张量积亦可逆，因此完整16矩唯一决定全部16质量；不是只核单边缘就声称联合law正确。除空集矩1与六对矩κ_ij u_i(1-u_i)u_j(1-u_j)外，其余矩为0。对每个u_j，导数矩目标同时包括期望矩的导数和基函数本身求导导致的补项；源码中的 `+moments[mask^(1<<j)]` 符号正确。全部4×16导数矩确定四个完整导数行。

原checker另以独立有理中心乘积、对坐标二次多项式的精确三点差分、全部threshold、六word分类与高44位删除做功能检查。新saved consumer只核保存等式，不重新调用这些函数或另生成law/FD。原词、ASCII limb数值与字节序没有混为一谈。近下界奇数格例16个分子均奇数，因此保存最坏分母2^340的证据得到核对。

114案例由81个三水平笛卡尔词、1个near词和32个单坐标指数/尾数变动构成；完整tuple-of-bytes排序、全唯一、族覆盖与原case编号均核。原exact_assertions必须为178×114+9，负词10个及其末NaN范围也核；不能仅以“114”数量替代输入覆盖。负随机输入/无效低limb的原checker检查次数和原负词结果保留在原返回；saved consumer未重新执行这些负例，也不声称独立复演它们。

原理论的正下界1171/268435456、标准化R谱界27/32..37/32、固定340位必要性、完整law导数与局部凹Hamiltonian/KKT条件保持原文，相关附加条件没有被carrier删去。62→818节点等是真实四路接线的结构预算，当前功能运行不会执行这些物理图，也不能借其参考正确性声称多模态训练、真实均匀随机源、HIA或策略全局最优完成。

## 8. 失败保全与完整输出

成功必须同时有原完整返回、所有closing阶段成功、全case pin、source-after和所有输出。原函数失败时保存实际已有JSONL的全部字节，允许最后一行只是失败前缀；`observed_original_file=false`时明确为空运输槽，不伪造原空文件。失败结果不能改成114-case完整资格。五个closing阶段分别捕获保存错误，并使最终passed为false；原 RESULT若存在会原字保全。bootstrap尚未能建立完整依赖时仅尝试保存明确失败状态，不宣称完整九件。

保存消费者核source/MF、全9原件、物理ZIP局部头/中央目录/CRC/EOF、原RESULT与return、全私有原件/模块以及最终source-close。它额外把已完整读到的source与artifact原件按路径索引写入 READ_ORIGINALS.zip，保留失败读取前缀。其失败及硬截止也不会升级为新功能成功。归档能保留已读失败证据，不能凭源代码保证未到达的输出已经写出。

## 9. 根的后续准入边界

本次必须修改项：**无确定项**。未执行事项：安装、metadata、plan、execute、collect、114例功能、保存消费者、释放/当前协议身份，均未由本审阅执行或预填。root可据完整报告自行决定四个源码review flags，并用正式同一task记录推进；本报告本身不替root填true。

最终可声称的三层应分别保存：(1)本冻结源审阅；(2)本task官方云链与完整功能产物实际；(3)本source/state固定的完整saved关系实际。原225与原host340成果只作继承来源，不是第二、三层的替代。若任一层失败或未知，保留其原始身份和失败，不以新的key重分类旧结果。

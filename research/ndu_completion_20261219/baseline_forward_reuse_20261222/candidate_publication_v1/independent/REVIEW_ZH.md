# baseline forward reuse 父端与清理修订独立静审

## 结论

以 parent_review_v1 的父端接线叠加 parent_revision_02 四件 Python 为对象，已报 finally/close/save 覆盖首错的问题得到闭合；在本报告列明的功能范围内，未发现第二项确定代码阻断。原 v1 缺陷保持为源码层历史，不能称为一次实际科学失败。

本轮只读源码、固定 JSON 元数据和字节差异；0 import、AST、模型、NPZ 解码、LP、资格或历史科学重放。没有执行 115 项资格，也没有把这个审阅当作新的 owner 或 H 成功证据。

父包 MF：04ff4afa14d8e32837b673ad683e89eb45327bc265d531b6a500125c702f3a48；r2 MF：4d71ec8404d52bfc21c4aabda7a1e1f9d4d799fc543d5b3b42f1bbcae29c4ec1。两包共55件已完整首末读取、独立 UTF-8/SHA256核对，全部相同。r2的四个补丁逐hunk核原字节、坐标和行数后，精确反构四件最终文件。

## 首错修订的准确范围

execution/backtrack_saved.py::close_checks 接收原异常对象；数组关闭、历史关闭和 baseline 进度保存均被独立尝试。已有 primary 时只附清理 notes，原异常继续抛出；没有 primary 时提升第一个清理错误。因此不会因最后的 save/close 改写首因，也不会把清理失败当完成。

execution/saved_hard_mac_arrays.py::Checker.close 依次保留 gzip close、flush、fsync、底层 close、完整回读、回读 close、identity 与 RESULT save 的失败。存在前置关闭错误时不伪称证据读回成功；finished 被撤销，首错对象最终抛出，清理错误另列。

execution/staged_history.py::Historical.close 在一个历史流失败后仍尝试另一个流，并保存已完成比较数量与失败位置。保存本身失败仍保持前面的错误。close_record 不是 H 成功承诺；完整 parent 仍必须所有关闭成功后才继续后续费用/清单核验。

qualification/baseline_boundary_fixtures.py::cleanup_case 直接作用于上述 close_checks 与 Historical.close，覆盖有 primary、无 primary、两流关闭都错和 save 错的实际函数边界，未改115个case名称。它使用合成对象，不能替代整个父端运行或真实 IO 资格；本轮未调用该case。

## 来源、物理状态与26数组

execution/baseline_saved.py 将缓存键绑定到 source freeze、完整输入/已加载数组身份、原模型角色、CPU autocast、线程、grad/inference/deterministic状态以及费用常数。origin只能来自同seed较早且完整的TRIAL_RESULT/MODEL_ROLES/16数组卷/16trace卷，共34件；每个origin的512行全部经过原row checker之后，ready才推进。

命中要求同源键、同input_index/ID/label/目标与公开输入键、完整模型身份、state_before=state_after、实际origin记录、141个原node和metrics字节相同。命中记录不能含dense，三个实际执行标志必须false，且返回的ReferenceNode费用独立计数。候选端仍每行真实前向，不能带baseline_evaluation。

saved_hard_mac_arrays 从完整NPZ库存选37成员：旧18加26 baseline物理成员的19个新增。26成员包括物理prob/count、actor prob/count/logits、三组feature、111幅image、h、base logits和四种leaf映射；逐行dtype/shape/字节SHA与trace中physical_arrays连接。它同时把28个缓存读取成员的真实NPY尺寸交回baseline checker，按原counts/reward/MAC门继续核两端点，并未以缓存标记跳过既有row检查。

旧来源重新读取只保留完整字节证据；没有拿哈希相同的无关数组当模型。子端第一次origin仍完整支付实际forward；命中不再次支付forward/role-copy，但读盘、NPY解压、对象/node返回和父端复核各有实际费用。命中不会触发fallback重算。

## 数量和费用核对

backtrack_saved_rows 只对origin baseline和所有candidate调用 work.fold。origin保留原2069次角色赋值，hit为1045；差值来自省掉512次baseline设置/恢复配对，witness和最终恢复仍在。候选和原模型角色必须最终逐字恢复。

backtrack_saved_control 保留原k-major、seed升序、最多24槽、首个实际五门接受后停止该seed；三cheap门失败时两个昂贵门必须null，不能写成false或成功。reservation在物理工作前保存，hit只将endpoint预留减半，不改path的注册MAC单位与费用函数。

hard_mac_work_registry 独立拒绝未知phase/totals/proof字段，保存reward exp实际唯一键、所有行/卷/原witness和缓存节点费用。父端从保存数组核26个物理成员每行171952 B，旧actual path-MAC整数恒等式继续使用同一单位，不能把父端读取/证明成本换算成线上推理费用。

历史实际16 trial意味着3个origin块+16个candidate块，相对于原32端点块为19块；这里只是固定完成范围下的计数恒等式，不是运行时速度结论。若步骤失败，不能为了达到19或16而补计数，也不能标成全部科学拒绝。

## 历史比较和真实数据可用性

staged_history 要求固定原H、原完整staged RESULT和MANIFEST，16trial顺序、三个seed选择、所有cheap门、每行负项、保存数值、prob/count、forward语义和两端实际成本均与原记录一致。对实际评CE的3trial还逐行比较CE/moment及完整五门；13个cheap拒绝不补算CE。共8192cheap行、1536CE行，306历史文件首末612次完整读，历史读取4GiB门独立，零原模型/LP/exp/log重放。

这一运行仍需要那些原始历史文件实际可读。Root另一次robust保存值诊断的真实H1已报告原7103/k4/TRACE_000.jsonl.gz缺失；本轮没有重查或猜测恢复来源。该外部数据缺失不能因本次代码静审通过而被当成已解决，也不能省去历史对照。应在原有固定字节来源恢复闭合后再派需要它们的科学；这是已声明依赖，不是新增科学框架。

## runtime与入口

recovered_runtime只明确采用已实际恢复libc10的同长度/SHA、新nlink=1及原恢复H/RESULT和整数字段身份，保留旧nlink3原合同与原RUNTIME原字节。它未声称完整原wheel已验证，也不重造硬链接。恢复前缀来源和恢复实际job分别绑定，不能用检查前缀的H冒充恢复H。

run_once/prepare_identity/prelaunch/collect_once四个delta均仅在原加载序列插入recovered_runtime；gate显式使用其runtime_check，legacy_gate/Owner原件不改。gate还要求当前115个有限case及精确当前源manifest；旧88项成功不能代入。contract保持原2400/2640/2990/3000时限、2GiB内存、4GiB输出与原磁盘门。

## 审阅范围

全文重点核 baseline_saved、最终r2的saved_hard_mac_arrays/backtrack_saved/staged_history、backtrack_saved_rows/control、work_registry、recovered_runtime、gate/contract及r2有限cleanup接口；四个外层入口只做精确delta复核，其未变owner不是本轮重新背书。55件首末字节检查不等于55件全部数学/测试重新验证。所有真实115资格、source freeze/receipt和科学派发仍由Root完成。

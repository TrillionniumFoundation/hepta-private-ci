# J1 独立成功／失败保存值读回器 V1

本包只消费 af26cc3ef88c7435841120f484868056ae1c7f7add606a7c2d2a0e091da61d34 所标识的新共同事件 J1 实验原件。作者只写源、读原源码、核字节与 AST；本包尚未运行。原生产者与所有旧结果保持原字。根线程是唯一安装、运行和发布主体。

## 明确的两种结果

`mode=success` 要求原生产 normal 实际 succeeded、exit 0、完整持久终端，且完整 archive、PROCESS、SOURCE_AFTER、RETENTION_CLOSE、typed/CAS/ACK、两端点语义全部通过。它允许实验本身是 HOLD。reader PASS 不意味着 proposal 被接受，也不意味着外部采纳、全模型训练或实数目标改善。

`mode=failure` 要求原生产 normal 实际 failed、非零退出、原 receipt.passed=false，且存在完整可读归档和原 source/binding/process。它独立核全归档以及已注册且原比较通过的 typed 前缀；未 ACK、未登记、部分写入和失败图仅保留身份与原状态。该模式总是 `producer_succeeded=false`、`experiment_decision=null`、`all_success_semantics_verified=false`。没有完整 archive／PROCESS 的硬终止不属于本入口，不会制造收尾原件。

## 输入及唯一执行路径

源安装路径为 `/data/HeptaRuntimeTasks/ndu-j1-independent-saved-reader-29c21622-v1/source_package`。生产源仍为 `/data/HeptaRuntimeTasks/ndu-common-event-joint-allocation-29c21622-v1/source_package`，生产档仍为其 `first_joint_v1/ORIGINALS.zip`。

`templates/INPUT.template.json` 的实际 descriptor 全为 null，不可直接执行。根必须填入完整原 `ORIGINALS.zip`、`ARCHIVE_REPORT.json`、`RECEIPT.json`、af26 完整 source ZIP 和 request/start/status/logs 四原件的绝对路径、实际字节数与 SHA256。所有工具封套保留原 bytes；normal 优先读取 content 内原 JSON 字符串，Python 整数不经过 JS 数字重写。

`controls/MAKE_INPUT.py` 只做 metadata，先产 draft，根完成四项真实审查后才产 final。它不调用任何 reader、classifier、模型或数学 helper；root review 原文先落盘，input identity 排除 root_review 自引用。四 flags 初始 null，global_first_run_assertion=null，new_scientific_execution_authorized=false。该 metadata 工具不能替根完成审查。

final 产出的 `NORMAL_REQUEST.json` 包含全部 normal 资源字段与实际 input SHA。成功、失败分用两个固定 key 和 create-only output：`first_success_saved_v1`、`first_failure_saved_v1`。源安装 key、metadata draft/final key、reader key 均独立。失败不自动重试、不改 key 重放。

## 独立检查的链条

1. 稳定 owned/single-link/no-symlink 归档全 SHA、完整 member 集、每 member EOF/CRC/SHA；所有 standalone report、receipt、normal 和归档内 source/binding/PROCESS 联结。
2. af26 的完整 603 payload、58b6 的完整继承空间、原四维 allocation 空间和实际 V5 provider MF 全字核。原完整 source ZIP 独立逐成员核，而非仅信 manifest 声称。
3. 全 INDEX/CLOSE、所有 CAS、stencil、dense tuple、每逻辑图 type/shape/raw bytes/内部 alias 与原比较／ACK。两个 pre-target 分页返回按原 type/order/报告图重组，核 prefix cutoff、全部页和原 full-readback ACK。
4. 原两开发观测、完整 UTF8 缺失几何与独立 first4 文本 actuator 选择、58 项 checkpoint、16255 参数词、两个原 F 的已保存 admission、共同 W 和当前 parent。旧 F 大档与历史 native 资格档不在这里重新执行或全量复审，明确依赖原 root 的完整准入证据。
5. 同一个 parent/law/owner/fee 下 before/after 两端点；每端点 Stop 和两个 joint child；四个完整物理 16-tick trace、四个 mask15 flow、raw/output 独立 carry、全 tuple indices、candidate/exp/expm1 请求返回 ACK、whole tariff 与完整 node identity。
6. 每端点 3 bundles／12 payload，共 6／24。原四模态 emit/decode/visible 与硬评分请求/返回均绑定保存输入。每次 12 payload 和全 typed 分页读回封存后才释放旧 targets；第一次只读三个既有暴露导出，第二次复用同值。没有新私有目标释放或质量 oracle 调用。
7. 一个实际 native 会话：HELLO、3 LINEARIZE、1 VJP、QUIT，23 原回调；完整帧、request digest、输入词、3 handle 与上下文关闭；J1 primal 是完整 23 字段 dict，不能借旧 scalar tuple ABI。三个 C0 的 parent、owner、law、control、fee、preference、terminal definition 和 native binding 分别联结。
8. 原两 smooth 输出梯度、8 candidate PB、2 child readout、2 physical VJP、1 event-law PB、4 common candidate PB 和单次 root readout/initial/input。全11参数列按保存返回的原顺序累加核对；r 的 raw 与 physical-drive 两路只各计一次，fixed preference 没有额外 state-psi 路径。
9. 原 QP request／solver return／verification return 三个完整文件和 typed copies 全字相同。仅对保存最优见证作精确 Fraction stationarity、feasibility、complementarity 与 objective 关系核验；不再枚举 162 面、不调用求解器。原 Linf 归一、40-bit nearest-even proxy、directed-down allocation、原始 F64 梯度的精确词点积和 eligibility 均由保存词核对。
10. 硬 J 的费用、固定 ν、Stop 与 paid-joint 严格比较、tie 选 Stop、四 gross H 的保存 CE 返回／equal-return 分支；最终 ACCEPT 必须 proposal eligible 且 selected-J 原词严格增加。paid-joint 小升而仍低于 Stop 必须 HOLD。四 H 在此 profile 只完整报告。

## 检查范围

本包可以验证保存值关系、全原件身份、因果引用与 selected-word 接受规则。它没有重跑 exp/log/tanh、cubic、native、QP search、encoder、codec 或硬评分。原算子内部 nonlinear 导数和 NumPy reduction 不重算；完整 operands/results 仍 typed 保留并联结。固定顺序的显式逐数组加法、单次费用差、原 F64 比较与精确有理见证是本 reader 的明确 saved-relation 计算范围，不是重新执行生产科学。

因此 reader 不证明每项机器浮点运算正确，不证明硬 codec 可微，不提供实数区间或全局最优证明，也不建立新 holdout。成功与失败两个模式共享字节层，但仅成功模式可输出完整 J1 两端点保存语义结论。

## 收尾与证据

每64个已检查图保存一份完整报告批；未 flush 的内存批不声称已耐久。所有异常先锁定同一个绝对 closing deadline，已有完整输入、报告批和失败 traceback create-only/fsync 保存；最后全 output ZIP 逐成员 EOF/CRC/SHA。硬期限、CPU hard kill 或外部取消只保证此前 durable prefix，不保证一定生成最终 receipt／ZIP。

本包自己的 actual request/start/status/logs/result/receipt 在作者交付时全为 null。根执行后的成功或失败都必须保留，不把 AST、源安装或 source-only peer 当实际 reader PASS。

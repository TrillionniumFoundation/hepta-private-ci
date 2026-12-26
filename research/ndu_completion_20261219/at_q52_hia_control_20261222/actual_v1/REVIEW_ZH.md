# 固定 Q52 at 控制器：实际 HIA 执行与原始证据核收

## 结论和范围

本次在实际 HIA 安装上完成一个候选、一次显式 emit、两次 verify、一次 evaluate。五个输入 artifact 与一个隔离 context 合计构成 11 个 mutation 请求；所有请求只使用原 key 一次，11 个原作业均 exit 0、complete、durable、terminal、双流 EOF。没有 adopt、rollback、普通 H start/cancel、宿主写入、Git ref 更新或模型调用。完整请求、响应、作业身份和原观察见 MUTATION_HISTORY.json、MUTATION_TERMINALS.json 及 RAW_TOOL_JOURNAL_INDEX.json 的不可变原件链接。

实际 candidate 的 canonical Core 与独立 authored Core 的规范表示逐字相同。Core 准入及 canonical identity 两项 proved；原生 encoding_check 和 lowering_refinement 两项 proved。独立机器模型运行五条原查询，结果为 1 SAT、4 UNSAT，未 UNKNOWN、未超时。原查询只读保存，本核收没有重跑 SMT。

固定 40 项表在 baseline VM、candidate VM、baseline native、candidate native 四列共 160 个结果全部等于事前 expected；每列 30 Emit、10 I。两原生臂运行同一 ELF，各 40 次 ctypes 调用、warmup 0、repetition 1。evaluate 的 outcome 是 unchanged、adopted=false，artifact_bytes 两端同为 13720。这验证固定控制器及当前有限 workload，不是一次优化提速实验。

## 原始身份

- 冻结源码总索引：0ff44021cf090e49f7f8dda101ee7b4cf9359578。
- 冻结执行计划：f5484bebca96d33f5f8c9632ba2025ec0b40b629；7558 B；SHA256 23a1f5c4cd9825b46f5ce2fd86632d69b0fa4d1b419b9dbc3d26eecea7f58135。
- 当前安装 catalog：61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8。
- worker：7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642。
- backend：929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe。
- context：ctx-af0640b2d93d4fcab5d42469056d88b3；SHA256 5ca43654be5c539cb1eca4cb5cc9b0cf8d568d54d16691d16eb716b7df559a06。
- Core：2170 B；SHA256 7c0b9c10f96fc9f64e10e2626bb446420e258c12289ce1c92a118e55fcf063e0。
- object：1408 B；SHA256 a5af27c9d3a494ff1526071d528e3330d7cb65286c2c27dece6ad725b14724b1。
- ELF：13720 B；SHA256 4b4e6b21332945dc750349a3a2e37b2b98ffa46288c10f0c951aa17eeaf046f5。
- evaluate 原作业：x230 / 1a2af9c011a-d253-2a6d6；request SHA256 bf5f47fbe671115ba96a911c44d52147d0ad99e1309ebc188e2a0ad052180b43；stdout 1775 B、stderr 0 B，完整 EOF。

当前 profile、grammar、Core 文档及 v6 opcode catalog 的实际只读请求/响应分别固定在三组 discovery journals。Root 的当前 discovery 已原样保存为 ACTUAL_DISCOVERY.json；没有以旧 Q30 的安装/运行结果替代本次准入。旧 Q30 未修改或重跑。

## 函数及精确票边界

固定 Q=4503599627370496，I=3473414407891，E=Q−I=4500126212962605。入口参数为两个 u64：
先拒 j>9 或 ticket≥Q；合法输入 j≥5 返回 Emit(0)；j≤4 时 ticket<E 返回 Emit(0)，其余返回 I(2)。

事前 40 项是 j=0..9 各配 ticket=0、E−1、E、Q−1，顺序和整数原字保持。EXACT40_CHECK.json 用保存值和 BigInt 阈值独立复核四列返回，无额外生成或 HIA 运行。该表没有实际执行越界 native trap 案例；全输入 return/abort 结论来自另列的条件机器证明，不能把两种证据混同。外部票条件均匀性及与真实 token/生成状态的绑定尚未由本次检查证明。

## 证明与 ELF 的相接

BUILD_RECEIPT.json 保存同一 Core、object、最终 shared ELF、ABI/export/import、linker 身份及原命令。唯一函数是 at_q52_control(u64,u64)->u64，外部 abort 语义保留。binary/ 两件是 HIA 返回原 base64；严格解码后逐字 SHA 对上 object/ELF，未重新链接或加载。

ENCODING_EVIDENCE.json 的完整再推导逐字相等只是同实现检查。该 verify 内部确有一次再发射/链接，不把“一次显式 emit 请求”说成底层只发生一次 codegen/link。其两条 ld 命令和主 build 的两条命令均保留在各自 native_build 中，回执的原工作量不删减。

MACHINE_EVIDENCE.json 是独立 Core/x86/ELF 模型对已给定最终 ELF 的验证，producer_reemission_used=false。模型记录 4 个 Core 终末路径、4 个机器终末路径、104 条解码指令、116 符号步骤、最大观察栈 272 B。五条查询依次是 caller 非空 SAT，以及 memory bounds、SysV 保存/对齐、全输入模型终止、Core→最终 ELF return/abort/caller-bytes 四个 UNSAT。所有 query SHA 与原义务回执一一相同，原 query 文本全存于 queries/。

该结论依赖指定 Python checker、Core/x86/ELF 模型、Z3 4.15.4、SysV caller、活跃且不回绕的 16 KiB 栈、真实 loader 映射、abort 解析及无恶意 interposition 等明确前提。无任意 HIA/硬件 ISA kernel soundness、并发/信号/侧信道、真实栈耗尽、任意外部 caller 安全或完整物理成本保证。完整 assumptions/unproved_obligations 原文保留于各回执；receipt 本身不授予执行权。

## 完整固定观测

MEASUREMENTS.json 原 131176 B，SHA256 2ef9b749d03d6c392f123796d1795b7f7fec36dbfbe15a46938dc797e27f312b。其 40 rows 全部 arguments、function、顺序、expected 和四份 values 严格相接；两 VM 各累计 540 steps，resource fields 全 0。这个 step 计数包含 VM 执行项，既不是静态“360 ops + 140 terminators”的口径，也不是硬件指令成本。

四个子报告均 started=true、returncode=0、status=returned、termination_confirmed=true、complete=true、40 completed/planned、warmup0/repetition1。native 两臂 measured_calls 各40，traps=[]；没有隐藏越界 native call。CHILD_COMPLETION_CHECK.json 独立逐项复核这些字段。

原生调用计时总和分别 72183 ns 和 70439 ns，含 ctypes FFI。对应子进程 wall 分别 90045389 ns、83633101 ns；两参考子进程 wall 分别 288892614 ns、282000551 ns。同一 ELF、单次少量采样，不能据这些差值声称提速。更不能拿 VM resource=0 或 controller 无模型线性运算当作 sampler、decoder、选择器、票源或加载全部免费。

## 费用、读回与观察修正

FULL_COST_LEDGER.json 是完整 803920 B 原服务账本，SHA256 db972550505be5a7407cb396029270cd6eb17065db3a878d1697139cf09770bb；保留 3625 条已记录 prefix entry，entries_truncated=false。它含其他上下文及无法唯一归属的请求，不能把整个账本归本控制器。

COST_ATTRIBUTION.json 按本次 10 个 pre-evaluation mutation 的精确 request_id 取原记录，合计 1617013407 ns；其中当前 context 的 candidate/core-verify/emit/native-verify 四项合计 1266882026 ns。再加回执独立记录的 evaluation-through-report 1317228636 ns，11 请求可识别服务耗时合计 2934242043 ns。native_child_wall_ns=173678490 和 reference_wall_ns=572099293 已含于 evaluation，不能再相加。eval 本身不在该 prefix entries 中，因此独立列它；之后读取回执的工作也不在这个 prefix snapshot 中。

external discovery/model wall/model tokens 仍是 null，external_costs_complete=false、full_search_cost_complete=false、net_optimization_benefit_proved=false。future_execution_count=0 是这次保守成本声明，不是已经部署。客户端、Git 保存、全部历史发现及后续读取不被上述服务和数虚构为已完整计量。

每个 HIA request/response 先后固定 immutable blob；accepted 作业只以工具给定 host/job_id 做三种 readonly process 观察。READ_HISTORY.json 的所有 accepted read jobs 也已按原身份闭合。无普通文件读取、额外执行、取消或重放。当前实际输出、查询和二进制已完整 SHA 回读。

两处本地观察问题原件保留：candidate 返回 candidate 键，旧查看代码误取 program；evaluate 的早期 running 状态省略 exit_code，旧观察器把它记作 incomplete。前者不重建 candidate；后者仅对原 job 追加 fresh status，确认 exit0/full/terminal/EOF。旧 incomplete completion blob 和新 final_observation 并列保存，没有改写历史或当作实际 native 失败后重跑。更新的 transport helper 只修读回处理，无 compiler、Owner 或执行模拟器。其它只读展示错误未触发新的 mutation。

## 与 output portfolio 的边界

本次把已冻结整数 at 决策落实到了真实 HIA Core/object/ELF 和固定表验证。它不执行生成器、不证明票均匀性、不绑定实际 j 来源、不认证整个随机 law 的端到端实现，也未计算质量、pixel、MAC、CE 或 NDU。原 keep-at 费用假设、未知 selector/RNG/loader/decoder 成本及原全约束范围仍须由后继真实接线检查。

所有旧训练、LP、Q52、30 路径负例和其他既有实验保持原件。没有把当前固定40通过提升为原完整模型已 HIA、1024-bit LP已 HIA 或全局 NDU 控制问题已解决。

## 交付约定

MANIFEST.json 逐件标识原始输出与事后只读核收产物；binary/ 的 sha 指 base64 文本，decoded 字段另外给原二进制 bytes/SHA。RAW_TOOL_JOURNAL_INDEX.json、MUTATION_HISTORY.json、READ_HISTORY.json 给出所有请求/原始作业证据 blob。所有新增文件均在 Git 中 create_blob 后全文 fetch_blob 对字；本代理未创建 tree/commit/ref。Root 可据 DELIVERY_INDEX.json 原字发布，无需重新运行本控制器。

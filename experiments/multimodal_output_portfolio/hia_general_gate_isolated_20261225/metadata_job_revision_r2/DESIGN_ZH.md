# 隔离常量 u32 SHR：补丁、证明义务与一般风险门

## 结论和来源

这是未执行的源码候选。固定上游为
[Hepta@efc25976cddc127aca6ec763aea404a723adc7e1](https://github.com/TrillionniumFoundation/Hepta/tree/efc25976cddc127aca6ec763aea404a723adc7e1)。
实际 Safe Core 已有 int.mul.wrap 和独立 IMUL 模型，不重写乘法，不把已有能力算新闭合。
新 overlay 只改两个文件、15处准确文本。BASE_SOURCE_AUDIT.json 保留已读源码身份。

生产者 hia_program_native.py 对常量shift仍加载完整RCX、检查源位宽、发出
48 d3 e8 (SHR RAX,CL)，最后归一化源类型。旧decoder的C1立即数支持不覆盖D3。
新profile名为 hia.safe-core.scalar-u32-constant-lshr.x86_64.v1；
不是当前MCP/service/worker的注册项。旧catalog61325…与posterior16结果绑定旧发布闭包，
不能授权本候选。这里尚无 Hepta import/编译/SMT/native/VM/旧科学重跑，也没有成功的实际环境锁。
旧源码首个 metadata attempt 已失败并原样保留；本 r2 新源尚未执行。

## 准入与语义

Core count必须是同block较早的直接u32 const，严格0..31；输出u32。
动态参数、跨block参数推断常量、u64 shift、大计数均拒绝。
源模型保留完整count的checked语义，不用ISA模64规则放宽源约束。

独立decoder只在新开关True时接受准确48 d3 e8。SAR、SHL、32位、其他目标寄存器、
内存操作数和其他REX都拒绝。每个可达机器状态还要求完整RCX简化为0..31常量。
正count时RAX逻辑右移，ZF为结果零，CF为原第count−1位；count0保持RAX和flags。
当前模型条件集不消费OF/SF/PF/AF，不捏造它们。已有IMUL原字保持：
低64乘积、签名截断CF、新鲜任意ZF。

新profile只用既有unsigned scalar算术与新增SHR；无borrowed storage/read/write、
foreign buffers、内存/调用、signed/float。旧1/2/3、默认开关False、1函数/16block/
64op/6ABI字及所有机器限额都不放宽。五u32参数是五个SysV整数参数字。
模型量化任意原始64位参数字后按源宽度归一化，所以另有脏高32位原生资格。
公开JSON入口依然严格拒绝bool/float/负值/溢出/强转。

## 一般整数门

REFERENCE_PROVENANCE.json绑定旧packet2aa8d43e595d06f0f27eb32549f2c81393c21463
的三个未变原字：risk_budget_general.hia、gate_reference.py、qualification_cases.py。

五参数为 \(P=n+512d,\ F=F_{\rm num}+65536F_{\rm den},q_0,q_1,q_P\)，均u32。
要求 \(0\le n\le d\le256,d>0\)，费用分量正u16，概率保留高位为0。
返回0不准入、1准入、2非法域。准入等价于
\[
F_{\rm num}[nq_1+(d-n)q_0]\le F_{\rm den}dq_P.
\]
两边上界 \((2^{16}-1)2^8(2^{32}-1)<2^{56}\)，中间加权和至多
\(d(2^{32}-1)\)，故所有u64运算无溢出，wrap等于普通整数算术。
child按统一尺度向上包围真实矩、parent向下包围预算、费用比向上包围真实正因子，
则该门保守准入；核不自行计算exp。

\(n/d\)必须来自当前可见后继事件概率；格式复用不把隐藏目标posterior变成未观测分支。
law校准、费用上界来源、承诺所有权均属上层。旧窄profile不接受的是费用比2/2，
不是合法概率(n,d)=(2,2)、word1026。

## 固定首次资格（计划，非已有结果）

PROTOCOL.json是顺序/数目/资源合同：

- 7工件：u64 MUL、SHR0/1/9/16/31、一般门；每个fresh独立supplied-byte proof的5义务。
- 3份同时修改object和final ELF的负控制：MUL→ADD+NOP、literal9→10、最后<=→<。
  先原件绑定，再要求最后语义义务SAT及counterexample；unknown/decoder拒绝不是替代通过。
  mutant永不加载执行。
- 8个Core/profile拒绝、7个decoder拒绝、24个host拒绝。
- 1152 native：MUL64、SHR80、gate504干净+504脏高位；504为480合法+16坏概率+8坏费用。
  不调用half profile，不重跑旧345或VM。
- positive native前需要同次fresh完整proof，再sealed memfd与实际完整RX映射绑定。
  旧序列化receipt没有执行授权。compile内另emit一次，所以总emit API计14，不是7。
- 每次返回先持久化再验证；有限native不推全域，符号义务也不等于完整ISA或HIA soundness。

SAR对零扩展u32做64位算术右移可能恰与SHR同值，因此只作decoder拒绝，
不能伪称它是保证数值不同的反例。精确decoder/Core/ELF、Z3、loader/libc/hardware仍为信任基。

## 实际依赖与执行边界

metadata-only capture_environment.py只取得Python、git、GNU ld及Z3包/绑定/库的实际身份，
不导入Hepta、不运行solver或核。其输出仍须root独立读回发布，不自动授权science。
实际Python版本/二进制SHA现在未知，Z3要求包4.15.4.0、库4.15.4，不能伪造环境锁。

execute_once.py是实际候选监督器：新输出先完整复制候选；固定Hepta checkout按git
ls-tree逐tracked文件Git blob验证，再复制到隔离目录，仅应用两overlay。
不改原checkout、共享安装、native-default、profile或auth。仅保留官方运行器注入的
HEPTA_RUNTIME_JOB_ID，其他任何 HEPTA_* 名称和 packaged native-default 均拒绝，
不读取被拒名称的值，不清变量、不解除活跃owner。使用仓库portable source producer，
不声称选用了已安装selfhost HIA producer。完整继承闭包没有在本片逐行重审。

拟定门：nice15、单CPU、child300秒、AS4GiB、CPU280/290秒、FSIZE32MiB。
outer从入口作360秒admission/wait accounting，在Popen紧前再检查；
父I/O、调度和归档不是Python计时器可抢占的硬实时工作。
正常host应另给420秒/5GiB，至少4GiB空闲盘。这些是前瞻限额，实测时间目前为null。

每SMT query至多16MiB，10次proof各5条，query最坏800MiB。新proof前预留100MiB，
science admission900MiB；完整依赖512MiB；raw1500MiB，ZIP1536MiB。
超限保存失败/原目录，不删件求通过，尚未向任何部署profile申请该容量。

外层已返回资料用完整写循环/fsync/读回保存；捕获失败明确计算已完成而返回保全不完整，
随后停止。继承solver内部writer非全程fsync，不能据此声称硬杀可靠。
磁盘/硬杀/传输问题只能留下已得前缀，不补造遗失返回。
EXECUTION、manifest、archive、receipt各自独立尝试，finalization任一错误令outer失败。
root仍须直接读取真实进程终态与完整archive，不凭内层passed JSON替代exit0。

## 下一步和仍open的依赖

先完整发布本源，再独立闭合实际环境锁，之后root明确授权唯一首次资格。
未知状态只观察原job，禁止新key/新目录重试。SOURCE_MANIFEST与锁均由启动参数明确绑定，
publication commit由root提供，不冒称监督器能自证其已经上Git。

将来即使7工件通过，service release/worker/catalog profile、checker身份及receipt消费、
实际loaded-image入口仍需新的端到端集成。这里没有修改这些入口。
真实概率与费用/预算来源也要由上层绑定，不能称exp、校准、全F64、完整NDU或收益已闭合。

## 已完成与未完成的检查

已做正常Git原字读取/哈希、15处准确文本替换重建、patch与两文件overlay比对。
第一次纯文本构造因一个空格锚不匹配被拒，保留于BASE_SOURCE_AUDIT，不涉及科学。
本 r2 未做Python AST/compile、运行时import、checkout物化、环境capture、SMT、link或native。
旧v1 metadata失败、names-only观察及r2正常只读路径发现另行保留，不改写成成功锁。
所有资格数字都保留为计划数。该版本是供root/peer审读的candidate，不是“已测版本”。

## r2 仅元数据修订

`RUNTIME_JOB_ID_ZH.md` 与 `METADATA_REVISION.json` 绑定官方 runtime 原字、旧失败和新准入。
`MAPPING_QUALIFICATION_PLAN.json` 固定16个纯mapping案例；其结果尚未运行。
两数学overlay、原HIA/参考、1152原生矩阵、35正义务、3负证明及全部科学限额逐字/逐字段保持。
环境锁v2必须由新的正常metadata job实际取得并独立发布；旧失败不提供可用锁。

# Pair256 parity-only 后继独立源码审阅

## 结论与范围

限定于 DELIVERY_INDEX 53caa16b35c7cec7a008eab4a647e7478ae724d7 所列包，本轮未发现需要阻止实际派发的确定源码缺陷。没有运行 Python 候选、Rust、模型、H 或宿主命令，没有修改 Git ref。新的逐字 parity 仍待 Root 唯一实际调用；本报告不是执行通过记录。

全文读取两个新 Python、精确父差分及运行计划，并核对七个原支持源的相关调用路径。独立整字读取原失败 RESULT/MANIFEST、原 FIT/INFERENCE、teacher512/513、保存值 producer 和旧参考。31 个 Git 对象共 1,742,054 B 首末全文相同。另做 74 项保存数据/源绑定静态核对；这些核对不是新增资格或模型实验。

## 1. 父差分与唯一调用

- pen_anchor48_cases.py：父 588b4254ba95e077353980bf77f922fe5a0823c4 → 526faa8275300d5592b96be69c1094eabe4dfdee，5 hunks、+21/−52。
- run_anchor48.py → run_anchor48_parity.py：父 9bcb02f5943bd10777ac130872b18bd49c05c204 → 437bcc48df2b8422248657f7a74e916c8366750a，3 hunks、+271/−212。
- 合计 8 hunks、+292/−264。逐行含换行字节正向/反向重构均等于固定父/目标。七个复用模块的完整 pin 与原实际 RESULT.entry.source_before 一致。

新入口 239–244 行仅委托 cases.run；cases 247–280 行仅有一次 checks.command，目标是原独立保全 inference ELF，参数为 --stdin-sha256 与新 packet 摘要。没有新 Cargo、名单或 exact-test 调用。旧四例名称及 capture 函数仍在模块中，但新 run 不调用它们；pen_prepare 仅调用 sync_dir，没有调用 prepare。原 wire_tests ELF 仅作为旧证据读回。

## 2. 原 H1、51 成员与保全 ELF

入口 71–149 行把原 H 固定为 1a2b2a8ac03-d253-2fece / c70a368f17e1a68d89b5bf806709db0f2bd77629a585a85866089314e3b5372c，exit 1；原首错必须是 actual_expected_exit。原 RESULT 与 MANIFEST 原字 SHA 分别为 143610a528186447625bd67ba2e15c06dc95efece6fbd09062ece23185f7d514、8a6c41b56614e437df402cf0b8de63fa0da6f39784fd935ba82f53faa5aad2ed。

独立核对八个原 receipt 的原 JSON 子串及完整 SHA：返回码恰为 0,0,0,0,0,0,0,1。首七条 complete，末条未 complete；四生命周期例通过不改变 original_science_quality_passed=false。原 51 个成员总 7,483,415 B，由 43 个普通文件及 8 个 checkpoint 名称构成。入口完整读这些成员和原 MANIFEST，末尾再次核对。

inference 保全件为 2,741,128 B / 43353ed391d7df2ed0941caeac563cd567cedc39240ab0d438a079685f508585；wire_tests 为 3,512,824 B / 6bca1e066838a5b6fa1eb2cbd3bbf31f39c8a59b4ba75b734c5edc2135144130。两件均必须是原 retained path、原完整 metadata、nlink=1、0755。该 runner 不借用可能已消失的 Cargo target 产物，也不重新构建它们。

cases 96–138 行保留原 checkpoint 窄门：正常发布的两个固定名字须完整九字段 metadata 相等且 nlink=2；旧 persistence_failure 的独立冲突文件只接受原固定字节。没有将普通文件的单链接门普遍放宽。既有 POSIX 时间点检查不构成对所有外部并发写入者的排除证明，本包没有作此声称。

## 3. pair256 来源独立核对

原 producer 976f06e8 的 199–201 行将 states[512:1024] 送入 _decode；93–98 行把局部 i 写作 FIT.risk_training_head_outputs[].digit。因此 FIT 第一项 digit=0、stop=4 确实是 global512，即原 fit pair256 的左侧。

独立核对如下固定数据，不重新计算任何 head：

1. 原 INFERENCE.critic_fit[256] 等于 teacher512/513 的两组完整 16 字节；raw32 SHA 为 1b9e8923bb3109f2d5b10961a5cbc02149519450a513f84516e42eefed4a649c。
2. 新参考的十个 left_scores_f64_le 与原 FIT 第一记录及旧参考的十词逐字相同。新参考没有用失败 native 的左分数替换预期。
3. teacher512 的 stop4 已付费状态中，24 个 sum 字均为可精确除以 8 的正规 F32。只做指数减 3 的保存字代数并追加原 24 个 last 字，所得 48 字完全等于新参考。
4. 新 right_original_f32 的十字及 class6 完全等于 teacher513 已付费 stop8；新预期类为 [0,6]。

这是已知局部/全局索引错接的修正，保留旧 pair0 参考及失败实际；不是前瞻样本选择，也不证明其他输入逐字等价或质量改善。teacher_06 全 767790 B 大片本轮未重取；本轮直接读取固定发表的两个完整行、原 INFERENCE/FIT 和原 producer。完整片与行的来源闭合仍沿 Root 已接受的 teacher 原件。

## 4. 新 parity 的接受与失败前缀

cases 140–176 行同时绑定完整参考 SHA、原模型 10664 B、HEADS 14168 B、两原输入、deadline/tail 和局部/全局索引；packet 没有 label、FIT 或 RISK。cases 178–245 行要求：

- 同次 stdin 身份、两个同线程 FENV 记录、控制位相同与 sticky 位单列；
- 正常原模型加载和 HEADS-only 加载账；
- 48 feature F32 字、10 left F64 字、10 原 paid-right F32 字和两类严格一致；
- 原 Fixed(2) 完整 4/8 两路、paid_mask=3、held=0、十五坐标逐项守恒、原两 paid Emit；
- 原 baseline 先完整持久化且 token、两固定文件 full pin/metadata 与 native receipt 相接，随后才有新左 head；
- 无 optional_error、无 stderr、无虚构 physical cost、quality 或 delivery。

异常保存 parity 的 incomplete/first_error；Owner 尚未正常返回时尝试保留有界原 stdout pin。入口 248–284 行独立执行源、输入、runtime、workspace、旧/新 checkpoint 及 tmp 的尾核，任何尾核或 cleanup 错误都取消 passed。

worker_checks 69–72 行从磁盘重新解析 receipt，OBSERVED 保存该独立对象；它不是 Meter.report 的可变 samples 列表别名。后续 disk_after 采样不会改变已经存入 OBSERVED 的 receipt。310–315 行再次核完整 receipt/stream/input pins。

RESULT 写出后仍可能遇到清单/读回/关闭错误。此时外层输出 late_error 并退出 1；不能仅用较早 RESULT.passed 接受。最终接受还必须取得本次新 H exit0、完整终态/双 EOF、完整 MANIFEST 及原件。EXECUTION_CONTRACT 最末段的 “original H's exit0” 指代有歧义；本报告按 PLAN.acceptance 与代码唯一可执行规则明确为“本次新 parity H0”，旧 H1 永远不改写。

## 5. 有限预算、源映射与尚待实际

12 个新源文件（含 freeze）共 138921 B，map 与 freeze/plan/request 完整一致；AUTH 的批准、发表与两项 Root 审阅字段仍待 Root 填。新输出根必须不存在，仅写 parity_run_v2 与其私有 tmp/checkpoint。原 qualification_v1、workspace、vendor、target、保全 ELF 和旧记录均不请求写入。

运行前后完整核 31 个原外部输入（2,326,690 B）、196 个 workspace 文件（2,136,696 B）及 97 个 compiler/runtime 对象。两遍对象负载合计 1,275,886,842 B；snapshot 不执行 compiler。原大纳秒 metadata 在执行端由 Python 从原 RESULT 精确解析，未嵌入经 JS Number 舍入的副本。

拟议 H/work/final 为 300/240/280 s，Owner 90 s，native 60000/1000 ms；2 GiB MemoryMax 与 CPU200 是请求上限，非已测占用/充分耗时。原 Reader 8 GiB 是其 returned-byte 账，200000 calls；Owner stdout 另从该容量预留 1 MiB。16 MiB 是 byte helper 写账，Owner 流和 native checkpoint 还有各自固定边界，不能据此声称所有系统 I/O 都逐调用计量。九个最终文件帽合计 9,904,128 B，小于 32 MiB 输出根逻辑盘帽。旧 Meter 上限96遍保留。所有帽表示有界拒绝条件，不证明当前宿主一定完成。

新科学工作仅为 1 次原模型加载、2 begin、12 point、2 原 paid Emit、1 次新 stop4 左 head、0 risk、0 fit。原十五维与新增二十一维费用并列，不换效用尺度。新质量增益、物理价格、外部 delivery 均为空；一个 fit 输入的数值 parity 不替代外部域比较，不证明动态 actor 胜出。

## 审阅产物

AUDIT_DATA.json 保存全部读取 pin、首末一致记录、两文件 exact patch 统计、74 项独立静态绑定核对和八份原 receipt 的 raw-subtree SHA。本次没有改任何候选源，也没有请求扩大资格家族。

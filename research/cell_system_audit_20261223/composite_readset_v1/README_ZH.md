# 固定 Sparse + MEM 组合读集的实际消费资格

状态：V7 功能门、一次原生资格、独立原件检查、限定修复、范围恢复、格式化和原包收集已完成。最终 36 源已由主代理独立审查，并以 13 个提交发布于 `79744739890e7f8c48455d95602b6e18e09a2fe1`（tree `ebd80d1ddd2f0b4f5bc0548101ce7910c81252bf`）；远端分支已回读确认。基线为 `ef28ec33229ae57aeae60a04e986197756711277`。没有执行格式化后的测试或 native。

## 本片新增的真实出口

同一个 CJ04 owner 的一个 Sparse 当前完成态和一个持久 first/latest MEM 当前完成态，可以作为同一有界读集进入 Agentd 的 V3 typed stage，继续使用既有 canonical runner 和独立 selected evaluator。两成员必须属于同一真实 agent/run/principal、不同 cell_id；host 分别验证两个 scope。两项原生产 operation/request 保持原身份，新 read-use 单独绑定本次上下文、模板、候选、原全局 anchor 和不可续期的绝对截止点。

owner 先在借用材料上检查可变长字段及完整状态，再复制一次读集；评分前后以借用方式复核原全量材料和同一独立 witness。任何目标 pending、旧 revision、字段替换、原上下文失配或全局 head 变化均会拒绝，不会追赶到更晚的状态后仍称同一次读取。另一 partition 的合法 append 也会使原全局 anchor 失效。这个保守合同保持当前正确性，同时限制了活性；本片没有引入 scope-specific currentness 或两状态原子写事务。

现有 CJ03/CJ04、HPTAMP01/HPTAMR01 和 Sparse V1 编码含义不变。冷打开执行原恢复验证；普通读集接口不重放历史、不派发 native，也不是任意外部磁盘篡改的持续扫描器。

## 已发生的执行与继承范围

| 门 | 结果 | 来源 |
|---|---|---|
| Neuron 全 crate | 373 PASS，0 skip | V6 原实际执行；V7 依据原 Neuron/Cargo/features/support 全等及新增配置不匹配而显式继承，新增执行数 0 |
| Agentd 组合定向 | 12 PASS，361 skip | V6 原实际执行；V7 保留原 job/source/log，新增执行数 0 |
| V7 三项回归 | 3 PASS，370 skip | ScopeSwitch 和两项真实 rolling fleet 场景；实际新执行，retries 0 |
| V7 Agentd 全 crate | 365 PASS，8 skip | 实际新执行；包含该 12 项组合测试和三项回归，不重复相加为独立覆盖 |
| V7 Bellman 全 crate | 65 PASS，0 skip | 合并主线后在当前锁文件下的新执行，不借用旧 65 项历史结果 |
| V7 显式 native 单例 | 1 PASS，372 skip | 一次实际执行，12 个 Rust 子进程、20 个 HIA `f0` 调用 |
| 独立原件检查 | PASS | 读取同一次产物，新增 Rust/native 执行均为 0 |

V7 source manifest 为 `167e6b540a3231f76323740f7fdf4e9212e00c6ae9e4e407412fb1eb6c33eb38`，36 个显式源码/配置路径；18 个执行附属文件的 manifest 为 `a94a46ec5dafc90b32e9c7b5f15100f987f9f2f5ce7bfa965d965bcd0e2fcddd`。其中 Nextest 配置由原 unchanged-support 提升为第 36 个受身份校验约束的路径，没有删除守卫。

旧 CLI 仅作为现有 process tests 的 fixture：P1 V3、基线 `b6113f52681674272d70dad36bacda76f2aa50ab`、Matrix SDK 0.19.1、原锁 SHA `7fb40fdd6a468b3fde0dd359b1740ffa945fcc8f2f5149e045102ed8cae2119a`。二进制为 1,456,851,760 B，SHA `e5fef817e6a4e65aeaa8134a706d78d5fc980c549ba98241b6ebd8d1812a96aa`。它不是当前组合头或新锁文件构建的 CLI。原生组合资格使用另一个当次实际 Agentd test binary，其完整身份在 `NATIVE_EXECUTION_IDENTITY_V1.json`。

## 四个原生案例

每个独立 journal 的生产进程执行一次空 MEM 的 WRITE 宏：first WRITE、latest RESET、latest WRITE、READ first、READ latest，实际共 5 次 f0。随后生产进程退出，新的冷消费进程打开同一 journal 并消费一次；该进程再退出，另一个冷重复进程再消费一次。冷进程不构造 native port，并移除 bridge/library 环境变量。

| 案例 | Sparse activation | MEM first/latest | 实际选择 |
|---|---:|---:|---|
| sparse_low | Q24/4 | Q24/2、Q24/2 | `action.read.alternate` |
| sparse_high | 3×Q24/4 | Q24/2、Q24/2 | `action.read` |
| mem_low | Q24/2 | Q24/4、Q24/4 | `action.read.alternate` |
| mem_high | Q24/2 | 3×Q24/4、3×Q24/4 | `action.read` |

两项 Sparse 对照改变了原 observation（1 与 3），不是完全相同观察下的随机模型比较。两项 MEM 对照保持 Sparse 数值固定。评分器从真实读集读数：候选 A 的置信度为 Sparse 与 first/latest 均值的均值，候选 B 为其补值；预期最终 action 没有作为评分器输入。其他 policy/template/candidate/assignment 结构保持冻结。实际 selector 的结果随后进入独立 selected evaluator 与当前上下文绑定。

4 个生产进程共 20 次 f0，8 个冷消费进程共 0 次；12 个子进程均实际正常退出。重复消费保持原状态、policy、上下文和选择一致，但 evaluator 使用独立 wall-clock fixture，因此两次 evaluation digest 不必相同；全部原 digest 都保留，不能称整个 evaluation receipt 字节幂等。

独立检查器没有导入被测 Rust、原生 wrapper 或生产状态转移函数。它从原 68/68/88-byte 帧按字面 first/latest 原语核对返回值、计数、journal 与 witness 链、完整读集和上下文绑定、模板/assignment/评分及实际选择。CHECK SHA 为 `0921ec4f7f1a1b2addd08ea941c0cd82c11972d446afffaabbd8ce5c50d812ea`，它对当次原件报告 PASS，并明确 `new_execution=false`。这是功能资格和来源绑定，不是机器码认证。

## 时钟与资源的准确边界

Linux 资格使用既有 rustix 1.1.4 的安全 `CLOCK_MONOTONIC` API，保留 clock kind、boot_id、当前 thread time namespace、原秒/纳秒和微秒上取整值。原绝对 deadline 在生产时固定；所有冷进程保留该 D，不刷新窗口。worker 在 provider 调用前取 Instant，使用原剩余量映射私有到期点；该保守结论依赖可信 provider 与本平台 Instant 同推进语义。没有进行真实 suspend、电源操作或恶意时钟认证。

query 最大合法逻辑材料为 1,480 B，读集为 53,615 B，分别低于 2 KiB 和 128 KiB 上限。计数是逐字段的逻辑 representation，不是 RSS/分配器容量；owner 历史、冷恢复、临时 digest、模板和 scorer 副本另有成本，不能说整个系统占用小于 128 KiB。

scorer 是可信 host 组件。接口不向 scorer 转授 journal/native/control port，但任意实现仍可能自行持有外部 handle；没有语言级纯函数或自动终止保证。超时不会在 worker 尚未物理返回时提前释放 permit，但这也不是任意负载下的无饥饿保证。

## 原始失败没有被覆盖

V1 的测试宏解析失败、V2 的最大形状 fixture 配置错误、V3 的稀疏 checkout 缺 MODULES.json、V4 的 JSON 表达式分组错误、V5 的测试 helper 可见性错误，均保留原 source、日志、退出状态和分母。修正没有关闭生产校验、放宽断言或自动重跑 native。

V6 完整 Agentd 曾出现两项失败，实际为 363 PASS/2 FAIL/8 skip。一项 ScopeSwitch 测试替身未计入新的只读 preflight，所以在预期的旧消费边界前已经拒绝；V7 只让它前两次返回原期望 scope，保留其 post-commit foreign-output 拒绝和真实 capture 断言。

另一项 rolling-upgrade 的后代进程返回 unsuccessful/无 exit code。一次独立诊断保留原断言和超时，仅临时打印 before/after 完整快照；该次正常退出并通过，但不能据此认定原失败原因。静态盘点确认两个场景使用的进程内 Semaphore 无法在 Nextest 两个进程之间互斥；V7 增加只匹配该 integration binary 的共享 test group，恢复原注释的跨场景互斥意图。V7 的三项回归和完整 Agentd 实际通过；结论仅为调度隔离缺口得到修复，原失败的竞争因果仍未证明。临时诊断的 14 行没有进入产品源码。

## 没有由本片完成的目标

本片提供一个实际可消费的两状态组合出口。Sparse 模型、两值评分器和部分签名路径仍是明确 fixture，MEM 才使用冻结的真实 HIA native 库。默认生产 provider/scorer 安装、自动 H/W/R 控制、动态图 catalog 迁移、七谱系联合事务或学习、匹配预算的任务收益、未参与选择的数据上的泛化，以及系统自行提出并采纳改进的 RSI，均不能从这些结果推导为已完成。


## 最终修复、格式及两个原包

scoped `just fix -p codex-hepta-neuron -p codex-hepta-agentd --locked` 实际 exit 0，用时 494.443 s。其外层范围守卫因两个 baseline 自动改动而 exit 1；完整原失败保留。经过独立审查，两个范围外文件的原 Git blob、after、精确 patch 均封存，再只恢复这两个 baseline，并通过所有 36 post-fix 源、完整 support、旧 CLI 和 dirty scope 守卫。没有再次运行 fix。

本片唯一 Clippy 变化是测试中的 `original_query.clone()` 改成移动该最后使用的变量，其余 35 源 fix 后原字节不变。随后 `just fmt` exit 0（0.559 s），`git diff --check` exit 0。最终差异有 99 个 hunk：12 文件 post-fix 到 final 字节相同，13 文件仅空白/尾逗号/连续 import 排序，11 文件另外含逐项读过的单表达式块或模块排序。具体分类和完整限制在根目录 `COMPOSITE_FINAL_FORMAT_REVIEW_V7.md` 与 `FINAL_FORMAT_REVIEW_V7.json`；不是以自制词法工具代替 Rust 编译或声称格式后重新测试。

| 原始包 | 字节数 | 成员 | SHA256 |
|---|---:|---:|---|
| `FINAL_SOURCE_V7.tar.gz` | 171,375 | 40（36 源 + 4 交付文件） | `cd3fe2d0de01b7d874b38e908e8024f08afa95771c28452c97627b21893c8348` |
| `RAW_EVIDENCE_V7.tar.gz` | 4,049,049 | 810 | `4967953c069036158ce7d82fb38280208da5f88b19bcb0184a4d6883767c6cef` |

最终源 manifest 为 `4723bffc7dcf53d636839de9d384b5e6ff7e107d52cd98399ca7ec4873295359`。原 raw manifest 为 `28563eb0e0c110c89949cd4231d8ec5263be766fac131e6f0dfaebf53ed65a48`；本地通过 62 个版本固定的 64 KiB 分块取回完整包，核全部 810 成员及 36 个跨包最终源一致，解包总字节为 14,749,636。`RAW_COLLECTION_CHECK_V7.json` 记录本地收集结果。

外层收集进程终态、传输/本地检查和后续独立审查是在原包产生后形成，分别保存，不回写原 tar 或其文件表。原包里的文件身份和失败记录不会因为后续报告修订而被替换。重 Rust/共享 target 已释放，剩余工作只有独立发布与另行批准的新切片。

## 发布后的独立原件复核

主代理重新核对完整 810 成员、两个包之间的 36 份最终源码、原始四项 V7 执行日志及双 baseline 恢复，并阅读词法差异及 99 hunk 分类。读取同一次产物的 checker 再次核实全部 20 个 MEM f0 帧、12 个原始子进程、8 个零调用冷消费、原 deadline 与四组实际选择；新增 Rust、native、科学执行均为 0。第一次 root 日志解析器在 Bellman 显式 `0 skipped` 文本上拒绝，修正为整数比较后读取同一日志，原测试结果没有改变。

本次代码父提交 `231234fac8869abf7f0dfbfc781faf0a6b7539d8` 已包含 MEM 主机闭环与 CI 修复，和本片 36 路径没有交集。组件原始验证基线仍是 ef28，新的同提交 CLI 构建与真实 App Server 核查另行冻结执行，不把历史 CLI 当成当前产物。最终分支的完整 CI 尚待观察。

## 附件传输恢复状态

发布时本地执行环境离线。完整原始 raw 包的 8 个有序字节分片、最终 36 源包、完整差异和人工格式审阅说明均已通过现有远端副本取回，并核对原身份；没有重跑测试或 native。仅本地生成的可选 `ROOT_REVIEW_DETAILS_V1.tar.gz` 尚未取回，因此此目录没有该文件，也不提供其不存在的下载链接。两份逐 hunk/词法分类 JSON 的原身份保留在 `RECOVERY_NOTICE_V1.json`，可用性明确为未附；人工审阅说明与 `ROOT_ARTIFACT_REVIEW_V7.json` 的摘要已附。原报告中提及的本地细粒度 JSON 路径应结合这份恢复说明阅读。原始执行包内容未改写。

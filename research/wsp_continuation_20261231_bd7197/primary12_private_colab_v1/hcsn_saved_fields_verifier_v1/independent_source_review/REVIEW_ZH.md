# HCSN 两份保存字段 verifier 独立源审

## 结论与范围

**PASS，仅针对冻结源码。** 已完整读取七个正式 Python 源文件、证明、协议、输入要求、准入模板与相关历史源。28 个 Git 原件共 214170 字节逐项核同，SOURCE_FREEZE 的 26 个绑定全部一致，未发现剩余源级阻断。

源码树为 fcffa849e971f3f92223b9c1647d3856b3239cdf；冻结 SHA256 为 cf6ce9e887a4f5a174833ca8112d1bdd0f051252032c08d45686bb77f798601f；worker SHA256 为 8cb35c55bbca9a16f7aa26dbb15ca8762970f95e05b38f84d64196ede1f09fd9。全部来源逐文件列在 SOURCE_BINDINGS.json。

实际 metadata、输入恢复与保存字段验收仍由 Root 单独派发。本审查没有导入或执行目标源、读取 17 件私有输入数值、运行 RNE/路径/solver/C.score/模型/SDK/VM/native。散列、源码文本比较及审查归档属于元数据工作。作者已有 AST/compile-only 记录原样保留，本审查没有重做。

## 旧 FAILED 与新任务

原 r2 总状态保持 FAILED / RUNTIME_AFTER_UNCHANGED。新源固定绑定原 failure、worker intended exit 1、outer return 1、旧 freeze 和 25 条 journal。两个字段在旧失败前保存，不意味着旧任务成功；新成功只可能是新 namespace 对两份既有 payload 的独立结果。

两个旧 τ=1 的 TRIAL_RETURN 行逐字复制，保留失败行索引、预算 slack 和完整 slack 序列摘要。旧任务未保存 τ=1 的全部逐行 slack，新源不补造、不重新舍入或重放路径。旧 after-runtime 缺件也不补造。cp437 是源级可定位的 preload 遗漏，尚不足以证明全部历史故障原因。

## 原字与完整 379 行

17 件输入共 3742830 字节，角色与每件 bytes/SHA 固定。历史档案成员会做字节、CRC 与记录链核验，不重新解码 TRAIN 数值或标签，不计算 RMS、不构造 domain。

parent/current 与两个字段共解码 384 个 F32 字。正规数、次正规数与两种零按格式还原为精确 Fraction，exponent=255 拒绝；算术零合并不丢弃原字零符号。旧前 24 列的两行共 48 字与 current 逐字相同。

posterior 的四字位置 (24+2j,25+2j,72+2j,73+2j) 必须具有 (−t,t,t,−t)、t≥0 的结构，有效系数 a=2t。幅值不变时保留全部四个原字；幅值改变时才允许声明的 canonical 符号布局。其余位置不允许改变，也不生成新 payload。

每个对象检查 379 行：12 非负、1 原 parent 预算、354 原 TRAIN 保护、12 有限 halfword hull。原名称、顺序、row_id、原索引、role、sign 和两条 wrong-sign 保护行均保留。anchor 的 379 个重算 slack 与保存独立审计一致；两个字段各 379 个与原 physical report 的精确值一致且非负，共 1137 行。新实现以前向累加计算，不调用旧 physical checker 的反向函数。

保存 selection 仅用于固定目标标签、字、有效点、修改位置、payload SHA、slack 序列 SHA 与预算闭合，不作为再次选择接口。原连续最优点不重新做 KKT 算术。

## 目标单位与原 parent

历史原构造 source 的定义是 cost_j=S_even+S_odd，H_j=(S_even²+S_odd²)/2。新验收沿用保存域的相同 cost、H、old_cost：

- posterior 差分 L1 为 L(a)=Σ cost_j a_j；
- 完整原 parent L1 为 old_cost+L(a)，对应预算 slack 4−old_cost−L(a)；
- 原 QP 半二次目标为 Q(a)=½Σ H_j a_j²；
- 两行实际 posterior 矩阵的加权平方为 P(a)=Σ H_j a_j²=2Q(a)。

二倍关系正确。old_cost 不归零、不重锚；P 不包含旧前部平方成本，也不是全模型范数。原定义全文来自 history/original_primary12_algebra.py，blob 4e4436e3fc6d43cd90cf13d5e58c44da827592e9。

三个固定对象各读一次 L、Q，再记录 P=2Q；两个字段分别给相对 anchor 的精确差与 LOWER/EQUAL/HIGHER。目标下降不是隐藏验收门，较高也应如实报告；没有重选字段、缩小 τ 或优化器入口。新值不是 NDU、ACT 或消费者质量改进证据。

## 有限规模与来源对照

成功路径源码账为 4964 个约分域有理数、384 个 F32 解码、1137 行、13644 个行乘、14781 个行加。有效系数另有 36 乘；三个目标读数合计 108 乘、72 加、3 除；物理单位缩放 3 乘、目标差 6 次、parent 预算 3 加与 3 减。

输入上限 4096 位，当前表达式的保守界低于 110000 位，小于 131072 位工作上限。它不证明任意输入都能在秒数预算内完成，也不逐项枚举 Fraction 内部整数/gcd 操作。中断时 completed 是已返回前缀；资源或收尾失败不意味着字段数学不可行。

六个 domain-reader 函数体与旧源逐字相同。arithmetic 整文件仅收紧 5017→4964 与两处 50407→1137；outer 整文件仅更改 execution_id 和两个 schema。独立机械文本比较与原件散列见 STATIC_BYTE_COMPARISONS.json。

## Runtime 与生命周期

cp437 在 metadata 和实际验收的 baseline 前显式预载，固定 34564 字节及 SHA；UTF-8 也预载。观察范围是解释器、已加载 module origins 与 /proc/self/maps 的实际文件，任务源单列；不是整个 OS/loader 闭包，也不是防并发替换的原子快照。

验收后先持久写 RUNTIME_AFTER.private.json，再写 RUNTIME_DIFF.private.json，最后才断言前后相等。受控失败且已有 baseline 时，原收尾窗口内最多尝试一次 capture；失败则保留可写的 failure/prefix，不重试、不延时。突然终止不能保证完整 capture。

Popen→CHILD 登记和 waitpid→REAPED 登记均屏蔽 ALRM/XCPU/TERM；child 安装 handler 与资源限额后解除同集合。WNOWAIT 保留身份，PGID 清理先于 direct waitpid/reap。最终日志上限在退出、flush/fsync 后检查。

资源保持 parent CPU 1/2 秒、child 39/40 秒，合计 40/42 秒；AS 128/384 MiB，合计 512 MiB，一个 CPU。work50、child alarm52；Root 必须真正绑定 TERM55/KILL1。Python alarm 不冒充 OS watchdog；源码也可能因资源不足而如实失败。

原始文件、outer、STORE ZIP、receipt 合计最多 64 件/3 MiB，单件及 ZIP 各 2 MiB。receipt 写入后再核最终数量/字节。源码检查预计 ZIP 长度和摘要，本审查不虚称尚未生成的归档或额外全成员 CRC 扫描已通过。archive 失败即使发生在内部成功之后也使 outer 失败；完整原目录前缀仍须收集。

## 实际准入仍待 Root

Root 须核新的 source materialization、17 件输入的现存路径/原字、fresh metadata 与真实外层退出，再将此审查、worker、config、metadata 和外层限额身份写入新 admission。模板仍 false。

最终成功须同时满足源/输入/runtime 后核、child 退出0与reap、日志上限、清单闭包、归档与最终 cap、authoritative 外层退出0。OBSERVATION.success_before_archive 或内部 RESULT 单独不足以通过。旧 FAILED、EWMA 状态、实际 F64 消费者与未知完整收益范围均不升级。

# HCSN 固定 KKT→F32 路径 r2：独立源码审查

## 结论与身份

源码审查 PASS，可进入 Root 实际元数据阶段。scientific_execution_admitted=false；没有运行目标、病例、数学函数或消费者。绑定 private-ci tree e73879e34da27857d7a786ece32683b7a53945ea，freeze 4,909 B / e071ee8d77668f7924010867a0906240801bb21928f29e51195a7cd3c58acd75。

已逐字核对 31 个成员、171,824 B，29 项冻结绑定共 160,013 B。不变文件使用已经实读的 v1 原字；r2 新字节从不可变 Git blob 取回。四个函数段与原 basis 文本及原段 SHA 相同，saved_custody 全文件相同。详细逐文件表见 BYTE_CLOSURE.json。

## v1 阻断已保留，r2 最小修复通过

v1 安装了 TERM 紧急退出处理，却只在 Popen→CHILD 和 waitpid→REAPED 临界段屏蔽 ALRM/XCPU，可能漏清新 PGID 或在 reap 后使用旧 PID。r2 在两处均加 TERM；worker 安装 TERM→143 后解除同一三信号集合的继承屏蔽。独立逆向替换核实两个完整文件只有这些改动。数学、shared、输入、预算不变。旧 v1 仍是未执行源码，不能记成原实验失败。

## 来源和完整保护域

六原输入 3,229,535 B。原失败包及其 223 条 journal 保持失败；固定读取 HCSN_DOMAIN 第 53 条和 L1 115/118、L2 213/216 两个预声明终点/摘要。前一 saved-only 实际审计的 1,186 条链、结果与外部成功观察均受字节绑定。不会导入 archive 原程序、重跑 KKT/objective 或由 TRAIN 重构域。

379 行为非负12、原 parent 预算1、原 TRAIN 保护354、有限 F32 上界12；错误符号历史行 24220104、24220105 仍在。current 只作插值起点，预算保持原 zero-posterior parent 的 weighted L1≤4。保存域的字节链不冒充一次新的 raw-TRAIN→域独立认证。

预检对 anchor 与两个点各算全部379 slack，要求与原保存精确 slack 相同且非负。每目标最多 tau=1,1/2,…,2^-62 共63个正步，再显式完整原字回退。每次检查全部379行，返回首个通过点，允许它仍在原字平台，不做质量择优。

## RNE、字节与数学边界

有效系数 a=2h 的有限上界是 (2^24−1)·2^105。检查过的端点在 half 空间凸插值仍处于有限非负 F32 范围。原 nearest/even 函数用精确 Fraction 与单调正词二分；次正规、零、最大词和 ties-to-even 沿固定定义处理，不用 float cast。

字段为 little-endian F32 的2×48，共384 B。旧48词所在 [0,96) 与 [192,288) 必须原字相同。改变后验坐标才写两行 [-w,+w]、[+w,-w]。原 half 的 -0 用零 magnitude 作比较；若所选 magnitude 不变，四个原始词全部保留其零符号。全部半字未变须返回完整原384 B。

最终检查另行解码96词的 sign/exponent/mantissa，确认有限、居中、写集和旧词身份，再以逆序精确点积检查全部379行。输出仅写隔离新文件，不修改原字段/服务。没有实际 F64 C.score、概率、Brier、ACT、NDU 或金融收益资格。

精确输入4,988个 rational；输入4096 bit、a/2最多4097 bit、工作131072 bit。12乘积加常数的保守分母包络及求和进位在该工作界内。超时、位宽、内存、输出失败表示未完成，不表示域不可行。L2 原保存目标是物理 posterior weighted L2平方的一半；本流程不重算目标。

| 逻辑项目 | 上限/固定数量 |
|---|---:|
| 目标 / trial | 2 / 最多128 |
| 预检 / trial / 终检行 | 1137 / 最多48512 / 758 |
| 全行 / 稠密乘 / 稠密加 | 50407 / 604884 / 655291 |
| RNE / 二分比较 / 内部decode | 1512 / 46872 / 52920 |
| 独立物理词decode | 384 |

计数只覆盖显式逻辑调用，不覆盖 Fraction gcd、整数内部步骤、所有辅助表达式或标准库初始化。attempt 先记、completed 后记；硬退出时未返回工作为 UNKNOWN。有限路径可行不等于离散全域最优，也不保证非零编辑。

## 生命周期、预算与完整证据

单业务子进程；parent CPU1/2秒、AS128MiB；child39/40秒、AS384MiB，同一CPU，总软/硬40/42秒及AS512MiB。child50秒停止工作，52秒内部直退；55秒前观察实际退出，最多1秒清理。Root须绑定真正覆盖启动的外部TERM55/KILL1，Python闹钟不是OS watchdog。

正常/受控失败保留 WNOWAIT leader 身份，killpg 后直接 waitpid，在信号屏蔽内登记 reap。每次阶段create-only、禁止自动重试。硬退出/机器中断可能没有最终JSON或reap记录，不能由此前RESULT推成功。

stdout/stderr各64KiB并在reap后再查。单件2MiB、最多64件，raw+outer+STORE ZIP+receipt总3MiB。ZIP≤2MiB，预估准确头开销并留4096B receipt；最终复核整量。不删除失败原件。archive失败/缺失时收完整actual/outer目录与外部日志，而非只收ZIP。

source/input/runtime前后原字一致仍是最终门。运行库清单限加载文件、解释器及映射，不是完整OS或敌对FS边界。metadata_outer/OBSERVATION位于归档前，Root须另核真实outer exit0及最终归档/上限，不能把早期success_before_archive当完整成功。

## 后续实际门与保留范围

Root依序绑定外层/解释器/资源、物化r2与原六输入、实际metadata完整成功、source review和新admission，再至多一次science并保全完整前缀。此审查不签实际环境或候选。其他consumer、质量、fresh holdout、生产采用均需独立范围。

本次仅新增源码原字读取、metadata SHA/JSON核对、文本比较及静态推导。Python AST/compile/import、目标数学、数组、solver、模型、梯度、RNG、H process、SDK、VM、native与Git ref变更均为0。所有机器消费字段及完整输入/源哈希见 INDEPENDENT_SOURCE_REVIEW.json。

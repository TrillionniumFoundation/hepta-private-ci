# Native cash G+ 固定源码独立审阅

## 1. 结论与身份

结论：**CONDITIONAL_SOURCE_ADMISSION**，`must_fix=[]`。未发现阻止固定首次编译的确定源码错误；数学核、44 项输入登记、8 项保存变异在下列范围内成立。没有编译或运行候选、reader、数学函数、项目、H 或 Git，不把源码审阅写成 actual。

根源位于 `/workspace/library-files/hepta_private_ci_29c216_restored/native_cash_gplus_v1/source`。MF 为 1475 B，SHA256 `822b60fedb223580e7c20fe86502ac39ae0360a433dc939d7a6005d2d5230a0c`；9 payload 共 112495 B。全部 10 文件原字已保存，准确 pins 在 READSET.json。作者 root；独立审阅者 ndu_theory_resume。

全文已读 C、exact_saved.py、read_native_saved.py、make_inputs.py、RUN_STAGE.py、THEORY、README、完整 CASES/INPUT/MF。只做 Python AST 与字节/JSON/wire 元数据检查，没有调用被审函数。THEORY 所述 Rust 背景未重新读取，不计本 peer 的独立 Rust 审计。

## 2. 概率约束和全支持证明

正名义支持上令 d=q-p，去掉 q 非负约束，在 `Σd=0` 和 `Σd²/p+hτ²≤hβ²` 中作线性最小化。加权正交空间的目标方向为 `(sqrt(p)(v-m),-sqrt(h))`，Cauchy–Schwarz 给

\[
\tau_*=\beta/\sqrt{1+\sigma^2/h},\quad
q_i^*=p_i[1-\tau_*(v_i-m)],\quad
G_0=m+h\beta-\beta\sqrt{h(h+\sigma^2)}.
\]

该点总质量为 1、椭球恰饱和。若 v∈[l,u]、W=u-l 且 βW<1，则 τ*≤β，故 `q_i*/p_i≥1-βW>0`。候选属于原概率约束集，所以 G+=G0。β=0 时 q=p、τ=0、值为均值；p=0 坐标强制 q=0，C 与 reader 都仅使用正质量坐标。

严格盒条件只是充分条件。R11 的常数输入虽然不通过所声明大盒的证书，实际常数仍有合法 q=p；FULL_SUPPORT_UNPROVEN 不能解释为模型无解或真正最优概率必负。

原概率单纯形优化给全域单调、常数保持、现金平移、凹性、L∞ 非扩张。因此 [min,max] 收紧合法，不借 signed 公式声称无条件全域单调。

## 3. 数值、费用和独立最终界

稳定形式 `m-βσ²/(sqrt(1+σ²/h)+1)` 与上述值严格相同，避免大 h 时相近大项相减。固定 h/β 精确 dyadic；原有理子值/费用的 outward F64 转换保留在 CASES，并由 reader 再核。

子区间给 `G+(L)≤G+(v)≤G+(U)`；共同前置费用 [fL,fU] 的最终界是 `[G+(L)-fU,G+(U)-fL]`。逐原子随机后费应先并入子区间，不能用平均费代替。当前 endpoint 不扣共同费，最后一次 sub 才扣。

add/sub、四角 mul/div、跨零 square、sqrt 平方检查、intersect 已逐条核。中心化方差的依赖放大安全；非负性和 Popoviciu 上界收紧有效。reader 使用独立 pairwise 方差 `Σ(i<j)p_i p_j(v_i-v_j)²`。

令 a=m+hβ-f、z=β²h(h+σ²)，则最终值 a-sqrt(z)。下界 L 当且仅当 a-L≥0 且 (a-L)²≥z；上界 U 当且仅当 a-U≤0 或 (a-U)²≤z，β=0 也正确。两个 endpoint 和最终费用界均直接由原始矩证明，不仅依赖中间 trace。

reader 不重构 C 精确拓扑，也不把所有 literal 绑定到指定源位置；其资格是全部保存运算有效、指定矩包含和最终原方程成立，非编译器 refinement。signed-zero 只核数值等价。width≤最大 child width+fee width+1e-10 是实际接受门，不是所有合法输入的自动精度保证。

## 4. R14、15 项拒绝和 8 项变异

R14 的 lower word 为 -2+2^-52、upper=0、β=1/2，所以真实 βW=1-2^-53<1。width 向上一格成为 2，再乘 β 并向上一格成为 1+2^-52，margin 为负。因此登记 FULL_SUPPORT_UNPROVEN 正确，是保守准入失败，不能删除该案例或改成未验证的 signed 输出。此结论来自纸面相邻 F64 间距，没有执行数学程序。

| 原输入 | 确切触发 | 预期码 |
|---|---|---|
| R00/R01 | h=0 / β<0 | RISK_DOMAIN |
| R02/R03 | 非有限 h / 非有限 atom | NONFINITE |
| R04 | lower=upper | VALUE_DOMAIN |
| R05/R06 | 费用反序 / 负费用 | FEE_DOMAIN |
| R07/R08 | atom 反序 / 出盒 | ATOM_DOMAIN |
| R09/R10 | 总质量 0 / 超 1e9 | COUNT_MASS |
| R11/R14 | 无严格盒支持证书 | FULL_SUPPORT_UNPROVEN |
| R12/R13 | 0 / 17 atoms | ATOM_COUNT |

admit 顺序与全部登记相符。R13 低于 wire 的 32 atoms 上限，能形成 ATOM_COUNT 正式记录。固定 CASES 与完整 INPUT 一一对应，没有遗漏案例。

| 保存变异 | 非 no-op 及精确触发理由 | 预期码 |
|---|---|---|
| M00_float_id | 首节点整数 1 改 1.0 | JSON_NONINTEGER |
| M01_sequence | 首节点 1 改 2 | NODE_SEQUENCE |
| M02_mass | 首例真实总质量 1 改 2 | GUARD_BINDING |
| M03_product | 首例 β>0、width>0，product 改 0 | STRICT_FULL_SUPPORT |
| M04_sqrt | 首常数例 root 下端改为 1+2^-52，其平方超过 radicand 下端 | SQRT_SQUARED |
| M05_result_word | 首例约 -1/2 的结果下端改 0，与所引 value node 不同 | RESULT_WORDS |
| M06_incomplete | 删除唯一 complete 记录 | COMPLETE_EOF |
| M07_boolean_method | 整数 evaluation_method=0 改 false | INTEGER |

M04 还需避免先触发 NODE_INTERVAL。首常数例 mean 经相交精确为 -1/2；variance 的 subnormal 上界使 radicand 上端为 1+2^-52，sqrt 向外上端亦为 1+2^-52。变异下端等于该上端，随后才由平方门拒绝。实际仍应保全观察 code，不能用静态分析代替 actual。

每个 mutant 来源是完整原 trace 的独立深复制；重新按 sort_keys JSON 行编码。保存原 trace、完整 patch、完整 mutant SHA/bytes 和固定序列化源即可重建。不能说未改字段的行字节保持不变：全文件重编码会改变空格与键序。程序严格匹配预登记 code，任意其他 Rejected 或其他异常不算负例通过。

## 5. 固定结构预算

纸面计数：每个 endpoint 固定 26 节点，每个正质量 atom 加 12；共同费用末尾 3 节点。因此一例为 55+24m。29 正例共 94 个正质量 atom，预期总节点 3851；最大单例 439；完整 JSONL 预期 4028 行。此为源码结构计数，不是运行测量。固定行格式给小于 1 MiB 的保守 trace 界，低于 16 MiB 帽；不保证 reader 在时限内一定完成。

compile/native/reader child wait wall 分别 60/60/135 秒，CPU soft 45/45/120、hard 50/50/125 秒；AS 768/256/768 MiB，FSIZE16 MiB、NOFILE64、nice15、绑定一核。编译参数固定 C11、O2、禁 fast-math/FMA 收缩并保留 rounding-math；native 运行时核 binary64、nearest 和最小 subnormal。具体平台仍须所有保存端点实际通过。

## 6. 外层实际来源与关闭条件

RUN_STAGE 是受监督的小型 child wrapper，不是带不可延长 close-state 的完整独立 owner。以下能力边界须用于根端实际准入：

1. 内部 MF 是自描述清单；根必须额外钉死 822b60 全身份并保存外部命令、exit、完整 stdout/stderr 和 PROCESS pin，不能仅凭自洽目录认定已审 source。
2. wait timeout 从 Popen 返回后生效。Popen/preexec、前后源读取、fsync 和 PROCESS 写入不受完整 owner 绝对时间钟覆盖。外部 timeout 必须监督整个 wrapper；60/60/135 不应声称是从启动到最后原件的严格总时长。
3. 父 PROCESS/binary/native stdout 被完整读并前后复核 pin/token，但 parent JSON 使用普通 Python 相等（如 returncode==0），没有完整严格类型 schema，也不重读每份上游 stderr/外部原件。它不是独立历史 actual admission；只能消费根已由真实外部结果接回的父阶段。
4. source/out 隔离与 create-only 在写前执行，源码却未禁止 out 为 parent 的新子目录。因此根实际须用互不包含的 sibling 输出目录，避免污染旧父命名空间；正常登记路径不受影响。
5. 正常 child timeout 路径 TERM/KILL process group 后记录日志和 PROCESS。Popen、后置源复核、fsync 自身异常则不保证结构化 PROCESS/ERROR 一定生成；已有日志必须保留，缺失 PROCESS 不可算成功。文件 fsync/当前过程重读不等于已证明目录级崩溃耐久。
6. 编译器和解释器来自实际平台，不在 source MF 中。只能准入完整记录的该次平台，不能外推所有 libm/C 环境。

这些是使用条件，不是删减数学核或放宽保存门。若要 standalone owner，应另立身份后继；本 peer 不改 frozen source。根已确认使用外部 timeout 与独立 sibling stage，本审阅不包含其正在进行的实际结果。

## 7. 最终准入边界

新有限 G+ 核没有借旧 H-inverse、历史 20 案例或其他 runtime 的 PASS。根下一实际需按三阶段保存所有外部记录、完整原件、PROCESS 及 reader RESULT/MUTATIONS，逐条核 positive/reject/mutation code 后独立签 actual。

当前 peer 的 actual 为 null，0 compiler/native/reader/math/H/Git 调用。它只支持指定严格全支持域的数学和固定验证源码，不声称完成 564 节点控制、共享 W 梯度、真实生成质量或 HIA 实现。

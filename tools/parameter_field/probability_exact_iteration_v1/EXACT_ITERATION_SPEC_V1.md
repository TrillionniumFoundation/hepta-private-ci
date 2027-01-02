# 固定有理 fixture 的完整精确迭代 runner V1

状态：仅源码交付；作者未导入 runner 或依赖模块、未运行 fixture、未执行迭代或测试。
必须先由根代理冻结 runner、规格和 SOURCE_MANIFEST.json，再运行。
本版不移动分支、不改变任何原模块的预算、不选择新参数，也不访问模型数据。

## 1. 实际依赖与身份

仓库：TrillionniumFoundation/hepta-private-ci。

| 名称 | 固定提交 | 相对 source-root 的路径 | SHA256 |
|---|---|---|---|
| gap | ae0f9589a09936364599a79233cb7b26780880c2 | probability_gap_exact_v1/probability_gap_exact.py | 9d8ec573836ee9c8421df6f2017d3b1ad305fe86698ead9af01ae363c3a54c00 |
| waterfill | d2688d0dcd97878401f868305faf628870e79f3c | probability_waterfill_v1/waterfill_exact.py | a5ab58decd7075b787007296a1fd8abf663a15691b88c900c2ba8ed4f01bdecd |
| verifier | d2688d0dcd97878401f868305faf628870e79f3c | probability_waterfill_v1/verify_waterfill_exact.py | 9bc931e6da891149a832cd5022f6d91afb16706eb39e79d1f68083ba3c48e07c |

SOURCE_MANIFEST.json 另记录上述 Git blob、runner 与规格自身 SHA256。
命令行必须提供 manifest 的完整 SHA256，作为本次来源预期值。
父进程与子进程均检查实际文件字节；只有全部匹配才执行依赖。
子进程从已经核验的字节缓冲创建独立模块，不重新通过环境路径寻找同名 solver。
依赖源代码字节及全部数学预算保持不变；仅安装透明的调用日志包装。
Python 标准库是共享运行基础，不将此检查称为整个运行时、硬件或数据起源认证。
调用方声明的冻结 commit 不由 runner 联网认证；实际 SHA256 比较和输入绑定不等于来源真实性证明。

## 2. 两个固定 fixture

两例均使用 c=1/2、delta=1/10、精确有理数、0 起始类别编号。
所有 raw weights 之和恰为 1，因此 raw gap 与 mean gap 相同；程序仍使用明确的 mean gap 字段。

### A：单 basis

- gates=((1,),(1,))
- labels=(0,1)
- raw weights=(2/3,1/3)
- B0=((1/2,1/2),)
- mean gap epsilon=1/1000
- 最多 64 次更新，最多 65 次当前候选 gap 尝试
- 已分析的参考最优 B*=((2/3,1/3),)，只作参考，不是停止条件

### B：两 basis

- gates=((3/4,1/4),(1/4,3/4))
- labels=(0,1)
- raw weights=(1/2,1/2)
- B0=((1/2,1/2),(1/2,1/2))
- mean gap epsilon=1/100000
- 最多 16 次更新，最多 17 次当前候选 gap 尝试
- 已分析的参考最优 B*=((9/10,1/10),(1/10,9/10))，只作参考

不增加 fixture、不搜索参数、不增加更新次数、不调高数值预算。
本规格不预报任何 fixture 会通过、到达精确最优或首先遇到哪项预算。

## 3. 每轮唯一顺序

在 k 次已验证更新之后，对当前 B：

1. 调用 gap.recompute_candidate_gap(B,p,labels,raw_weights,delta)。
2. 检查报告 candidate_sha256 与当前 B 一致、W=1；保存本次 fresh gap、对应候选身份和 k。
3. 仅当这个当前候选的 mean gap<=epsilon 时，以 gap_passed 结束该例。
4. 若尚未通过且 k 已达到实用 cap，记录 practical_cap_reached_without_gap_pass，不再更新。
5. 否则把本次报告的 raw_candidate_counts 精确解码为 Fraction。
6. 调用 waterfill.probability_step(B,C_raw,c,delta)。
7. 调用原 waterfill.to_record 产生 verifier 所要求的精确 rational record。
8. 调用独立 verifier.verify_step(B,C_raw,c,delta,record)，要求 verified=true。
9. 从已经验证的 record 解码下一 B，并核对它与 producer 返回的 probabilities 完全相同。
10. 只有此时才增加 updates_completed；下一轮重新计算新候选统计。

不调用 conditional_count_gap 接口来替代真实重算。
更新后旧 counts 和旧 gap 均不能宣称属于新候选。
STATE.json 分别保存 current_candidate 与 last_fresh_gap 的候选身份和更新索引。
因此下一轮 gap 因输入位数预算拒绝时，不会把上一轮 gap 当作当前候选的通过证明。
被拒绝或未独立核验的候选不会计为完成更新。

## 4. 理论预算与本次实用上限

每例记录纯有理公式：

alpha=1-V*delta，
M_Q=2*alpha^2/((1-c)*delta^2)，
d_epsilon=min(epsilon^2/(2*M_Q),(1-c)*epsilon/2)，
A_upper=alpha/delta，
K_rat=floor(A_upper/d_epsilon)。

这是精确算法达到任意正 gap 容差的统一理论更新预算，不是本次要求跑满的工作量。
本次只运行预定的 64/16 次实用 cap，并受到原模块与 runner 资源预算共同限制。
位数拒绝或实用 cap 耗尽并不反驳实数定理，也不是收敛或成功停止。
不计算浮点 log；没有严格 NLL 数字或 observed NLL 单调性的运行声称。
通过当前精确 gap 门本身，就给出该固定有理目标的 epsilon 次优性充分界。
未通过的情况保留完整记录，不转而使用参考 B* 或理论预算强制接受。

## 5. 调用与成本记录

CALLS.jsonl 在原调用前写入并 fsync api_attempt，之后记录 api_returned 或 api_raised。
受观察的函数包括：

- gap.recompute_candidate_gap、gap._gradient_gap
- waterfill.probability_step、waterfill._solve、waterfill.to_record
- verifier.verify_step、verifier.row_check

包装不改变数值参数、算子、返回值或预算，不调用额外 row solver。
每个调用具有 call_id、parent_id、fixture、更新索引、阶段、实参、返回或异常资料。
记录输入/输出有理位数峰值、原报告预算、可取得的拒绝现场预算对象及整数边界局部变量。
ValueError、结构化 budget refusal、普通异常与中断不被转换成 gap 成功。
结构化拒绝字段直接保留，不额外调用拒绝对象的序列化 API。
每个调用记录 wall/CPU 纳秒；内外调用区间重叠，外层包括内部日志开销，禁止直接求和当作纯计算时间。
另记录日志序列化/IO、完整 worker、controller 与 child CPU 成本；这些是实际观察值，不是硬件指令计数或原生执行证明。

## 6. 资源、失败与持久回执

程序要求支持 resource 限额的系统，并以隔离 Python 子进程执行模块。
固定上限：worker wall 180 秒（父进程监督）、CPU 120 秒软限/125 秒硬限、地址空间 512 MiB。
单日志事件最多 2 MiB、累计调用日志最多 32 MiB；子进程单文件限额 32 MiB。
父进程启动 worker 前要求输出目录至少有 40 MiB 可用空间。
FINAL.json、STATE.json、EMERGENCY.json 各保留 64 KiB；JSON 后有空白填充，仍是有效 JSON。
输出目录必须全新；已有回执不覆盖。

STATE.json 使用替换式 checkpoint，包含最近完成的更新与最新 audit 计数。
父进程在运行前留下 starting/worker_running 回执，并在退出后核验源码仍相同。
超时先终止 worker，5 秒后仍未退出则杀死；父进程保留退出码、最近 checkpoint、stderr 与完整已落盘调用前缀。
可捕获中断、异常或预算拒绝都会产生未通过状态。
若控制器本身遭不可捕获终止或存储失效，只能保留此前已落盘证据；不得把 running/部分记录解释为成功终态。
日志失败单独记为 evidence_failure，不以数学返回值掩盖证据写入失败。
某例普通 ValueError 拒绝后，仍按预定顺序运行另一个独立 fixture；不重试原例或改变参数。
不可恢复异常或中断停止余下工作，未执行的部分不能计入完成量。

只有两个 fixture 都以当前 gap_passed 结束、所有必要核验和持久化完成、源码未变时，整体才以 gap_passed_both / exit 0 结束。
其他状态均为未通过或中断，保留原因。预算拒绝不是一个停止点成功。

## 7. 冻结后调用

把三个原文件按上表相对路径放入 source-root，保证字节不变。
runner、规格与 SOURCE_MANIFEST.json 位于同一目录。
根代理冻结后运行：

python run_exact_probability_iterations.py \
  --source-root <包含两个依赖子目录的路径> \
  --output-dir <全新输出目录> \
  --manifest-sha256 <本次SOURCE_MANIFEST.json的完整SHA256> \
  --frozen-commit <完整的runner冻结提交>

--worker 是内部参数，正常调用不要指定。
输出仅为固定手写有理 fixture 的功能/停止核验，不包含真实模型质量、exp/encoder 核验、来源认证或自动 PoN 权利。

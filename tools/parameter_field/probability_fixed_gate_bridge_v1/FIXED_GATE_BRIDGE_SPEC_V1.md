# 固定 Gaussian gates 的有界有限精度训练桥接 V1

状态：仅 source/static；作者未导入任何目标模块，未调用数值函数、运行 fixture 或执行训练。
本版由根代理在源码、规格、依赖和输入全部冻结后统一启动一次；已授权必要验证，不再另询问用户。
所有输入均为新手写合成功能 fixture，不读取 digits、validation/test 标签、模型数据或云端任务。
本版不修改 Gaussian reference、waterfill、dyadic 保存器、旧 gap 或任何 Chain profile。

## 1. 执行图与来源

新文件：bridge_exact_bounds.py、bridge_training.py、bridge_fixtures.py、run_fixed_gate_bridge_once.py。
每个新 Python 文件少于500行，不使用 __future__；只有 AST 静态解析，未 import 或 compile/run。
SOURCE_FREEZE.json 固定所有源字节和本规格，调用方必须传入其完整 SHA256。
已核验字节在 fresh worker 中以私有模块名载入，不从环境搜索同名模块。
私有名使用既有观察器支持的 _pft_probability_pinned_bridge_ 前缀；不修改其 serializer。
Python 标准库和运行平台仍是共享基础，这不是硬件执行或外部来源认证。

原样依赖共8份：
- Gaussian192 reference，SHA256 8d5ea677bb5702757ca280c67c0668d3a067557803f972ab89ff263f57c1433c。
- waterfill producer，SHA256 a5ab58decd7075b787007296a1fd8abf663a15691b88c900c2ba8ed4f01bdecd。
- waterfill verifier，SHA256 9bc931e6da891149a832cd5022f6d91afb16706eb39e79d1f68083ba3c48e07c。
- dyadic common，SHA256 390320be74b29e368b1857d5185d8bafbc8c27fba38c9ffa34885f6a92af0194。
- dyadic writer，SHA256 ccc63ba58abd21bc7d3cde62de079b192b15bbce5edd61b9948b2c4cf7dd2a82。
- dyadic verifier，SHA256 6610d30c8fe0f4639dddaacd6d60e308688832eeb65075ba72245152d38c8383。
- 已通过的 Stage1 v2 review_fix1 Journal，SHA256 16019150e529e0fc76b7be6ed01b6232012259e932195ba7a74abf6b252921e3。
- 同版 Storage，SHA256 7a4171314f24e2b86494a811a312485bfb6230062c3c2ac50ffcf3f79509da3f。

dyadic 的 Chain immutable blobs：common f14be706e5b3bbadfd3490c220383c8095057bee；
writer 7efec4bf04f0acb08ea6aace18fc6580b7171c89；verifier d0e91e115fa0649200f0bba39ca4ebd3a85765ee。
其保存/独立读取使用实际下界 ell=max(delta,c*parent)，实际保存 B 的 inner_gap，而非精确候选的零gap。
所有依赖保持原预算；旧128-bit gap 不参与本运行。

## 2. 固定数学范围

只更新固定 gates 的类别 simplex 读出 B。
centers、masses、width、xs 和 raw weights 都是 reference 接受的 exact dyadic Fraction。
共同域：K≤64、d≤32、V≤32、K×V≤256、全局 N≤256、storage p≤53。
本轮全部 fixture 使用 p=53、c=1/2、delta=1/8、width=1、masses=1。
parent 与每个实际保存 B 精确 simplex、位于共同网格、满足delta floor；下一 B≥c*parent。
不存在 encoder 训练、gate 参数更新、SVD、QR、神经 backprop 或真实质量评测。

初版 shards 必须按 canonical row index 连续覆盖一次，不重复、不遗漏；合并后只调用一次 reference_counts。
每轮用当前实际保存 B 重算 posterior 和 raw count 区间。
reference API 返回的 mean 已以同一全局 W 归一；本桥接使用 raw 区间，绝不合并 shard mean。
一个 row 的零近似计数由全局 M 判定，直接保留已验证父网格行，不要求 quantizer 幂等。
近似零计数不是“真实 posterior 零”的声明；其误差仍由 E_r 支付。

## 3. 五个预定 fixture

| 名称 | basis/输入 | raw labels/weights | epsilon | 更新cap | 预定期待状态 |
|---|---|---|---|---:|---|
| one_basis | center0；x=(0,0,0)；B=(1/2,1/2) | y=(0,0,1)，w=(1,1,1)；shards=(0,1)/(2) | 1/128 | 32 | gap_passed |
| two_basis | centers=(-1,+1)；x=(-1,+1)；两行B均(1/2,1/2) | y=(0,1)，w=(1,1)；shards=(0)/(1) | 1/128 | 32 | gap_passed |
| zero_weight | 同one_basis | y不变，w=(0,0,0) | 1/128 | 0 | zero_weight_noop |
| precision_inconclusive | 同two_basis | 同two_basis | 1/2^220 | 1 | inconclusive_count_precision |
| reference_budget_inconclusive | 同two_basis | 同two_basis | 1/128 | 1 | inconclusive_reference |

前4例 reference work limit=2,000,000，最后一例=1；不改 reference 的192-bit精度或其他参数。
这些是源码冻结前的预定期待，不是已运行结果或成功保证。
任何期待未观察到都保留原结果，不调 epsilon、p、cap、counts、数据或依赖。
完整一次 run 包含全部5例；正常的预期inconclusive可以作为功能计划正确的一部分，但不计为成功训练。
只有第1/2例实际达到 fresh gap 门才能计为成功停止；zero-weight mean loss/gap 为null。

## 4. 每轮验收与身份

设真实 raw C 位于 [L,H]；M=(L+H)/2，E_r=Σ(H−L)/2，D_r=E_r。
保留同一全局 W；数学 mean Ctilde=M/W、E=E_r/W。
producer 直接用 raw M，因共同正缩放 W 不改变 waterfill 的精确最小解。
先执行原 producer + to_record + independent verify_step，再逐正计数行执行 dyadic writer + to_record + independent verify_row。
用 independent saved_values 解析出实际 Bhat，核对其与writer返回值完全相同。
独立量化 reader 不核验 M 来源；M 必须来自本轮 fresh reference。

当前 gtilde_r=−M/B，Γtilde_r=Σ(B−delta)(gtilde_r−row_min gtilde_r)。
q(B)=max max(B−delta,u−B)/B，ζ_r=q E_r，U_r=Γtilde_r+ζ_r。
只有 U_r≤W epsilon 才返回gap_passed；该界只属于当前candidate_identity。
若继续，必须 ζ_r≤W epsilon/4；否则明确inconclusive_count_precision。
达到cap时先做当前fresh检查，未通过再返回inconclusive_update_cap。

实际保存的内层 η_r=Σ(Bhat−ell)(−a_r/Bhat−row_min(−a_r/Bhat))。
a_r=M+c/(1−c)*row_sum(M)*B，必须精确构造，不暗中舍入系数。
alpha=1−Vdelta，u=1−(V−1)delta，M_Q=2alpha²/[(1−c)delta²]。
d_*=min(epsilon²/(8M_Q),(1−c)epsilon/4)。
τ_r^+=(alpha/delta)(E_r+cD_r/(1−c))。
只有 η_r+τ_r^+≤Wd_*/2 才允许把Bhat作为下一parent，否则返回inconclusive_inner_gap_or_precision。
当前门与此下降门一起给出理想固定Gaussian NLL每次接受更新下降至少d_*/2。
统一理论更新界 floor(2alpha/(delta*d_*)) 与状态检查数+1写入policy；实际cap不等于理论界。
固定53/192位并不保证任意epsilon都能通过。

basis_identity 固定 centers/masses/width；candidate_identity 固定该basis和精确系数。
input_identity 绑定整份fixture、row-id、raw weights、shards和全部策略参数。
candidate_0000.json 与每个接受的新 candidate JSON 都留存；从实际文件重建 Fraction并核验身份，binary64 hex也精确读回。
只有完成该落盘和语义读回，才增加 updates_completed。
last_fresh_gap 单独保存其candidate_identity和更新索引；更新后旧gap不会被改写成新parent的gap。
下轮参考拒绝时，保留当前parent与旧gap的身份差别，不宣布成功。

## 5. 数值与观察预算

新 bounds 复用 dyadic common.Budget：每个规范化 Fraction≤8192bits、临时整数≤16386bits、10万helper类别/对象。
waterfill 输入仍≤256bits，工作结果≤4096bits；需要更新时，raw midpoint越过接口域即inconclusive，不舍入或降回128位。
reference work limit以及所有原source拒绝保留。
每次绑定与每轮有各自有理work receipt；helper类别并非全部CPU指令，也不是付款单位。
调用前完整捕获参数，原返回/抛出分开计数，再捕获返回值；未观察内部算子不作零工作声明。
观察范围：reference_counts，waterfill 3个API，dyadic 3个API，6个bounds API与实际parent保存。
完整日志包含失败调用、provisional候选和拒绝原因；不只保存通过的更新。
闭式仍有exp区间、Fraction运算、waterfill排序、量化、独立复核、序列化与IO成本。

外层限制：wall180秒、CPU软120/硬125秒、地址空间512MiB、单文件32MiB。
启动前输出目录至少320MiB可用空间；目录必须全新且在source/dependency之外。
复用观察器原256MiB总管理预算、16MiB分段、1MiB缓冲与8MiB单次capture界，均不改常量。
每个fresh gap、proposal、接受更新和case结束checkpoint；最终关闭读回完整前缀。
硬中断后未checkpoint后缀属于unknown，不记作未发生或零成本。
嵌套API计时不可相加；另记录完整worker、supervisor及OS子进程CPU。
计数并不认证历史CPU工作、外部数据来源、有用性、native付款或共识资格。

## 6. 根代理冻结后的唯一执行入口

准备本目录全部self源与 frozen_dependencies 中8份原字节，传入真实manifest SHA256：
python run_fixed_gate_bridge_once.py --dependency-root <frozen_dependencies> --output <new_output> --freeze-sha256 <SOURCE_FREEZE_SHA256>

输出 SUPERVISOR_START/RESULT、WORKER_RESULT、5份case结果、全部candidate JSON、trace、checkpoints、stdout/stderr。
返回 functional_plan_passed 只表示预定5例状态和证据流程匹配，不能改称5例均收敛或模型质量提升。
任何来源不符、超域、精度不足、预算耗尽、异常、证据失败或中断均保留实际状态，不自动重试。


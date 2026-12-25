# 已完成保存值诊断：限定实际元数据独立复核

## 结论与证据范围

未发现本轮完整读取元数据中的确定实现或数值不一致。1,225 项保存标量核对与 8 项来源/状态补核全部通过。本结论限定为完整 JSON、既有原件身份关联和精确整数/有理交叉运算；没有重新执行诊断 capsule。

实际研究结论仍有明确负项：三个原接受点在固定 ε=1/512 集合下，根 CE 严格改善与质量条件通过，像素、期望路径 MAC 条件均失败。因此三个点的 all_four_conditions 全为 false；不得把原均匀训练域五门接受或本次 H0 改称鲁棒四条件全通过。

新诊断根为 /home/qian-qi/.cache/ndu-e96-saved-error-diagnostic-result-282018167c22-v1/result_v1。本轮完整读取 16 个 JSON 元数据，共 1,194,998 B：RESULT、MANIFEST、ORIGINAL_ADMISSION、ORIGINAL_SELECTION、RUNTIME_BEFORE/AFTER、全部 10 个 DIAGNOSTIC。完整文件与 MF 的 bytes/SHA 全部一致；大文件按固定 version 分块读到 EOF 后重组核整档 SHA，MF 首末全文相同。

没有读取 10 个 ROWS.jsonl 或 PROGRESS.jsonl，共 31,331,501 B，也没有重新读取科学运行的 gzip/NPZ 数组。27 原件合计 32,526,499 B 是清单及已完成程序记录的总量，不是本审阅全 27 件读取量。当前 16 件和此前复用的 28 件科学 JSON 身份见 READ_IDENTITIES.json。

## 两个真实运行身份保持分离

原端点科学 H 是 1a2a94d607c-d253-1f273；原 RESULT 817,616 B / 2854f3a5129aaf18b092364986efe2043be72ca0ce3236846956ee31631d6a10，原 MF 62,090 B / 7537333756e3dd7cc2731844eca0feb7f4ee2edecdfa6065da261569eb53831d。此前独立审阅已完整读取其选点、10 DECISION/SUMMARY 和父检查元数据，本次复用那些已读字节，不从摘要补造原件。

新诊断 H 是 1a2a98b7265-d253-1f8e4；digest bab5adc66273d01adaaa92d9cc822085f0d140793c8ed66e25ac263042576d22。Root 已实际观察 exit 0、complete/durable/terminal_confirmed 及 stdout/stderr 双 EOF，5968/0 B。本审阅没有另行调用 process status/read；该 H 终态来源明确为 Root 实际控制记录。

新 RESULT 396,792 B / c434f7ceaedad0eacc76ccbae48eebe9e042d6ab2d19fc7d9efdc9f13674441f；新 MF 3,085 B / c210f3e857b9c9f8efba23996fe082f296c003cb80bb355ff0a3efbec46c9b26。RESULT 的 complete=true、first_failure=null、cleanup_failures=[]、original_science_status_modified=false 与保存准入一致；其 final_acceptance_requires_actual_H_exit_zero 仍为 true。

## 24 槽、首过和缺 CE 的真实状态

原 SEARCH 的 cursor=24、completed_trials=physical_attempts=10，active/failed 均 null。三 seed 的首过点为 7103/k2、8207/k2、9301/k3；其后 14 槽明确 not_run_after_first_accept、decision=null、physical_attempted=false。10 个已执行点按原 k-major 顺序完整保留，没有新选择或过滤。

| seed | cheap 拒绝槽 | 原首次通过槽 | cheap 拒绝原因 |
|---|---|---|---|
| 7103 | k0、k1 | k2 | 像素均值门 |
| 8207 | k0、k1 | k2 | 像素与路径 MAC 均值门 |
| 9301 | k0、k1、k2 | k3 | k0 像素与 MAC；k1、k2 像素 |

七个 cheap 拒绝项的根 CE 与 Armijo 检查均为 null，check_evaluation 为 not_evaluated；CE 分解、CE 负行数和鲁棒 root 均保持 null。没有把这些空值转换为零、通过或普通 CE 失败。三个接受项全 512 行 CE 已有保存结果，原五门均为 true；production_adopted、real_holdout_qualified、actual_qplus_gradient_claimed 仍为 false。

所有 10 份 original_decision 与此前完整读取的 DECISION 全结构一致；五个均值与全部负行计数也与此前 SUMMARY 独立提取一致。每份 proposal、summary、decision 的 bytes/SHA 关联成立。24 个字值槽仅被原程序按字节绑定，本诊断数值消费的是已执行的 10 槽，不能写成 24 个实际端点。

## 固定污染集合的精确标量核对

集合保持 (511/512)·uniform_512+(1/512)·simplex_512，γ=5；没有替换成 TV 球。对三个硬量使用 d=(-Δquality,+Δpixel,+ΔMAC)，支持值为 (511·Σd+512·max d)/262144。本轮逐项精确核支持公式、sum=512×保存均值、符号与布尔门。

三个接受点均保留完整 512 个同顶点下/上比值。本轮核每项为正且下≤上、保存最大值和全部 argmax、严格标志，以及零新增 log 的收益界 (1-rU)/5 与 (1/rL-1)/5。未消费 ROWS 中逐行 moment，故没有独立重建每个 ratio 的分子/分母；同权重构造由已独审源码与已完成诊断记录支撑，不扩大为本轮逐行重折叠。

下表仅为展示用近似小数；SCALAR_CHECKS.json 保存原完整有理数和核对结果。硬量支持值须 ≤0；正值是该集合内违反非增条件的保存见证。

| 接受点 | 均匀实际根 CE 增益 | 鲁棒根增益零-log 下界 | -Δquality 支持值 | Δpixel 支持值 | ΔMAC 支持值 |
|---|---:|---:|---:|---:|---:|
| 7103/k2 | 1.7314656719513563e-9 | 1.5213244844929376e-9 | -1.5077877283835246e-8 | 1.8354654341417713e-8 | 1.3224212828800698e-8 |
| 8207/k2 | 1.3509005833727318e-9 | 1.2151388261661977e-9 | -1.2460639087644755e-8 | 1.5714527997960378e-8 | 1.4180915472495731e-7 |
| 9301/k3 | 8.476654142382877e-10 | 7.907850463496054e-10 | -8.440379077159383e-9 | 5.005409980697021e-9 | 2.471895258825694e-8 |

root 零-log 上界分别为 1.5213244960650787e-9、1.2151388335490100e-9、7.9078504947631040e-10；下端都严格正。全部 10 点的质量支持值非正、像素与 MAC 支持值严格正；七点没有 root 值，仍可因硬条件已有反例令 all_four_conditions=false。

保存最大顶点和原 INPUT_ORDER 的 ID 映射如下；max 是已保存完整向量计算结果，本轮仅核标量与 ID 映射，没有重找未读 ROWS 的最大元素。

| 接受点 | 根最坏 index → ID | 像素最大 index → ID | MAC 最大 index → ID |
|---|---|---|---|
| 7103/k2 | 15 → 1140 | 153 → 1516 | 111 → 106 |
| 8207/k2 | 24 → 1584 | 153 → 1516 | 73 → 889 |
| 9301/k3 | 101 → 1134 | 153 → 1516 | 472 → 164 |

## 实际位移、参考预测与剩余误差

逐点核 96 个 actual_steps、intended_steps、stored_rounding_error：intended=(t/16)·direction，error=actual−intended，实际位移均在保存半径 t/16 内，t=2^-k。这里只核已保存有理恒等式，没有新 RN-even/nextafter、重新形成候选或重做 2048 行矩阵乘积。保存 hard 上界非正、root 下界严格正与原来源一致。

p 是实际字值位移的保存参考预测，p/4 与原 Armijo 右端完全一致。三个实际 G/p 分别约 0.9775137890969314、1.0197484521761437、0.999723079072711；没有把参考 p 当成真实 q+ 的梯度或收益保证。

CE 分解的 G-p、-Y/5-p、Kraw=G+Y/5、K 与非负/二次上界的交集、mean_conditional_gain-G、G-p/4 均经精确有理标量检查。原字段 Armijo_deficit 实际采用 G-p/4，正值表示该充分改善门满足；没有按英文名称反转符号。

| 接受点 | G-p 近似 | 保存 log 变换余项 K 近似 |
|---|---:|---:|
| 7103/k2 | -3.982972179542414e-11 | 7.494933411236204e-18 |
| 8207/k2 | 2.6161545534616672e-11 | 4.5623309551198745e-18 |
| 9301/k3 | -2.3480131393930317e-13 | 1.796341633701592e-18 |

K 仅隔离 moment→root 的 log 变换曲率。raw g 未消费，g_dot_rounding_error 仍 null/raw_g_not_in_consumed_profile；reference_curvature_separated、reference_to_actual_bridge_separated、reference_curvature_or_AD_error_identified 均 false。因此不能把其余误差指定为 AD 错误、纯模型曲率或纯量化误差。

MAC 检查核 actual_mean−normalized_interval 的外包、与 ±absolute_bound 的交集及顺序。三个接受点的保存 q+ 与归一 F64 law 残差约 -3.114e-21、+2.099e-21、-2.052e-19，均位于约 5.42e-18、7.03e-18、5.14e-18 的登记界内。这是路径 MAC 的保存法则差，不能称 GPU 延迟、物理 forward 节省或全部参考误差。

## 真实费用和闭合范围

| 记录范围 | 实际保存值 |
|---|---:|
| 脚本 wall（最终产物写出前） | 45.655488069 s |
| 脚本 CPU（最终产物写出前） | 43.917215799 s |
| peak RSS | 118,468 KiB |
| Fraction attempted=returned | 1,157,271 / cap 8,000,000 |
| 整数运算 attempted=returned | 6,830,927 / cap 32,000,000 |
| 输入整数检查 attempted=returned | 14,402,045 / cap 64,000,000 |
| 最大 Fraction / integer 位数 | 326 / 356；returned 位帽 16,384 |
| startup 普通读 | 194 次，30,696,997 B |
| 其后普通整读 | 477 次，861,136,662 B |
| /proc/self/maps | 2 文件，8 chunk calls，20,983 B 实返 |
| 普通读加 maps 实返 | 891,854,642 B |
| 原 gzip 解压数据实返 | 3,893,606,254 B，208 streams |
| 最终全部 27 产物 | 32,526,499 B |

墙钟/CPU字段明确在 stdlib import 后开始、最终产物前取样，不冒充整个 H 全程成本。Python 解析、gcd、比较、hash、codec 的工作在进程成本内，不包含于 Fraction 计数。新模型、AD、LP、NPZ decode、真实数据浮点转换、exp、log 调用均为 0；原科学上游 9,216 reverse API 成本仍属于其原账，不被本诊断抹除。

208 个已保存 stream 记录恰为 160 TRACE + 48 CE_TRACE；各 32 行、显式 EOF、sentinel 实返 0、failure=null。256 个原普通文件的 expected/observed pin 与此前完整原 MF 全同；另 227 个原成员本阶段未重哈希，加原 MF 自身为原 484 件。diagnosis.original_NPZ_and_other_unread_members_rehashed_here=false 保持正确。

输出预最终账 32,126,622 B + RESULT 396,792 B + MF 3,085 B 恰等于最终总量；25 个前置 closed_files 的完整 pin 与 MF 相等。原 512 MiB 总输出、32 MiB 单文件、8 GiB 读及整数/Fraction 帽均未通过改值放宽。35 个已审源 pin 与此前完整读字节一致；加本次 actual AUTH 为 36 个 source，runtime 158 文件首末一致，startup=36+158=194。

## 审阅边界与下一步用途

本审阅执行的是 JavaScript 保存标量交叉核与字节身份检查，不导入研究 Python，不启动 H、模型、AD、LP、exp/log、gzip/NPZ 或新科学任务。1,225 项核对中含完整 960 个保存位移关系；额外 8 项来源/状态核对独立列出。该审阅自身有理构造 10,581 次、最大 326 位，与原诊断工作账分开。

七个未计算 CE 与十四个首过后未运行槽继续真实保留。三接受点只是固定训练域的原五门通过，不是新 holdout、全局最优、部署接受或固定 ε 四门通过。

可直接用于下一轮参考→实际误差桥的已保存目标是：像素 ID 1516 与各 seed 的不同 MAC 顶点仍违反污染集合条件，尽管参考行和均匀实际门通过。需要实际误差余项或实际硬条件接线；本报告没有放宽阈值、重选候选或据外部分布调参。

审阅依据：本目录 READ_IDENTITIES.json / SCALAR_CHECKS.json；原冻结执行源为 /home/qian-qi/.cache/ndu-e96-saved-error-diagnostic-source-282018167c22-v1/execution_review_v1，源码 MF 2026 B / c4aea33deb7c201cbd8b56025b25da0dd6bdcb005da1d9fb4cb21f8ad6857a8a。此前完整端点元数据独审位于 /home/qian-qi/.cache/ndu-e96-robust-endpoint-actual-independent-review-282018167c22-v1。本报告不替代 Root 实际 H 回执或原 27 件归档。

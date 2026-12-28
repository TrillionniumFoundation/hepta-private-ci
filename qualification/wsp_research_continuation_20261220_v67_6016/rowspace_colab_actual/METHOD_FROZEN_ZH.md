# 一次训练行空间投影与同云五末点评估

状态：SOURCE_ONLY。本准备未 import 新目标模块，未做 rank、投影、RN32、候选或 forward。根节点审核后负责正常 private staging/plan/唯一execute/collect。两份已保存的数学与操作预算稿仍保留；本文冻结其中已接受的较强训练门，并补齐19项独立舍入检查、实际云环境及产物合同。

## 固定输入与来源

A是官方 lusob/wsp-automl 提交 e715f507416315e7fb7b8b4b0f06beec2a093b93 的保存程序重建末点；B/C分别是已保存的同架构warm/random Adam200末点。原三臂结束audit与输出索引失败保持，不追认其资格。D是后续一次休眠单元编辑的实际末点：训练30→31/32无回退，测试1685→1676/2172；实际分类门通过，但原LP存储后第5号reserve为负。

33件原字输入共439298B：四NPZ/flat、32×18旧H1、固定训练/测试Z与labels、row IDs/preprocessor、旧A/D logits、两个producer的结果/进程/manifest及根回执。每件SHA冻结，manifest对应成员与D同次H/标签/logits/19存储字再交叉绑定。输入全字可被传输哈希；投影函数只接旧H和D19字，不接标签、测试数组或测试质量。

Z=[H,1]、u=保存D19参数；唯一精确点为训练等价类 Zv=Zu 的最小L2代表。B取确定性选出的独立整数行，v=Bᵀ(BBᵀ)⁻¹Bu，源码解方程而不形成逆。此归纳选择没有测试改善保证。

## 数学到代码

`bounded_rowspace.py`：H非负、<2^32、约分分母指数≤256；D为原F32精确lift且每项<1/64。统一整数A/W后，按列和最小原训练行ID做Bareiss；跳零列、整除，≤608主元元素检查和4332更新。Gram正定分数自由Gauss-Jordan≤6498更新，每轮缓存旧主元行列。完整G方程、32行kernel、范数恒等式和实数±4盒独立核验。

矩阵整数算子逐操作检查32768bit；5529/11096bit子式界、22193bit乘差暂存和完整范数界已由根与H独立静审。两种消元合计≤10830整除；Gram上三角≤3610乘/累加，b、V、Gram验证各≤361，全32验证≤608，范数57平方。原数学源码13608B/e3a0040ecbf40e4f17b6fbdde890bc77355b40b44276875d92521af6536c8f35保持不变。

`rational_f32.py`原字复用已资格4105B/0b3b6505e95a7ab1c8f53484f53d190a40f5b2a6606b1cfc463be78d101b8f3d。新worker对19个有界Fraction各直接RN32一次，再各调用一次独立邻点/偶数tie验证；0额外候选、0第二次舍入。记录所有规范化分子分母/F32字，窄profiler记录实际Fraction构造和math.gcd/divmod调用。Fraction构造和gcd各设2432调用上限；这是19个标量及独立检查的宽保守封套，不是矩阵Fraction求逆。相邻F32有理数分母至2^149，独立距离比较暂存≤22933bit，仍在32768bit内；已资格helper保持原字，未声称逐内部指令已插入计数。原子输入/输出边界另核。

## 唯一分支与计数

| 分支 | 新存储点 | 新前向 |
|---|---:|---:|
| rank=19 | 0，唯一代表原D | 0 |
| 精确投影等于D | 0 | 0 |
| 投影不同但19个F32字等于D | 0，保留19次RN和独立检查结果 | 0 |
| E不同，完整参数门失败 | 最多1 | 0 |
| E不同，强训练门失败 | 1 | A/D/E各32，最多96行 |
| 强训练门通过 | 1 | 3×32+5×2172=10956行，恰8次 |

`span_binding.py`核两个原执行、全部NPZ/flat、原21支持。E只改D的19 incoming；D的另外349词、A原支持外347词和±0.5输出连接全字保持。E只保存一次NPZ、完整重读368词。精确最小L2属性不被转嫁给舍入后的E。

`span_worker.py`冻结E后，按A/D/E各一次train32。A的同次hidden返回保存H1，没有额外forward。旧H与新云H的全部字差异保存，但不替换旧H或重投影。门同时要求D/E目标21正确、原A的30个正确训练行保持、本次云A全部正确行保持、E的32个预测完全等于本次D。

门通过后按A→B→C→D→E各一次完整2172测试。B/C仅重播参数，0新训练。保存全部logits、预测、五臂2172行表、指标与A到其余四臂/D到E的完整gain、regression、预测变化。共10860个配对行关系，A/D历史logit另8688个纯字比较，均计入本次。测试已经曝光，只是development；没有测试追选、邻点或第二候选。旧第5号reserve保留，不重算或抹去。

## 实际云环境，不冒称旧环境

正常profile保持45/46 CPU、60秒wall、1GiB AS、4MiB FSIZE、64FD、单affinity、nice≥15。source在provider同一个科学child运行，0新子进程。内部整数CPU≤12秒；整个source协作CPU≤40/wall≤55，含实际import/哈希，留外层收取余量。

根已明确本轮只有ready/active0，没有预分配的Python/NumPy版本。入口记录实际版本与来源，接受条件是源码需要的API、F64类型、形状、有限值和强训练门。数值import前线程变量固定1，实际threadpool必须全部1；固定x86_64 glibc fegetenv读取核RNE、FTZ/DAZ关闭和SSE异常屏蔽，不修改fenv。

`cloud_numeric_runtime.py`冻结本次标准库（不含整个site/dist-packages）、NumPy/libs、threadpoolctl及初始加载origin/mapping，最多8192件/512MiB，每件128MiB，完整SHA前后核。任务源/输入另按冻结pin。解释器、模块、动态库映射与实际CPU全部报告，不声称同旧ROG或覆盖全部OS文件。

网络/新进程从数值import前禁止。随后严格文件audit只允许已列原件、精确当前PID maps别名和自身输出根。不存在的标准ZIP/由固定py派生的pyc探测有明确路径、只读记录、前后仍不存在门；不开放目录或写cache。任意audit拒绝整体失败，不修改旧结果。普通import-only bootstrap与新数学/前向费用区分，均在正常child预算内。

## 输出、未知与收取

`span_evidence.py`create-only/fsync/poison，科学原件≤8MiB、单件≤4MiB、≤128件；事件≤128/256KiB。任何失败保留前缀，不续写或重试。冻结source/data两ZIP均<4MiB，总<8MiB；私有数据不inline到代码。

正常source把实际原件无压缩打包于内存，再分为三个非空≤3MiB部分，重组全字并逐成员核对。固定6个产物：OUTPUT_PART_00/01/02.bin、OUTPUT_PART_INDEX.json、CLOUD_ENTRY.json、CLOUD_SOURCE_RESULT.json；provider额外两个attestation。collect≤32MiB，不靠压缩率。

数学分支返回、训练门、测试质量、原件闭合和provider终态分别报告。满秩等早停是完整计算结论，不是质量收益。硬kill可使原件收尾未知；只同身份调和，不换key重投。没有新的预跑、模拟结果、动态资格或旧实验重跑。

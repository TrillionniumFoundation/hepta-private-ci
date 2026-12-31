# 程序细胞的合并检验与最小反例

在[主线 45441a24](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/45441a2417dfdabac4acd086cc708d1e2d2f9c19/tools/hcsn/program_cell_20261231)新增的编译器、数值细胞和直接求解器上执行。按[这次增量清单](route_program.tsv)核过 11 个文件的 Git blob、SHA-256 和大小。重建后的[整树](route_program.json)含 36,454 条路径、792,644,813 字节，其中 tools/hcsn 有 2,057 条、124 个子目录。原清单与历史增量重建身份，未逐行核读全部旧文件。上一段和再上一段的 CPU 清单核验另列在 [route_main_cpu.json](route_main_cpu.json)。

新增[双通道流说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45441a2417dfdabac4acd086cc708d1e2d2f9c19/tools/hcsn/free_boundary_renewal_network_20261230_r2/DUAL_CHANNEL_FLOW_ZH.md)保留潜在首达过程。制备后固定漂移、观察值随状态变化与观察值持续反馈到漂移需要区分。另一个上层窗口证明及[新字段](route_shift_ZH.md)针对给定制备上下文。本节检验离散读回状态，同样不推出连续反馈已解决。

## 命题

对同一父体，两次直接权重修改占有互不相交的列，已分别证明它们在所有事件串上保持同一输出合同。即使两次修改顺序可交换，**合并后仍可能违反合同**。主线的保护列定理仍成立。它只保证不经过改动列的父轨迹。

具体使用二位状态 pending、seen，初值 00。事件 stage 表示出现新代，matched 表示这代已经读回并且通过，clear 表示清除，inspect 查询当前代核对结果。前三种事件均输出零，分别将父体设为 10、01、00。查询只在 01 时输出一，状态保持。该模型仅作合成状态检验。matched 是外部给定事实，模型无法自行证明它真实。

* 子代 A 在 stage 保留旧 seen，仍置 pending 为一。求解器改第 0 列一个 U，扁平索引 5，从 −1 到 0。收到新的 matched 之前，pending 仍阻止输出。
* 子代 B 在状态 11 的 inspect 输出一。求解器改第 4 列一个 O，从 0 到 1。父体和 B 均无法从 00 到达 11。这个局部边界有意与联合语义冲突。
* 交叉后，matched、stage、inspect 依次经过 01、11、11，最后错误输出一。改变合并顺序没有作用。两份权重的支持集、父标识和其余三列保持条件均合法。

## 穷举怎样覆盖任意有限串

构造独立的一位观察者。matched 置真，stage 与 clear 置假，inspect 不变。输出应为当前操作是否为 inspect 与原观察位的合取。将其与 HIA 新状态同步做广度优先搜索。对每个可达二元组、每种事件都比较本步输出，再枚举后继。初态在队列中，若某个可达状态被处理，其任意一步后继也在集合内，故对串长归纳覆盖所有有限串。首个错误的路径按广度最短。没有把未检查的环境事件假设为合规。

|模型|可达二元组|逐边判断|失配|
|---|---:|---:|---:|
|母体|3|12|0|
|A|4|16|0|
|B|3|12|0|
|合并|4|16|1|

[执行器](guard_graph.py)仅接收合法数字权重，将零项省去、正负项编为带检查的整数加减，前缀和决定首个匹配行。它为每个实体表生成独立 HIA V9 图，每次 VM 调用包括全部 guard、竞争、状态更新和输出。主机编图和探索可达性。四张表各 50 个数字参数，每张全部 16 个合法状态事件对逐项比对原数字实现，包括 guard 与 active。共 64 次正常、24 次越界拒绝，另有三次边界矛盾、重叠或受保护列拒绝。这里使用已固定的 26 源文件 VM，未调用原生发射器或生产 Rust Cell。

[记录](guard_product.json)保留源、母权重、改动坐标、图指纹和最小反例。修复偏好保留 A，单独把 B 的输出改回零。必须至少改一项才能改变失败轨迹，且该修复恰改一项并逐位恢复 A，故该偏好下达到最小改动数。它舍弃 B 的需求。若要求同时保持 A 和 B 对两处边界的规定，同时固定 matched 转移、事件合同和查询位置，三步轨迹必然失败，无法靠再次合并消解冲突。需要另行改变约束或扩大表示。

## 复算

使用原隔离 V9 环境。在空目录 TREE 按增量表中的相对路径放入该主线版本的 11 个文件。TRACKED 使用 [route_delta.json](route_delta.json) 中指定的原 gzip。生成图的两项脚本须放在原研究目录，VM 依赖见 [meta_source.py](meta_source.py)。

```sh
sha256sum -c guard_product.sha256
python3 -IB route_program.py "$TRACKED" "$TREE" | cmp - route_program.json
python3 -IB guard_product.py "$TREE" | cmp - guard_product.json
```

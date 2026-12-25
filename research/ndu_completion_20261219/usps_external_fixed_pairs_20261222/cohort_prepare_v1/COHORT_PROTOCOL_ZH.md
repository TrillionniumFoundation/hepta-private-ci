# USPS train：实际 archive 与已知暴露 index 之后的首512准备

本包 SOURCE ONLY，复用冻结的 usps_train_inputs.py，不下载、不采样、不运行模型或AD。
原转换资源合同保持 H300s / 512MiB / CPU100；实际执行仅 Root 一次派发。
完整7291原archive与首512候选队列分开；只保存首512、不得补位或按指标筛选。
本次未运行模块、AST、NPZ解析或数值资格；只有源码字符串/字节固定及 Git blob 全文读回。

## 已经存在的原始身份

raw固定6579383B/SHA256 3771e9dd6ba685185f89867b6e249233dd74652389f263963b3b741e994b034f。
对应 ai395实际 FETCH_RESULT 固定1061B/796ed17746ae89c646553b7fbac02678c6559a6f8dfb839b95344ecf39034a94。
这些是已闭合的一次GET原件，ROG旧589824B前缀不能代入。
实际执行主机上的两个原件路径仍由 Root 完整搬运/hash后填写；本程序不进行搬运或重新GET。
acquisition_H 与 exposure_H 必须由 Root 从真实执行投影；空模板不能准入。
旧个人曝光历史没有补造；exact去重也不证明语义、writer或所有私人历史独立。

## 完整 index 来源与转换

消费已审 exposure_index_v1 的实际 INDEX/RESULT/MANIFEST，固定原 source freeze dd76c524...。
完整9数据源和既有8139行索引成功是前提，不能只把 complete 写成true。
三个原件逐pin/原清单相接；全源首末和Root实际H必须齐备，任何未知阻止转换。
数据转换仍是原相同Fraction2x2均值、一次binary64、固定checkerboard；不改变原模块。
全7291行、1866496 Fraction像素、466624 target舍入；首512三种hash的3072 membership比较。
任何已知/内部精确重复整次拒绝，无替换、补零、padding或再选一队列。
cohort保留原完整IDs4000000..4000511和四数组哈希；其余6779行不成为模型评估记录。

## 同一数值环境与源码

使用原物理 venv/bin/python，不用 /usr/bin/python3.14 冒充该epoch。
run_index.py只作为已固定有界字节读写helper加载；不调用其run，不生成第二个index。
只把该新模块的OUTPUT和START显式绑定本次create-only目录/本次起点；其读写帽与时限不变。
原bootstrap/recovered_runtime/runtime_extra仍从原execution路径按固定raw加载。
runtime_check完整核14关键字节、全安装metadata；collect_profile完整核703 stdlib/RNG来源。
前后各一次完整两核，共四个原Reader，原每Reader2GiB/1024open/8192read帽不变；
形式总上限8GiB的runtime来源读与24MiB的新entry来源/数据读分别保存，不能混作物理forward。
完整运行耗时包含来源读取、导入、转换、hash、输出和最终readback。
仅NumPy2.3.5导入；禁止Torch模块出现，模型/AD/exp/log目标函数均未调用。
原helper来源与本入口自身首末完全相等；13件闭包由 SOURCE_FREEZE 固定。
这不是新接口自动继承旧epoch9案例或原模型资格。

## 输出、全部字节与失败

标准库输出4成员ZIP_STORED/NPY1.0，不pickle，四数组raw payload共794624B，容器帽2MiB。
其后用原baseline_io独立解读1NPZ/4NPY并逐字比实际cohort数组；原选择读/关闭/预留门保留。
输出目录create-only，成功准确4件：COHORT.npz、COHORT_RECEIPT.json、RESULT.json、OUTPUT_MANIFEST.json。
所有磁盘输出完整回读/hash；8MiB总写帽含64KiB保留失败记录，最大5次创建。
主计算240秒、最终写/readback/完整inventory与stdout后280秒；H仍300秒，不扩时或重试。
普通来源/数据读≤96次/24MiB；每文件最多8MiB，全部有EOF、hash和关闭账。
初始12,418B byte helper的单次读取另有 opens/read/bytes/close ledger，且完整SHA与stat核。
原runtimeReader失败用原异常notes保留它的已读/预留费用；本入口保存已经返回的前件。
NPZ内存writer/流关闭失败保首错；普通磁盘write也保首错和cleanup，不靠析构清理。
技术失败保留实际转换进度、重复冲突、部分输出和原错误，stdout/H终态是末端必要证据。
即使RESULT在末尾错误前已写complete，非零H或FINAL_FAILURE仍使该cohort不能准入。
本包没有运行科学，也不更改任何旧成功/失败或原Library完整档。

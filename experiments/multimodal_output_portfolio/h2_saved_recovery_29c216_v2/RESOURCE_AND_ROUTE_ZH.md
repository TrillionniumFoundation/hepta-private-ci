# 资源路线与完整性范围

本版可落地路线为ROG原路径只读：大保存树已在当地，不重新展开科学ZIP，不复制2.60GB原树，只写每片小报告。完整原PLAN已回收，可机械生成全部新请求。

## 有界新成本

metadata/FIXED_PLAN_COUNTS.json仅累加既有PLAN整数，0候选函数：

|部分|片数|完整数据范围|
|---|---:|---|
|复用CAS0..29|30|61440文件、1050144293压缩字节、4974126973 raw字节|
|新CAS30..71|42|85376文件、1426205894压缩字节、6935979752 raw字节|
|全部graph|87|47363图、84507922节点、545442827 visits|
|comparison|1|894原件、1167033字节|

graph逻辑node JSONL总12104373508 B、array/byte出现量44833491722 B；不能把跨图出现量与11910106725唯一raw字节混同。每片新CAS压缩最多42691440B；graph每片word声明最多536830193B，但这些不是同时驻留量。缓存降低可能增加raw重读；实际miss/hit/decompressed_bytes在每片返回单列，未测不宣称提速。

## 内存

CAS去掉整解压raw对象及128MiB LRU，固定压缩和输出调用块各≤64KiB；仍有zlib状态、完整59241043B INDEX JSON对象、排序keys、解释器。1GiB AS是失败上限，不是测得峰值。

Graph保留单个原GraphView。三u32索引12B/node、validate状态1B/node；原fragment cache最多两片，每片node≤4MiB、pool≤16MiB。新CAS LRU≤16MiB，但解析时可能存在第三片、raw构造临时副本、NumPy view、mapping keys、递归frame和投影引用。全局Joined亦保存必要小投影及NPZ，不是O(1)空间。两者保持2GiB AS，AST不构成实际内存保证。

普通文件读取产生的kernel page cache不受Python AS约束。本版不发DONTNEED、不改host设置或其他进程。原CAS30只有290.1M峰值仍被systemd-oomd杀死，不能把降低LRU说成解决所有系统内存压力。

本版额外live gate为MemAvailable≥AS+1GiB，PSI full avg10/avg60≤1.00%。CAS/comparison需至少2GiB，graph/join至少3GiB；每次原文保存。该门没有reservation，不能保证开始后其他任务不增压，失败必须真实保留、停新片。

## 云/另一host

Root已恢复正式evaluate帮助；新qiqian/CPU Colab/Kaggle请求各只观察一次，不allocate。本次Colab首launch返回unknown且观察255，尚无provider结果；Kaggle尚未dispatch。旧ready/busy不能写成本次结果。

公共数学cloud profile不适用于这批私有保存证据。看到私有CPU/art96MiB入口名称，不等于输入容量、完整传输、环境、normal和源inode关系已准入。CAS单片虽比整树小，本版尚未实现跨主机运输合同，不能静默把固定ROG host/cwd改成云或desktop。

若ROG门不满足，Root审新的具体资源路线；本版仍完整交付而不自动启动、换key或扩限。保存值校验与数学生产重放始终分开。

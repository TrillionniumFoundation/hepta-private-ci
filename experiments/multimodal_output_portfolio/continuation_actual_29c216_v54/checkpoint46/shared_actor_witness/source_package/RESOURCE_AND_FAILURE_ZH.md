# 资源、失败与有限运行数

## 独立阶段

| 入口 | work / absolute close | CPU soft/hard | AS | 新文件总帽 |
|---|---:|---:|---:|---:|
| EXTRACT_DS | 900 / 1020 s | 240/300 s | 2 GiB | 128 MiB / 128 文件 |
| MAKE_ACTOR | 30 / 45 s | 20/30 s | 512 MiB | 16 MiB / 32 文件 |
| MAKE_WITNESS | 120 / 150 s | 90/120 s | 512 MiB | 128 MiB / 128 文件 |
| VERIFY_ROUTE | 60 / 90 s | 45/60 s | 512 MiB | 16 MiB / 32 文件 |
| 原 gate | 原 120 / 150 s | 原90/120 s | 原512 MiB | 原16 MiB 单结果帽 |

前四个入口的正式 normal 模板在 work+close 之外再保留 30 s 外层返回时间；normal memory 比进程 AS 多 256 MiB。新代码限单 CPU、FD64、CORE0、FSIZE32 MiB。根仍须填入实际 host、已资格解释器、source/root/input 路径及 SHA，不自动调用 H。

输出采用 `O_EXCL|O_NOFOLLOW`，每次先做**不可退款 reservation**，再写/每文件 fsync/目录 fsync/完整读回。相对路径 UTF8≤512 B、深度≤8。已有文件不覆盖，失败文件不删、不改、不截断，也不自动换 key。

work 结束进入 task_start+work+close 的绝对关闭期。close signal handler 直接 `_exit(124)`，不会被 prefix 保全的 except 吞掉。失败只保证已经 fsync 的 prefix；不会伪造完整 receipt 或声称超时也必有完整归档。没有子进程、后台 worker 或调用平台的代码。

## 有限算术

两 row 最多 26 个 flow action。每个 action 对三张值表各算一个两端 enclosure，因此最多 78；三个 initial 共 81。每个 enclosure 两个 isqrt，共 162。centered variance 项数至多 `96×26+12=2508`，代码独立保守帽 2592。每次有理数结果 16384-bit 限制；所有 value 都必须在证明盒 `[-1/16,1]`，不能靠先裁非法 operand 绕过此门。

原 gate 最大 162 points、19440 pairwise 方差项，isqrt=0。route 只做保存有理分数和线性 actor 计算；它不运行 generator、原 gate 或 parent 数学实现。三例合计最多 243 个新 enclosure/486 isqrt；这些是尚未运行的新有限 scalar 工作，不是旧模型/codec/DS 重跑。

每例 actor 两个 policy，在至多十个非平凡当前节点、全部可行动作上计算最多 80 个九维点积、720 乘法。Stop-only 节点直接 Stop，不生成无限 margin 或假预测。

## I/O 边界

提取会完整读取原 producer 的两片逻辑 archive 和 reader archive，不重组第三份 producer ZIP。最多51 GiB logical / 50 GiB展开正文 / 900256 member，原 reader 至多3 GiB+16 MiB。原数据和这些原上界不因本包变小。SHA 与所有成员 CRC 扫描意味着读取量可能超过一次 logical 大小；900 s 是失败上界，不是吞吐充分性证明。

新小路径另外要求：两任务共八个完整 normal 原件合计≤12 MiB；五个 gate 原始 prerequisite 合计≤16 MiB；GRAPH、VISIBLE、teacher projection、selected-map 各≤8 MiB。超出时完整拒绝，绝不节选、丢 stderr 或改原数字。原 report 只从既有 archive 读，不复制一份最高256 MiB的冗余 report 到新输出。

新输出的 hard cap 始终按实际完整序列化字节实施。CPU/AS/文件或 work 帽触发都意味着本阶段失败；不会把“有上限”说成“所有可能原件必在预算内成功”。这些 cap 没有追溯改变父 source 的资源合同。

所有新结果、report、normal 和 failure 都在独立输出目录。完整成功阶段的 `OUTPUT_MANIFEST.json` 列完原件；后继重读全部成员及 receipt/source-before-after。它不包含外部大 archive 的另一副本，来源为完整 descriptor 与重新读取记录。


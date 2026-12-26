# 固定 PenDigits ZIP 下载器独立源码审阅
## 结论与范围
对 index e2d2df1cf7ea652fcb8805a43c2186ca6bfff4dd 所列 147 行下载器、PLAN、REQUEST、MF，以及原 CLOUD_PREPARATION 来源全文进行静态审阅；限定正常固定输入路径未发现确定执行阻断。此结论不是实际下载、当前网络可达性、解释器环境、ZIP 当前站点响应或科学数据解析的通过声明。审阅者未调用网络下载、宿主、H、候选、模型或修改 ref。
六个 Git 对象首末全文回读、SHA 一致的证据另列 READS。原八件 critic 科学包不改。

## 来源与 HTTP
download_pendigits.py L13–20 的唯一 HTTPS URL、1668118 bytes、完整 SHA 1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64，以及 tra 502098 bytes / e2b9eb9f0d0467e2b64a4816a3420edf2b8043447576f4b84337aba44a9f97d3，与原 blob 0888a2432bc20b4f3efa34f4eaaab10e674bf891 中已保存来源逐项相同。
L59–60 的重定向处理直接拒绝；L79 关闭代理，L80–81 只有一次 opener.open，无重试循环。L82–85 要求 HTTP 200、原 URL、不变 Content-Length（若给出）、无 transport reencoding。L86–93 每次读取前检查 64 调用帽及 SIZE+1 哨兵剩余空间，完整 EOF 后 L94 才比较全 SHA；超长、截断、替换、无 EOF 或错误响应均不能发布为正常 ZIP。
没有在本次审阅中访问该网站或重新证明许可；许可文字来自固定来源，数据用途仍由既定科学计划限定。

## create-only 与成员边界
L31–42 的本地读要求绝对解析同路径、普通文件、nlink=1、首末 fstat/lstat 七字段一致及整长读。L47–58 写入名称只有 inputs/pendigits.zip、download_run_v1/RAW_PARTIAL.bin、RESULT.json；O_EXCL/O_NOFOLLOW、0600、整写、flush/fsync、目录 fsync 与整件回读相接。L71–76 要求 inputs/output 均不存在；两个目录用 mkdir 0700 单次创建，无覆盖、删除或自动清理。
L95–110 在全 ZIP SHA 通过以后才解析 central directory；最多32项、无重复名称，保留全部目录记录，只打开 tra/tes 两个精确成员。每个必须非目录、非加密、regular/未声明Unix类型、在固定展开帽内；读取至成员尺寸并再查 EOF，zipfile 的 CRC 验证作用于已打开的两件。未打开成员仅保留目录元数据，PLAN 没有把它们冒作已做 CRC。成员 payload 不落地；没有 extractall、文件路径拼接或模型执行。
目录检查与文件创建不是全局命名空间 CAS；本包没有提出这种保证。Root 仍需按 PLAN 建立自己拥有的固定目录与源。

## 费用与时间
REQUEST 固定 Python -I -S -B，H120s / MemoryMax256MiB / CPU100%。工作100s、收尾115s通过 checkpoint 在操作前检查，urllib 的 socket timeout=30s。该源码不能打断已经进入的阻塞系统调用；115s不是保证收尾必成的硬实时期限。最终外层120s仍是请求上限，若外层终止应保留原任务失败与已有文件，不重放。
网络返回至多1668119 bytes，普通整块成功为26个数据块加1个 EOF 调用；64帽覆盖。实际数据文件尺寸固定，正常本地完整读取为4次（source before、ZIP readback、source after、RESULT readback），保守请求量1750984 bytes；同时保留已发布 ZIP 与失败副本的路径至多5次完整读，保守3419103 bytes，均低于8次/8MiB。按代码最大的两个 payload 加65536B RESULT也低于4MiB；3个create-attempt帽对应这三个固定文件。两成员最多1572864展开字节。
WORK 中 RESULT 自身写/读发生在其快照序列化以后；RESULT.work 是该时刻前缀，不能称包含自身最后 IO 的终态总账。运行中帽仍对这些调用实施。write/read 抛错时计数可能只保留成功返回前缀，不是内核已发生部分 IO 的完整测量；范围由固定最大对象数/尺寸另给上界。

## 错误和晚期失败
L113–128 保存首个主错误，response close / source-after 错误单列；已收到的非空 raw 在失败时尝试 create-only RAW_PARTIAL，源码和数据不回滚。L135–147 在报告写入、尺寸、回读或最后输出失败时打印 late_error/work 并退出1，不把失败改为 passed。发生 FINAL 截止或系统写错误时，失败副本/RESULT也可能未成功创建；已存在文件与原 H 输出应原样核收。
未知当前解释器身份、网络响应及文件系统条件均留待 Root 单次实际请求，审阅未填实际成功。

## 后续
此下载只恢复固定原始 ZIP；数据去重、真实标签、pair 划分、teacher、critic、完整同 μ 门和科学结果仍由各自原计划负责。无必要源码修订建议。

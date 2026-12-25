# HIA affine v2 全原件归档：待执行源码

固定输入是 `/home/qian-qi/.cache/ndu-hia-encoder0-affine-source-282018167c22-v2/run_v1`，完整集合由原 `OUTPUT_MANIFEST.json` 的 243 项加原清单自身和 `RESULT.json` 组成：245 件、11,586,455 字节。两个元数据原件已完整读取并与 Root 给出的 SHA 相等；本源码阶段没有读取全部 245 件并将其冒称完成核验。

原 RESULT 的 28 项均按各自指定检查记录 passed。它仍明确 `lowering_refinement=unsupported_not_executed`，完整模型 forward、Torch GEMM 逐字等价、production adoption 均为 false，旧 165810 项资格不继承。归档不改变这些范围。

## 单一打包入口

`pack_once.py` 是一个固定路径标准库脚本，没有子进程、编译、数值或 provider 入口。Root 提供的旧 HIA96 目录实际只有 ZIP 和收据，没有源码；本次沿用完整 ZIP/成员回读的归档方式，明确写一个小型有界脚本，不把未知实现冒充已复用代码。

所有旧文件只以只读方式打开。输出根 `/home/qian-qi/.cache/ndu-hia-encoder0-affine-archive-282018167c22-v2` 必须新建成功；目录已存在就拒绝，不覆盖、不清理、不重放。ZIP 以 create-only 文件写入，固定排序、1980 时间、DEFLATE level 6，无 ZIP64。归档内 regular0600 元数据不修改任何源文件权限。

## 完整性与费用

打包时逐件核完整 SHA；归档关闭后逐成员完整解压，与第二遍原字节直接比较并核 SHA/CRC；随后第三遍完整读取全部原件，核字节与初始文件、目录 stat 身份相同。原清单/RESULT 原样另存，`FILE_INDEX.json` 保留全部相对路径、SHA 和真实 stat 整数。源码中的 Python 整数保留纳秒，不经过 JavaScript 数值序列化。

固定 H 上限 60 秒、256 MiB、CPU100%；内部生产 deadline45秒，失败保存最多到55秒。完整文件实际返回读取上限128 MiB；ZIP16 MiB；解压返回16 MiB；总实际返回写入20 MiB，其中正常阶段保留1 MiB用于失败记录。单元数据1 MiB；开始空闲128 MiB、维持64 MiB。每次读写/成员读取先预约，再立即记实际返回和调用；请求量与返回量分开。ZIP seek 重写头的写入同样收费。内存解压返回和磁盘读取不混为一个指标。

输入约34.91 MB（三遍全体加预读元数据），再加两次至多16 MiB ZIP读取及小量输出读回，低于128 MiB。此为有界合作式脚本和固定 H 限额，未声称内核目录硬配额。压缩/解压工作由真实 CPU/wall 计量，不执行数值科学。

## 失败与最终状态

所有原负例、完整 stdout/stderr、缓冲与二进制产物都收录，不能按通过/失败过滤。第一异常保持，close错误附注单列；部分 ZIP 和元数据保留。失败记录自身写失败时，stderr保留主错及记录写失败，不伪造完整保存。

成功预期7个输出；失败可另有 `FAILURE.json`。原完整 H0 由 Root 已观察，本脚本不新查或制造控制回执。Root 单独发布原 H 和归档 H 的真实投影。

`PACK_RESULT.json` 明示它是写入自身及最后检查前的快照。全部输出最后完整读回、目录 fsync、flush stdout 后还查 deadline；实际 H 非0时，不得只依据之前保存的 passed 快照称归档成功。

## 源码阶段

本交付只有文件写入和完整字节读回：0 AST、0 import、0归档执行、0编译、0数值资格、0模型/AD/LP/exp/log、0 provider/网络/安装、0 Git。实际唯一请求由 Root 审阅发布后派发。

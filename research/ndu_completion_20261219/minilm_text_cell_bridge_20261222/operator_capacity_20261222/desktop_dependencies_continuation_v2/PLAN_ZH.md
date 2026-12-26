# desktop 依赖观察 continuation v2

本包是原失败观察的独立只读后继。原 `desktop/1a2b4979036-d253-35c88` 的 exit 1、100.012254898 秒 deadline、未完成末次 metadata 核验和全部 75,853 字节 stdout 永久保留。新请求没有启动，既有 13 项科学资格也没有执行。本包不创建 compiler profile、numeric binding、模型环境或迁移目录。

## 1. 固定来源与具体剩余工作

原始失败 normal ref 是 `ecda94fb8f327e015d98066335b48ee166db4230`；完整 OBSERVATION blob `9dc9ba834c094fb0e8e54990ae0eea07c315e393`，SHA256 `17cc2c387fb2c3507c62f0aae5ab0490fd0e6c46ddabfb653289d590b37810aa`。Root 的终态及失败审阅同一 normal ref，完整原字嵌入固定 stdin。原来源输入 `46aa0a82555e2d1153e2d61141e407a947859ba4` 的 130,288 字节也原字嵌入；原 compiler profile 64,682 字节保持字符串，未经过 JS Number 重写纳秒。

| 原状态 | 个数 | 后继动作 |
| --- | ---: | --- |
| complete_match | 78 | 保留原完整哈希，重新核相同路径的 9 项完整 stamp |
| complete_byte_difference | 7 | 同样接合原哈希，差异保持，不强填旧 pin |
| missing | 13 | 重新观察固定路径；若已成为可读普通文件，只按原长度加 1 MiB 上限完整读取 |
| started | 1 | 重新完整读取原 crtbegin.o，不复用不完整 bytes |
| 未访问 | 17 | 完整读取原冻结清单中这些路径 |

85 个完整原件合计 600,962,050 字节；本次不重复哈希这些 bytes。固定新读取集合为 31 个路径，原预期长度合计 51,457,749 字节，每件允许原有 1 MiB 观察差量，故本次完整文件返回上界为 **83,963,605 字节**。完整路径和 7 个旧差异已在 FIXED_PARTITION.json 列出。集合由原输入、原失败 records 和冻结分区共同核定，不根据本次结果扩展扫描或自动重试。

仍未完成的 metadata 工作继续原清单：182 个旧运行库路径、7 个模型路径、15 个已知根、1 个编译器命名 alias，以及当前 CPython 自报 purelib/platlib 下最多 12 个固定包目录或 __init__.py 位置；只检查 numpy、onnxruntime、tokenizers 的这些路径，0 第三方 import。没有扫描 home、.cache、其他 venv 或目录子项。缺失结果不能用于声称其他位置不存在环境。

## 2. 85 项复用证据的精确含义

每个复用 row 必须来自被完整 pin 固定的原 H1 stdout，且当时有完整长度、SHA256、Git blob SHA、before_after_same=true 和完整 9 项 stamp。新窗口逐路径走原 O_DIRECTORY/O_NOFOLLOW 父组件读取机制，要求普通文件完整 stamp 等于该原 stamp，并登记当前父链。任何差异即失败；不会自动重读这个对象或改预期值。

原 stdout **没有保存当时的完整父目录链**。因此本包明确只证明新的路径再次指向相同 stamp 的原完整哈希对象，且新窗口父链在新首末检查一致；不能宣称旧、新窗口父链已经逐项比对，也不能宣称 85 件 bytes 在新窗口又被全部读过。没有文件系统锁、原子快照或并发写者排除。后续真正 qualification 的 build_profile.snapshot 仍必须按新 compiler profile 对全部实际工具 bytes/metadata 做其原准入，不能把本观察代替资格。

新报告的 scope 是冻结的计划集合，实际完成数由各 row/current_attachment_complete、work_complete、final_metadata 和新 H 共同判断。原 H1 永远不改写成成功。

## 3. 收尾及失败语义

工作阶段 240 秒，单独最终核验窗口至 285 秒；外层请求 H300。每个本次观察为存在的路径均进入末次 metadata 核验；每个明确缺失路径进入负存在性复查。普通文件/符号链接核完整 stamp、父链及固定 link text，目录保留原实现的身份字段/父链比较，不宣称整个目录内容冻结。先前缺失而后出现、先前存在而后消失/改变、原复用项漂移、close 异常、工作未完、最终检查未完、输出短写或 H 非零都不能接收为完成。

发生工作错误时保留 first_error，继续在独立最终窗口尝试已观察集合的末检和容量观察；新的收尾错误只追加，不掩盖第一错误。程序只输出有限 JSON，不写宿主文件，不清理旧文件，不启动子进程。极端 stdout 超帽会输出明确失败摘要，Root 不得把它作为完整库存接收。只有新 H exit 0、complete/durable/terminal、双 EOF、完整 stdout SHA 以及 observation_complete=true、work_complete=true、final_metadata.complete=true、无 first_error/final_errors/close_errors 才可接受本次有限观察。qualification_ready 仍为 null。

## 4. 独立工作预算

申请 H300、256 MiB、CPU100；文件 requested/returned 各 128 MiB、read calls 4096、opens 16384、metadata calls 32768，路径深度 20，单文件块 64 KiB，最多 21 个本程序文件系统 FD 同时打开。stdin 精确 237,401 字节，硬帽 256 KiB；stdout 2 MiB。OS 解释器/stdlib 自身载入和文件系统 metadata 的物理 I/O 不由这个应用计数代表，不能称为零成本。

原观察的聚合返回吞吐约 6.01 MB/s，包含哈希和 metadata 时间；31 件的 83.96 MB 上界按这个历史比值约 14 秒，但不把它作为保证。240 秒工作门和 45 秒末检窗口是独立保守上限，仍可真实失败，禁止自动加时或扩大集合。完整预算在 BUDGET.json；短读由实际 requested bytes 和调用数共同限制，不用文件长度冒充其最坏请求量。

本次只读容量观察也不预留资源。尤其原失败的 capacity_before 已为 **18,772,254,720 字节**，早前 28,804,902,912 字节不能继续当作现值；当前值不足以证明 12 GiB 原有空闲门加 12 GiB 活动根最大包络同时容纳。原 qualification 的 12 GiB 空闲门、12 GiB 活动根、20 GiB聚合扫描帽、8 GiB H 内存及科学次数全部保持。不得从成功 inventory 自动启动迁移或科学资格。

## 5. 源码差量与当前执行边界

父观察器 `f335a91ffdde0eeb4073246799363dde2838e712` 的 reader、O_NOFOLLOW 父链、hash_file、metadata、proc、capacity、重复键 JSON parser 等 15 个函数全文未变。新代码只增加原 H1/原输入完整绑定、固定分区复用、负路径末检、独立收尾窗口和新报告字段。PARENT_DELTA.patch 的 **12 hunks、+218/−45** 已逐字正反重构。这个静态检查不是 Python parser 资格或宿主执行。

REQUEST.json 完整包含源码和 stdin，无 shell、无猜测 help、无 credential 读取或路由更改。新 key 是 `ndu-mm384-desktop-dependency-continuation-282018167c22-v2`；原已终态 key 不复用。本包仅可由 Root 审阅后单次派发。当前 actual H/result/compiler epoch/numeric epoch/transfer/13 项科学槽全部 null。此前准备中的 desktop epoch 源码草案继续保留，等待这次真实补全观察后逐项冻结；不是由本观察自动生成。

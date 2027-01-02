# 原字证据的有界 token 仓与持久保存边界

这是存储格式变更，不是数值简化。source/evidence_codec.py 接入原 control.Evidence，source/evidence_decode.py 独立恢复逻辑原字。原 3 MiB 单文件、20 MiB science 总量、480 文件、20000 journal 记录、23 MiB run、32 MiB artifacts 及所有 CPU/墙钟限均不增加。

## 原字语义

原 rational.wire(value) 仍生成相同 canonical ASCII JSON+LF。codec 不导入 Fraction、solver、graph 或模型，不计算任何分数；仅解析/分段已经生成的 JSON bytes。原 RESULT.private.json 与所有 save_bytes 二进制文件不编码，保持旧格式。

只把长度≥128 bytes 的完整 JSON string token（包括双引号及转义）放进全局单次对象仓。numerator_hex 和 denominator_hex 原字符串原字保存，不转十进制、不重算有理数、不截断。其他字节是 literal；token 引用是 exact-int ordinal。封套含原逻辑长度、SHA256、完整 segments。每个写入的封套都经独立 decoder 重构，并要求完整 bytes 等于刚才原 encoder 的结果。因此恢复的是完整逻辑对象及事件，不是仅保存六个摘要或浮点近似。

引用前对象完整记录先写入、fsync；首次文件创建同时 fsync 目录。每一次引用都从记录所在真实 regular 单链接文件以 O_NOFOLLOW/pread 读取固定段，核 fd/named 身份及稳定属性、完整记录长度/摘要/JSON字段。decode_object 核原 token 是完整 canonical JSON string。随后逐个比较“读回 token bytes == 当前原 token bytes”，最后再核完整 logical reconstruction。哈希只作索引与损坏检测，不能替代逐字相等。碰撞、同 ID 异字、错误顺序、未出现 ID、bool 冒 int、非 canonical、扩张超界都拒绝。

原字存储对象无前向引用：对象记录返回且 fsync 后才可能出现在持久 envelope 中。若对象已写但 envelope 在限额/IO处失败，对象作为原始失败前缀保留；不能称该 logical record 已完成。任何 EvidenceLimit 都沿原 worker fatal 路径，不静默降为完成 arm/identity winner。

## 大小、内存与文件预算

- 每个逻辑记录仍≤3 MiB；每个实际 token record/envelope 也≤3 MiB。
- 最小 token128B，3 MiB record 最多24576个 token，segments最多49153。
- 固定最多32768个唯一 token；索引只持定位元数据，不缓存全部原 token 大字节。
- token 文件目标块262144B；单个更大 token record 可独占文件但仍受3 MiB。创建与每个实际写入字节均计入同一个原 Evidence bytes/files 账。
- object header、引用、literal、checkpoint 清单全算输出成本；没有把字典或索引移到“免费”旁目录。
- 所有读写/JSON/摘要 CPU 实际包含在原 arm/worker/owner 时钟与进程限额中；不宣称免费。

每8个成功保存的投影闭合当前对象文件与 journal，产生 create-only CHECKPOINT_NNN.private.json；最终 close 再做一次。最多18清单、每件≤65536B，并计原 cap。清单链只列本次新闭合不可变成员的 path/bytes/SHA；每一成员之后不再追加。失效/硬退出可能缺最后清单，但此前对象/记录 prefix 仍在原目录，最终外层终态仍决定成功。

COSTS_AND_BOUNDS 所有科学规模和资源不变。新格式不承诺所有可能数值路径都能在20 MiB完成；任何有界 exact 系统仍可触位宽/输出/时间停止。

## 实测字节依据的严格范围

唯一 saved-byte inventory 输入是 Library v0 的 Same12_v5_Typing_Alias_r1_Actual_Complete.private.zip，7,043,918B，SHA256 8590fcf06014c23167b5ef4b9518a96b062040b51c06a860a35679f03b8c683d。
工具源 d5d63a5441e540d2f46894de4e52b9b40f1c89b0 先 Git 保全，实际3fadab exit0。0 Fraction/solver/graph/model；全输入前后原字相等。

75 science 文件/714逻辑记录（含642 journal），原13,496,292B；按文件名排序的一次字节模型：
-16167次 long token出现、4003唯一 token；
-出现原字11,593,842B，唯一 token原字2,435,822B；
-完整字典记录2,903,189B，envelope/未编码文件2,251,734B；
-合计5,154,923B，714原逻辑单位逐字恢复通过。

这是固定旧R1的字节模型，不是执行当前 Evidence 实现，也不是实测I/O开销。字典ordinal按成员排序分配，未来流式写入顺序可改变引用数字长度；新Schur事件与checkpoint清单另有实际成本。最近 warm96 原包已丢失，不能把旧35投影分析冒充其唯一体积，也不能线性外推128步成功。

原第一次 Library downloader 本地参数检查因绝对 destination 被拒绝，未传输；明确改相对 destination 后才成功取得原 v0。这两个工具结果均保留。其后按原字复制 tmpfs，不涉及 science 重放。

## 持久根与 Library 的分工

新 source/control.py 强制 package/private_inputs/artifacts 均在：
/home/qian-qi/HeptaRuntimeTasks/wsp-same12-schur-tokens-bd719729-r1
该路径属于 ROG 真实持久文件系统；禁止把唯一实际 run 放入 ChatGPT 临时容器或 tmpfs。owner与worker bind各作可用空间≥64MiB的当次只读门；这不是对并行其他任务的空间预留，也不能承诺宿主永不丢失。

worker不联网、不创建Library对象。Root在唯一执行期间/结束后只读取已闭合清单及其不可变小成员，通过正常Library接口做检查点，记录每次实际收据；上传成本单列。没有真实收据就不得声称已经Library保存。完整科学目录、control、stdout/stderr及全包仍必须保管，不能只保存公开摘要。任一上传UNKNOWN沿原身份追踪，不自动重放science。

本包只给源级实现和后续控制接口；真实 metadata、环境/可用空间、final source review、Root admission与外层终态都仍为独立实际门。

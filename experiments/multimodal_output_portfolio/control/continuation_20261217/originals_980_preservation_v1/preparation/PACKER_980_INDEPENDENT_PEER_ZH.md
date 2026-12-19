# 980 个训练原件打包与 immutable blob 上传：独立静审
结论：PASS_STATIC_IN_REVIEWED_SCOPE；本范围未发现阻止 ROOT 正常单次数据执行的源码问题。尚无本候选实际 ZIP 或上传结果。
绑定原审阅包 e637e7121b87906682c5f3732c8cddb2401b5155，加最终 PLAN 6629216ae6dce7964cfff7ee28bbf308a549515d 的纯标签修正。
源码 81075d09ef34c114a76fc48f885d6e949675dc59，462 行/22366 B；协议 4c6afce461d93726583d4f294d33eae9a600a227、PROCESS ccd294d623ee2313e005795be91c6203a4ea2818、CREATE dbbd98d57b9be44d543cb5cfdf4ca2f932c04ceb 均未改。
本审阅没有运行候选、AST/import、压缩、XOR、模型、网络进程或 H，也没有 tree/commit/ref 操作。

## 1. 全文及独立原件范围

已全文读 source 462 行、协议 49 行、PROCESS 18 行和 CREATE 全字段；PLAN 全部结构及 405 个内容索引作纯 JSON 逐 tuple 核。
两份父清单 67200badc908a2a83c1e7012fbfd2b0eec849225 与 cc78e2e454c019b8eab5ccfdee802baafb94dcbe 的完整 Git 原字重新核 SHA256、Git framing、字节数。
各清单 489 项加清单本身各 490；总 980 项、149903260 B。每项路径、精确 bytes/SHA 两字段、4 MiB 门及 17 checkpoint 集合独立核同。
去重键 SHA256+size 确为 405 项、59739360 B；checkpoint 13 种唯一原字，初始 1＋差分 12。空文件也作为合法原字保留。
CREATE 全部 base64 解回源 22366 B 逐字相等；正常 PROCESS 的路径/source SHA、desktop、180 s/1 GiB/CPU100/nice5 均核同。
最终 PLAN 只将各 489 个旧别名改为 typed_v2/completion_v1，双清单自身标签原已正确；精确 978 次替换重建全文相同，代码不读取 PLAN，实际生成 INDEX 原标签一直正确。
本轮没有读取 980 个实际磁盘 payload；这些读前/后验证仍是将运行源码的义务，不能用清单计算代替。

## 2. 原始路径、可逆性与完整 ZIP

collect_rows 先按固定 manifest SHA/Git/完整 schema 准入；所有路径逐组件 O_NOFOLLOW，叶须 regular、nlink1、size 精确，fd/叶路径 stat7 前后全等。
所有 980 路径实际全读和 SHA，不因内容去重而跳过另一别名；两份已读 manifest 复用其同一次验证原字。
根目录 fd 与原绝对路径末端再核；这不是跨全部文件的原子快照，协议已明确各自读取时点和 atime 范围。
BASE_SHA 路径排序先于其它对象，完整长度/SHA 已核。little-endian 定长整数 XOR 与逐字节 XOR 等价，a⊕b⊕b=a；没有 F32 解析或数值重算。
所有原路径映射仍保留；唯一内容 raw/XOR 编码只改变保存形式。12 差分都绑定同一 raw 初始对象。
405 对象加 INDEX/source/RESTORE 共 408 ZIP 成员。完整成员读取校验 CRC；另核编码 SHA、恢复后的原 SHA/size，再逐 980 路径映射核同。
最终 ZIP 原字还核 SHA256 与 Git blob framing及同 fd/路径 stat7。完成前保 partial；验证后 rename，立即更新 retained_path，再 fsync。

## 3. 容量、生命周期与失败保全

ZIP 写/seek 限 64 MiB，FSIZE 只有原 soft/hard 不更低才收紧；所有对象原长≤4 MiB、INDEX≤2 MiB、ZIP64 关闭。
64 MiB 是 archive 上界；加两份 index、双 1 MiB 日志、三个 64 KiB 元数据的最坏本地输出为 73596928 B＝70.1875 MiB，源码 staging 另计，计算独立吻合。
压缩效果、实际 ZIP 大小、磁盘空间及 170 s 内能否完成没有预填；容量/IO/截止失败保留前缀，原科学 run 不变。
源码、重复 ZIP 读回、请求编码和上传 I/O 在原件读取 149903260 B 之外；内存 base64 请求没有伪称零成本。
父未给 Go 安装 RLIMIT_AS，normal H MemoryMax/CPUQuota 是独立外层；1 GiB 不是本审阅实测峰值保证。
共享绝对 170 s 截止与 ALRM，gh 前严格 remaining>0，不在过期时补最小超时。独立 gh 进程组 TERM1/KILL2 清理，未确认退出不标成功。
最终出版取消 alarm 后仍靠 180 s 外层；极端阻塞/硬杀可能缺 receipt，不能将残留文件或 missing JSON 当零成本/未上传。
failed partial_index、原 archive、intent、日志均保留；读取成功计数与完整归档通过分开，不能因写失败抹去已花工作。
日志读取异常时原日志仍留，但可能尚未生成完整 digest；协议未声称所有异常路径都已完整哈希。

## 4. 单次上传与权限边界

唯一 subprocess 为 /usr/bin/gh api --hostname github.com --method POST 指定本仓 git/blobs；无 shell、账号轮换、tree/commit/ref 或 caller retry。
POST 前 archive 再全读 SHA/Git，请求经 stdin，不写超过 FSIZE 的大请求文件。正常凭据环境沿用，清除 debug/trace 开关，不输出环境/token/base64。
首次启动尝试前置 outcome=unknown；只有 exit0、进程组消失且 response.sha 精确等于本地 ZIP Git SHA，才标 acknowledged_same_git_blob。
timeout/nonzero/缺 SHA 保 unknown；不能推断服务端未保存，更不能自动再次 POST。普通 gh 内部 HTTP 行为不冒称由此源码完全控制。
ROOT 报告的既有 gh push 权限未在本审阅重探；实际运行及后续 Git 原件接收仍由 ROOT 负责。
本门只审保存/传输固定原件的构造及验证逻辑，不增加原模型科学预算、不重做科学验收，也不补未保存的反事实 payload。

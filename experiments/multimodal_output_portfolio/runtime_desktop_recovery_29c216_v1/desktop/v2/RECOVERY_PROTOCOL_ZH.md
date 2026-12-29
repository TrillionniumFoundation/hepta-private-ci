# Desktop V2：固定环境准备的显式网络恢复

## 已观察到的失败

V1 准备的真实 normal 是 `1a2bc4a9910-49c7-73ec`，终态 exit 1。完整 REPORT 为 17127 B、SHA256 `35882d314175e68320800d2662101deb9a8001208cf3bcc1dc8c2dea93eb6a05`；命令列表空，0 pip、0 模型、0 target。它保留 18 个下载任务记录和 4,615,155 个接收字节。av 与 hf_xet 各保存 1 MiB 后出现 read timeout。14 个条目完成；另两个条目长度已到期望值，但停止信号中断后验，不能据长度追认为完整。

V2 是新源码、新 root、新 key 的一次独立环境准备，旧 V1 源、normal、receipt、归档和 partial 文件全部保留。它不重发 V1 请求，不把 V1 的失败结果改为成功。

## 唯一新增文件读取与复用规则

旧输入只限固定 V1 wheelhouse 中原 recipe 的 39 个准确文件名，以及已固定 SHA 的 V1 REPORT / RECEIPT；不扫描用户目录或任意缓存。先完整读取每个实际存在的 wheel，核稳定 fd/path、regular、单链接、owner、0600、长度和完整 SHA。只有与同一固定 recipe 完全匹配的文件才可逐字复制到新 wheelhouse。复制时再次核原 fd 与路径身份、实际复制流的完整 SHA/EOF，fsync 新文件并完整读回，最后核旧 inode/owner/mode/内容身份没有改变。

旧报告的 `complete` 只作为历史字段保留，不是复用门。旧报告中全长但未完成的文件，只有本次独立完整核对通过后才可作为本次新复制的输入。所有不完整或异字的旧文件保持原样，仅为新目录安排一次完整 GET；不续写旧 prefix，不拼接未经认证的块，不修改原文件权限。

新模型根仍使用已有原目录。15 个模型资产和 11 个 Transformers 源、39 个 wheel 的 URL/长度/SHA 均不变。1.49 GB 权重不下载、不复制；仍仅允许按原 recipe create-only 恢复实际缺少的五个小文件。

## 下载与资源边界

新完整 GET 使用 `HTTPResponse.read1`，每次最多 64 KiB，socket 等待上限 60 秒且开连接时不超过实际剩余 work allowance。每次读取前检查同一绝对 work/CPU 门；四个线程和最大五次合法重定向保留。所有完整文件仍必须核全长、EOF 和 SHA。这里改变缓冲读取方式与有限 socket 等待，不宣称修复网络本身。

初始下载任务仍至多 44；自动重试仍为 0。新请求按声明大小降序、目的文件名排序提交，实际开始/响应以原返回记录为准。完整复用文件不再 GET。`opener_entered` 与 `response_received` 区分本地任务进入和真实响应；没有返回时不声称服务已经完成。全量公网 body 上限仍为 289,804,235 B；本次成功要求实际网络字节恰等于新计划完整文件之和。旧 V1 接收字节单列，不计成零，也不与本次重复读取混淆。

总预算与 V1 完全相同：work 900 秒、closing 120 秒、normal 1080 秒；父 AS 4 GiB、CPU soft/hard 240/270，实际组合 work CPU 225、成功 closing CPU 235。五个 pip/环境子命令及其原独立限制不变，全部进程 CPU hard 的保守和仍为 495 秒。closing 到绝对期限硬退出，不因网络或归档重新授时。prepare ZIP 32 MiB、共享树 6 GiB / 50000 文件、初始空闲盘 8 GiB及可用内存 20 GiB门均保留。

## 精确源码范围

相对 V1 科学 payload，只改变四件：`controls/desktop_prepare.py` 的上述恢复读取/下载逻辑；`desktop_io.py` 和 `desktop_contract.py` 的独立 V2 root/key；`DESKTOP_ENVIRONMENT_CONTRACT.json` 的新路径与显式网络恢复合同。其余 35 件原字继承，包含四模态 F/R、共享 W VJP、全部 typed 保全/独立读回、ep_entry 数值及资源门、完整 normal/环境准入。科学调用矩阵、目标、费用、精度均不变。

V2 源只在新 `/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v2` 物化。根审核并安装后，唯一 CONTROL prepare 生成新的真实 normal 请求。准备成功和全部原件门仍由新 F 入口完整核验，未成功不得运行 F。V1 的已生成 F metadata builder 固定绑定失败 job，因此不用于 V2；新 F 控制元数据另按 V2 源 MF 和真实成功 job 生成。

作者阶段只做源码/差分/AST/compile，0 下载、0 H、0 模型。网络恢复是否成功、完整环境是否落地、F/R 实际是否完成，均是根后续的真实执行结果。

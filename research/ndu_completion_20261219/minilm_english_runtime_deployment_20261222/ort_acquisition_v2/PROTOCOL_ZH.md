# 单件 ORT wheel 的明确后继

本包只取得同一个固定 ORT 1.24.1 / CPython 3.14 wheel。原部署 H 1a2b229feb6-d253-2f274 已失败，完整失败保留在正常提交 0638a45be5cfe2b985433c5481b1390ce74d0a15。旧文件不是有效 wheel；本包不会改写、删除或重派它。

新入口使用独立 ndu-minilm-ort-acquisition-282018167c22-v2 根。Root 审核七源和 freeze 后，填 AUTH 的 approved、original_failure.accepted_by_Root，生成该 AUTH 的完整 SHA，并使用 REQUEST 的唯一新 identity 启动。所有旧实际 pins 已从正常 ref 全文读取，模板内的新 actual_acquisition 与 actual_H 仍为空。启动前对旧七个输出、旧 manifest、旧十一源及 freeze、旧 prefix 共 21 个原件完整读回，字节和 metadata 必须稳定；旧 receipt 必须保持 deadline -9、双 EOF / wait / ECHILD / group absent / subreaper restored。

前缀先以只读方式取回并复制到新 wheelhouse 的独立 .prefix 文件。原 1,572,864 B / af7b1813… 完整身份必须匹配，原纳入 RESULT 的 metadata 也必须相同。新的 copy 完整读回后才可发网络请求。没有 HEAD 探测、自动重试、替代源或重定向。

唯一 GET 采用原已解析 files.pythonhosted.org URL，Range 为 bytes=1572864-。206 必须返回精确 Content-Range bytes 1572864-17097530/17097531；它只向新创建的候选文件写入已核 copy 和剩余 15,524,667 字节。若服务器返回 200，候选文件从零接收完整内容，copy 独立保留，不将 200 内容附到前缀后。两路均要求最终 17,097,531 B / 557753ec345efa227c6a65139f3d29c76330fcbd54cc10dd1b64232ebb939c13。没有 ETag 的旧历史不被伪造为 If-Range 证明；最终完整 SHA 才决定接收。

原 Owner7 字节不变，负责唯一子进程的启动和关闭。网络总时间为 900 秒、每个 socket 阻塞最多 10 秒、Owner 为 930 秒、H 为 1080 秒。旧实测平均约 26,214.4 B/s，按同速率完整响应约 652.22 秒，续传约 592.22 秒；这些只是预算依据，不是吞吐保证。256 MiB / CPU100、64 MiB 新根、原 2 GiB free reserve 均显式检查。普通 TLS 默认 CA 与 hostname verification 保持开启；CA trust store 本身没有被固定成数值 epoch。

成功必须同时具备：新 Owner 完整闭合、子记录 complete、整个 wheel 独立读回、旧输入与本源及十五个 Owner runtime 原件首末完全相同、末端 RESULT/MF 写入读回无 close 错误，以及 Root 取得新的 H0 完整终态。单独 RESULT.passed 不足以通过。失败保留首错、日志、新 prefix 与所有旧记录；若 group absence 未成立，不哈希可能仍有 writer 的新 wheel，也不宣称其 inventory 完整。

网络计数是 response.read 成功返回的应用层 body 字节；TLS、HTTP headers、内核缓冲和失败 read 中不可见数据不计成零。源/文件读取及写入各有独立上限，完整费用见 BUDGET。没有下载其余十九个 wheel 或六个模型文件，没有解包、METADATA admission、pip/venv、ORT import、模型 forward 或科学资格。本次 wheel 接收成功后仍须新的有限部署衔接才能安装；原 20-wheel hash/METADATA 闭包与原十三项资格保持。

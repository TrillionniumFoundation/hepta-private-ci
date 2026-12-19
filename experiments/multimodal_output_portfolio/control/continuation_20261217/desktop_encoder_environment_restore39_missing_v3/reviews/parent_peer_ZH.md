# Fixed39 第二次 missing-only 续传 v3：父门独立静审

结论：最终准备包 fc54c13b368516e92e3681bb516651ee9d233856 在本范围未发现静态阻断，可交 ROOT 按真实输入与正常资源门决定唯一新尝试。当前磁盘验证、下载完成、39 包安装与新运行结果均没有由本审阅产生。
最终 parent 26cc1b461508718a194124175b24a56474a67667：460 行 / 31,240 B / SHA256 14ef49f7a1a8bafc1c1c8edeca4a1a6c306ed94da724d22dba4e12942c9276dd。
最终 child 81295b4bbc4cb33ed54cab2d864d2348f059ca71：230 行 / 12,086 B / SHA256 0572ee36d73a9f9ec07b3d6b0236b00f21d2764d9cadd68b29a94936443b1521。

## 1. 完整阅读与最小变化

父 460、子 230、合同 830b2a57a408619d5cc42a45b45dedd25952404f 的 51 行均全文实读。精确 delta 3161336d05ac68fa7128fe11832bf62fd9f90af8 的父 16 组、子 6 组均独立正反重放，完整恢复旧 8e9759910f434c0885eb925b1d0fbdae28f1f355 / d75f082dfeb8643c5b46e58c9550ce2c8c96cfab。
父 10 个、子 9 个声明保持的函数逐文本核同；新 previous_plan 不与旧 coalescing 的 previous 局部变量混用，作者未执行草稿的碰名修正被完整保留。
原 helper 89988ff0a77aadd1f4a5c45ac26edacdc3ad92f3 本轮取回原字，重新读顶层、file_read/exact、run、save、完整 verify_installed 及 main guard；其此前 499 行完整独审不因本轮而冒充再次全文审。
固定 helper 只以非 main namespace 载入；顶层是标准库定义、常量和时钟/内存状态初始化，没有调用旧主流程。新 START 在首次受限读取前覆盖，随后 ROOT/R/EVIDENCE/ACTIVE/UNSAFE 均绑定新尝试。

## 2. 旧失败与真实来源链

分别保留第一次 7343 与第二次 74a8 的 start/status/receipt 原文、下载超时、已知 group_absent 及未开始安装事实；正常 second STATUS d1f2deaa3e3cf29c59eefe5db19f501d557890f9 和 receipt 9256c9d4541eff96cb95fe46553546c525810671 另取 Git 原字核同。
新 previous_attempt 验原 job/request digest、原 source/input/plan、第一次 history、第二次仅一个下载命令及清理结果。它在新网络前全读旧 input.original.json，与固定 5f100405bc8aca8502342ad6fa9c9a3b65bc5eb9 身份及新扁平原字符串逐字段比较。
本轮独立取旧 513,415 B INPUT，与新 589,766 B INPUT 的原字段全等；原计划/原 H/record 字符串不重写，宽 stat 数字不经 JS 重串。stdin 门实际由 2 MiB 收紧为 1 MiB。
新 62+24 条 record 原字共 135,164 B，分别逐条对真实旧 receipt evidence 的 size/SHA、原 request spec、HTTP 范围、完成位和实际写入计数核对。它们只是已收到的声明原件，不是本次磁盘 payload 已获复验。
父在任何新 GET 前完整读取每个旧完整 payload 的 SHA/size/前后 stat，19 whole wheel 也先重读再独立复制；当前身份不符直接失败，不把缺失/变更静默变成新下载或采用旧 partial。
这些前置读取来自精确旧 task 路径和保存的原身份，保持 O_NOFOLLOW、regular/nlink、canonical path 与稳定 stat 检查；不是不可变租约或额外权限。

## 3. 覆盖与安装边界

独立纯数据检查确认旧 62 部分为 57,905,786 B、第二次 24 为 168,127,699 B；余集仅 c020/c024/c026–c033，共 59,617,985 B，9 Range 加 1 full，单请求至多 8 MiB。
24+10 的 specs 是原 34 中的原项，ID 不变；与原 62 共同覆盖原 287 个逻辑片一次，各包范围连续无重叠。加原 19 whole 的 4,124,324 B 后，39 whole 总数值为 289,775,794 B。
以上只是原计划数据的覆盖证明。实际传输仍须 exact URL、206/200、Content-Range/Length、ETag/Last-Modified、完整流写/fsync/full-disk SHA，任一失败保原错误并 ABORT；不重试或重派。
组装时再次逐片读盘，独立读取最终 whole SHA，wheelhouse 名字集合和 39 份 METADATA 固定检查继续保留。
从 TARGET.mkdir 到 verify_installed 调用的 venv / pip bootstrap / 离线安装 / pip check / layout 代码逐字不变；原官方 pip 入口身份、--no-index/--no-deps/--require-hashes/--no-compile、39 distribution 与逐 RECORD 完整文件核验、十 Transformers 源和 runtime_lock 精确门保持。
没有模型导入、ABI 或 encoder forward 验收；新环境成功仍不授权后续科学自动启动。

## 4. 请求、共同期限与失败保全

PROCESS 75b124747d135b9d58d9709e7b80e6920cf00e34 的 source/stdin SHA、原 stdin 字节、新路径和系统解释器逐项核同；两 CREATE 仅四个支持字段，expected_version=absent，base64 解回源码原字。
新 task 与 TARGET 仍须不存在；旧两 task、原 receipt 和已有 partial 不覆盖或删除。明确新版本/new key，非 unknown 尝试自动换 key。
单次 900 秒外层、840 秒 checkpoint、4 GiB、CPU 100%、nice 5、4 线程、20 秒 socket、下载 360 秒和共享安装 360 秒完全保持。原 helper 的每次 wait 仍扣同一父 START，正 remaining 安装门保留。
新来源复验和组装也耗用该 840 秒，不能保证所有工作完成。三次尝试名义外层 2700 秒/下载窗 1080 秒已单列；两旧 wall/CPU 保原值，未知网络费用保持 null，RSS 不相加。
metadata 8 MiB 是 receipt 前事后观察门，final receipt 为 2 MiB写入门；它们不是 OS 总磁盘 quota，硬取消也不保证完整末态 JSON。正常失败仍保已完成 record、partial、命令日志和原错误；未知 child group 阻断成功。

## 5. 独立核对及限定

649 项纯文本/JSON核对在 044408cbce1b3d110f0a0598523f13975aa38df4；另保留 reviewer 首次把字符串 ID 集合误与 request object 比较而产生的余集检查失败，随后改用 id 得精确 10 项。候选源没有因此变化或执行。
本轮没有候选 AST/import/编译、下载 body、读远端 payload、H 调用、安装、模型运行或 Git ref 变更；ROOT 的正常实际流程仍须独立产出 disk admission 和终态。

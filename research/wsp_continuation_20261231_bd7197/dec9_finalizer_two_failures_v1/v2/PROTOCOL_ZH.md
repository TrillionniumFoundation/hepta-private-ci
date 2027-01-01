# Dec9 收尾最小补丁：一次保存字节打包回归

## 身份与范围

本目录为独立的 packing-only 组件，执行身份 wsp-bd719729-dec9-finalization-packing-component-v2。原 Colab 科学任务及失败记录不修改，不调用 execute_package、submission_main、任何 worker、模型、forward、梯度、RNG、H 或 SDK。原 source/cloud_entry.py 与两份 Pocket 静态修复说明逐字保存于 original/。

本补丁不是新的完整云工作流资格。未来实际 Colab 执行必须重新冻结源码、环境、execution/science identity、独立审查与 Root admission；不能复用已失败的科学 namespace 或旧 admission。补丁模板保留旧 KEY/TASK_NAME 字面量，仅为显示最小算法差异，当前不准直接运行它。

## 最小改变

all_task_files() 改为 lstat/scandir 只读库存，最多8192个目录项、深度32、合计1GiB文件内容。拒绝 symlink 和非普通文件，记录 (dev,ino,mode,size,mtime_ns,ctime_ns)；遍历目录前后确认身份，返回按绝对路径排序的文件清单。此清单不声称内容 SHA 已核。

export_artifact() 先用原始路径规则剔除 raw/、official/，并在原内层 ZIP 存在时只保留 execution_once 中的内层ZIP和 OWNER_TERMINAL；之后才对真正入包成员调用原 descriptor。选中成员在散列前后都须匹配库存身份。公开 manifest 的键、路径、字节、SHA 结构不加库存内部字段。

最终 work_bytes=sum(...) 原语句不变；其被调用的库存已只读 stat，避免再次散列整个 TASK。原被丢弃文件的 SHA 从未在这里与某个预期摘要作比较，此处去除的仅是无用途的内容读取；它们的先前科学/内层归档资格不得据此省略。

原内层归档、外包 SHA、ZIP 成员 CRC/全字节SHA回读、manifest 原字回读、文件/目录 fsync、32505856 B ZIP门（另保留1MiB summary）、1GiB工作区门、590/594/600墙时及单 scientific-child guard 原字保持。没有新增 owner 进程。cloud_entry 中原 CPU 继承配置与原 supervisor 后续20/21 CPU限制不改。

新增的目录项/深度/普通文件门收紧了可接受树的定义；不声称对特殊文件、超过边界或并发变动树与旧代码等价。身份快照也不冒充敌对文件系统下的 OS 沙箱或原子 snapshot。

## 唯一保存输入

原已回收 ZIP：
/dev/shm/bd719729_wsp/dec9_colab_actual_v1/DEC9_CURRENT_SOURCE_COMPLETE.private.zip
17147815 B，SHA256 a554fcdd591bf27be0f884bca8f303e4731056f48a8a983197b6b1acc29b7a28，26成员。

其中原内层ZIP：
execution_once/DIAGNOSIS_CURRENT_SOURCE_EVIDENCE.private.zip
16763032 B，SHA256 c206d17a6d09291d60a88abb80419d069731976f18a13d872cecaac0f1d22155，1700成员。

夹具只从这两层保存原字恢复1707个唯一 TASK 文件，依据两份原 manifest 的绝对父路径映射至新私有目录。所有重复映射须字节长度/SHA一致。原 inner ARTIFACT_MANIFEST 自身另显式恢复为 execution_once/ARTIFACT_MANIFEST.json。没有重建旧实际未保存的临时文件，也不把本夹具冒充原 TASK 全盘快照。NPZ、模型、IDX 均当不透明字节复制，不解码数组或标签。

## 冻结的三个病例

1. 内层ZIP存在：旧/补丁各调用 export_artifact 一次，原筛选得到25个保存成员加一个新组件 manifest；各实现随后各调用一次全 TASK 大小检查。对26个包内成员逐个读取、精确 bytes相等，并核保存源SHA；manifest完整JSON语义相等。
2. 内层ZIP暂不在TASK：仅在新私有夹具把该已保存ZIP移动到同次run的保留目录，所有其余原字不变；旧/补丁各调用一次 export_artifact，得到1673个保存成员加manifest。状态明确为预声明的保存前缀组件病例，不伪造任何新科学失败。比较1674个成员；finally把原ZIP移回。
3. 预声明 symlink 负对照：在新私有夹具增加一个不含新数据的 symlink，旧/补丁库存均须拒绝；完整拒绝记录保留，再移除该夹具链接。

所有恢复文件在末尾重新SHA核对，并再次核原输入ZIP与源码。只允许这一次组件入口；即使失败也不重跑、删除失败或调整门。没有其他 fixture、模型或优化。

## 源抽取、计数与预算

测试通过 AST 选取原字 need/sha/wire/descriptor/all_task_files/LimitedFile/export_artifact 定义；补丁另取实际两库存常量与签名 helper。未执行任一 cloud_entry 模块顶层/传输/科学入口。目标函数逻辑原样，I/O 计数只包装真实标准库句柄并透传读写行为；descriptor 的包装仅计数再调用原函数。

read_bytes_returned 是实际 file read/readinto/readline 返回的字节；ZIP 底层读取计压缩容器字节，不声称操作系统物理IO。descriptor_content_bytes 是成功完整文件散列的逻辑字节，和file API读字节有重叠，不能相加。每实现的 CPU/wall 含其 export 与最后尺寸门；归档等价复核、夹具复制、末尾原字核另列阶段。所有计数均为实际返回计数，不推断异常后未返回工作量。

唯一进程限CPU soft9/hard10 s、AS512MiB、CPU0，内部wall28 s，外部GNU timeout KILL30 s；不启动任何目标子进程。计时涵盖保存输入物化/两实现四次打包/负对照/结果输出，外部30 s覆盖解释器启动。预先冻结环境及只读关键运行库身份，不称完整操作系统闭包。

原科学源码和旧失败始终不动。只要有一个病例、身份、上限或恢复失败，组件结果失败；所有已写包/记录/首个失败阶段保留。不能拿本机 packing-only PASS 推断原20/21 CPU云收尾必成功，也不能反推之前失败的signal编号。

## v2 修订与原失败

v1 唯一入口 exit1，因 private_fixture 父目录未建而在 task.mkdir 失败。已完成原ZIP字节读取/SHA，原版及补丁的export/descriptor/inventory目标调用均0，records=[]。v1原件保留于独立树7259c98fabc008f2c39527dac28c7485d9a946d2。Root另授v2一次；仅为夹具mkdir增加parents=True并使用新执行身份，finalizer补丁、所有病例、预算与门不变。不把v1改成成功，不自动继续第三次。

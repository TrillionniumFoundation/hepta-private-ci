# N7 CPU 源安装器独立窄审

## 结论与范围

所审冻结安装器和请求接线未发现确定的源码阻断。这是纯源码安装准备的审查，不代表远端安装已发生，也不替代后续正常终态、完整源码回读与静态归档验收。原 H 镜像请求仍为 UNKNOWN；没有重放、换 key 或发出远端调用。

完整读取对象为 PREPARE_SOURCE.py、PREPARATION_PLAN.json、READY_HANDOFF.json、LOCAL_STATIC_REVIEW_HANDOFF.json、INSTALL_PRECONDITIONS_ZH.md 与正常请求；源包只核整字节及压缩解压同一性，没有重新语义审阅候选 167 件或运行候选。精确文件身份与阅读范围见 READ_SET.json。

## 已确认的连接

正常请求以 ROG 的 /usr/bin/python3 -I -B -u -c 执行冻结安装器。argv 内源码、stdin 内保存的 preparer 原字和其 SHA 都与 15,085 B 的 eac7f9fe… 文件一致；stdin 的 gzip 与固定压缩包原字相同，解压结果与 ac00d81f… 完整包相同。九个只读字节/字段谓词均通过。只对安装器做了一次 AST 数据检查，确认换行、反斜线和 NUL 均是预期实际字符；没有执行 AST 或候选 code object。

安装器先检查 gzip/完整包/两个 manifest 的固定身份、所有成员的 UTF-8 原字与唯一相对路径。完整命名空间为 frozen_source 的 162 成员加清单，以及 execution 的 3 成员加清单，共 167 文件。相对路径拒绝绝对路径、点段、反斜线、NUL 与其他顶层；固定包 SHA 是额外身份边界。

在创建新安装根前，安装器完整读取并核对 10 份 CPU 锁及环境 normal 元数据镜像，要求原路径、长度、SHA、文件归属、单链接、无符号链接与读取前后身份相同。这层没有读取模型、观察、媒体或目标。当前未闭合的镜像不会被本地副本替代。

## 写入、归档与失败

新根唯一为 /home/qian-qi/work/ndu-modal4-prospective-evaluator-29c21622-cpu-v1；根 exist_ok=False，文件 xb，已有根拒绝合并。写后逐字回读，文件和目录同步后再全源回读。候选 Python 只 ast.parse 和 compile：121 科学源加 2 执行器；无 exec/eval/候选 import/下载或环境修改。源码准备计划与未来 N7 运行分离。

静态 ZIP 计划包含 174 成员：全部 167 原源、6 项准备原件和完整清单。源码规定精确唯一成员顺序、全成员 SHA/CRC/EOF 与 ZIP 整体稳定身份；ARCHIVE_RECEIPT 和最终 PROCESS 在归档后另写，不被冒称已包含在自引用归档中。成功输出总量为 177 文件。普通成功必须再结合实际 normal 终态和完整两流核验，不能只看提前写出的 STATIC_REPORT。

根创建前的错误仅能由原 normal 两流保全；根创建后的主 try 保留已写前缀，并在失败路径 create-only 写 FAILURE、记录已完成成员、source_after 前缀和已有归档身份。失败写入不会被 150 秒 cooperative 门本身压制，但外层超时或 I/O 故障仍可能只留下 normal 原流；源码没有承诺不可实现的失败封口成功，也没有自动重装。

## 资源与尚未满足的条件

请求上限保持 normal 180 秒、主体 150 秒、CPU 90/100 秒、512 MiB、1 CPU、nice 15；单源 1 MiB、总源 4 MiB、归档 8 MiB。30 秒是外层与 cooperative 门之间的收尾余量，不是保证所有故障都能封口。

安装当前仍等待正式 H 通道与原同 key 元数据镜像闭合。本审查不授权新 key，也不把旧 UNKNOWN 认作未执行。未来 CPU 公共 31 文件、真实 plan identity、七窗口和 28 forwards 均不属于本次安装成功范围；占位值继续拒绝，不应补造成功输入。

本次未改冻结源、请求、计划或其他作者原件；没有远端读写、START、模型/native/codec/目标/窗口/资格或科学重跑，也没有 Git 操作。

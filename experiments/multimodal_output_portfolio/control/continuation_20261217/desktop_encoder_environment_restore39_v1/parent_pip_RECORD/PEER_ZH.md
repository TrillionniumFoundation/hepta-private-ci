# Fixed39 科学环境恢复：独立静态审阅

## 结论与固定身份

在已冻结的输入、正常安装流程及明确失败边界内，两处实质问题已由最小源码修正闭合，未见剩余本范围静态阻断。本结论支持 ROOT 审定后的单次正常环境准备，不等于环境、ABI、模型或前向已经通过。

父程序 `89988ff0a77aadd1f4a5c45ac26edacdc3ad92f3`：499 LF 行 / 29,914 B，SHA256 `54990b9c3d6c8ac0549b979719c1b82b2c8946e1371dae5c8df401173b0f1f28`。
子程序 `df1ba9c641dd66fbd5b3ded000cf13ccc9b26cd5`：197 LF 行 / 9,667 B，SHA256 `26f14fdce7997488fca22257273a647e7b4168bb5a2c59566dd5b6fd7f8117de`。
最终合同 `4e2ac353299bad6585c8badc2594d8c9803c44e9`、PROCESS `3ab77321fae52cceaa0b8b5ba503dc9f575f53fe`、来源闭包 `169279eb44b0f81bebbbf1cb2925bcb97e7b859a`，作者最终包 `24421e8e52819e759521bf6402659e5255cd4275`。

## 两处问题与精确修复

1. 子程序的 finally 原来直接保存段记录；save 本身抛错时未设置 ABORT，其他排队任务可能继续获得 GET 资格。最终仅包住此 save：异常先设置 ABORT，再原样 raise。原前缀及已保存记录不删除，不把失败写成成功。停止仍是协作式，在途操作须到其检查点。
2. 父程序原来把第二安装命令的剩余时间压到 max(.01, remaining)，过期窗口仍可能启动命令。最终先要求 remaining>0，再传原剩余时长；同一 end、共享360秒和父840秒截止不重置。
3. 其余一处仅为父程序绑定新子程序 SHA。三处文本替换已独立正反重放，精确恢复旧 `826c3600b92a96c68b7d4aa6c55bd86af3b915c5` / `273e3c95b7a5f43ce5f5f0014309e43c6d60782e`。没有候选执行或 AST。
4. 合同六处替换也已正反逐字复核：计划内287请求可排队；无自动下一阶段；资源取样先于末归档；二进制不是完整stdlib闭包；新venv必然改变父目录条目；上述两修复均准确表述。

## 原输入与身份核对

INPUT `a879fed7f98100f310358ecdc72548ca240af4d5` 306,604 B、内嵌 PLAN `358477faba9bb725d0b38d639e3ab2ef65e094e2` 117,709 B 原字不变。四份原文独立重算 Git/SHA/长度；纳秒数值保留原字符串，未经 JS 浮点重串。
四原件是观察记录 `c92f90d37e8da62eefb8a2e5243da5ed525aa958`、原依赖闭包 `604b926f698ea01cf91c3df9a8b420cf1a2a66ed`、原锁 `2e57ba51cea8f9188b8099881d92517a9f99a4bc`、CPU HEAD `1ccba6a95b66b6ebff6147e7a4bfb92e46a56735`。本审阅没有重新观察现场文件。
39唯一包的版本、完整wheel文件名/URL/长度/SHA、METADATA身份及有序依赖逐项比对，319项数据谓词全部成立。19复用wheel为4,124,324 B；20下载wheel为285,651,470 B；总289,775,794 B。
287个分段逐wheel连续、无重叠、完整覆盖，单段≤1MiB；两CPU wheel的冻结条件头与原HEAD相等。旧cookie没有重放。14旧RECORD及19复用wheel的33组stat五元、大小和宽整数词法另外独核。
PROCESS全文只有父SHA级联，stdin精确等于固定INPUT；900秒/4GiB/CPU100/nice5及原cwd/解释器/idempotency key均不变。两CREATE仅host/path/data_base64/expected_version四字段，absent与完整源base64逐字相等。

## 下载与正常安装

下载保留正常代理/TLS，限定冻结HTTPS来源，拒绝redirect；200整体与206范围各核精确长度、Content-Range和编码。段flush/fsync后独立全盘hash/stat，父程序还须在子exit0/整组absent/287记录complete后逐段重读、整wheel拼接与再读。片段hash不被当成整wheel身份。
19复用文件必须匹配观察hash/stat，副本重读；缺失不回退下载。全部39完整wheel及唯一自身顶层METADATA核过后才创建精确缺失目标。未新增清理、换镜像、安装失败重试或自动模型阶段。
另外直接从官方 `pypa/pip@24.0` 正常Git取回 `src/pip/__main__.py` 与 `pyproject.toml`，分别等于 `5991326115fe5026470165b387ba2bc78bceb006`、`7496a08ee2cb42f4df71cc07975a9a8154f6ed2b`。官方入口支持wheel内/pip CLI；项目Python>=3.7，未列基础运行依赖。没有用私有安装函数替代正常pip。
venv使用without-pip/copies，三份可执行文件核系统完整hash；pip24及其余38包使用本地hash requirements、no-index/no-deps/no-compile/only-binary/require-hashes。正常pip check、目标prefix/site/version及未加载模型模块查询仍为必须真实通过的命令。

## RECORD、旧源码与锁

安装后显式site路径必须恰好39分发及原锁版本。自身RECORD限定两段.dist-info/RECORD，vendored RECORD仍只是payload；每行核目标内regular、非symlink、nlink1文件的完整hash/长度/前后stat，仅自身RECORD可无hash；重复拥有或site内未列文件拒绝。
保完整新RECORD与逐行索引。14份旧RECORD按固定旧路径全读、核观察身份，明确排除pyc、旧console scripts及生成的own-dist-info元数据；其他payload逐项比新已验证字节。原旧记录保持在原证据目录，未宣称新档案再次包含其正文，也未从旧RECORD推断旧wheel归档身份。
新环境十个Transformers源须实际核原bytes/SHA/Git。独立按固定版本及原tuple重建应有runtime_lock，逐字得到原2,971 B、Git `2e57ba51cea8f9188b8099881d92517a9f99a4bc`、SHA256 `d42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623`。这项静态重建不代替候选对新安装文件的实际检查。

## 资源、进程组与失败出口

单个正常desktop请求为900秒/4GiB/CPU100/nice5，父检查840秒；下载≤360秒与共享安装≤360秒均受原父剩余时间约束。venv/check/layout和纯验证也占同一父窗口；末证据出版仍受900秒外层约束。网络四线程、20秒socket、固定287请求不变。
实读cgroup leaf与可见祖先、原rlimits、空闲磁盘；不抬RLIMIT。网络前允许完整最大wheel，安装前还核完整解压成员FSIZE，分段不规避大文件门。磁盘数值只是观察，CPUquota不是物理独占核心。
absent/cleanup/run/stop/resource_state五函数与既有 `5f00bbb0fcc7a9ba9638b98dbac1acef79c2eb4a` 逐字相等：命令独立进程组，TERM/KILL两秒清理与真实absent观察，未确认整组消失阻断后续命令。旧基线其余函数不冒称本次全文语义复审。
8MiB汇总是末归档前实际验收门，final receipt可另占2MiB，不是整个目录/失败输出硬quota；段记录256KiB、普通证据2MiB、ledger4MiB、安装验证4GiB/60,000行仍保原门。完整wheel/片段/venv留远端，不搬入主工作区。
硬杀、I/O或出版失败可以没有最终receipt；原前缀及半成品保留，不能称完整、无工作或零成本。最终归档错误也可能只留外层日志/已有文件，合同未承诺所有异常均有完整JSON。
CPU取样为父及已回收子的分列与和，RSS分列不相加，取样先于末归档，不能代替H完整终态计账。二进制与源hash/stat不等于完整stdlib/OS闭包，也不是不可变执行lease。

## 可接受结论的边界

最终源可进入ROOT正常审定的单次准备流程；真实下载、安装、deadline、磁盘与证据门都仍待实际结果。environment_restored=true只覆盖wheel/METADATA/RECORD/pip-check/旧锁匹配，不覆盖ABI、模型加载、12或64forward、自然bank、encoder、训练或NDU收益。
本审阅只有正常Git读取、纯文本/JSON/身份与整数元数据检查；没有候选AST/import/运行、wheel body下载/安装、H调用、Git tree/commit/ref变更。官方原文与冻结原件边界已分别记录，不以作者425项计数替代本独立核对。

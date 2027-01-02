# Clock4 R3：固定解释器与失败保管的独立控制修订

## 1. 状态与不变范围

本文件描述尚未派发的控制修订。四份 clock Rust 候选、两份真实父像、七个指定测试、Cargo 特征、Bazel 门槛、14 个 worker 阶段及全部 CPU、墙钟、磁盘和原件预算均保留 R2 身份。生产来源仍为 R70 commit `4ef693bc37ca94730c9626cc913f6c5f910d0e20`；完整生产树及依赖元数据的实际只读核对记录仍是 `R70_SOURCE_RECONCILIATION_R2.json`。

R3 保持 `execution_enabled=false`、`status=UNBOUND`，工作流条件仍为 false。没有启动新的 Python 环境 probe、Cargo、Rust、Bazel、systemd 服务、HIA、模型或 CI。源码作者只做字节复制、明确的文本替换、JSON/AST 解析和完整身份比较，不导入候选模块。

## 2. 为什么需要新的解释器环境

另一个已闭合的 ACT environment-only 原任务实际使用系统 CPython 3.12.3；其完整扫描遇到 `/usr/lib/python3.12/sitecustomize.py` 的 32 字节链接对象，按既定 ordinary-file 守卫正确拒绝。该原任务还保留了独立 shell 退出码保管缺口。这个新观察不能倒填更早缺少触发路径的 ACT 失败原因。

原 Clock R2 没有选择独立 Python，只调用 PATH 上的 `python3`。因此 R2 不应被激活后寄望于得到不同的系统 stdlib。R3 改用已在另一个实际原件中观察到的固定版本选择方式：

- `actions/setup-python@ece7cb06caefa5fff74198d8649806c4678c61a1`；
- CPython `3.12.16`，`x64`，`check-latest=false`，`allow-prereleases=false`；
- 原来源工作流 commit `71e645f82782bb8ea7dcb3ed016405d93f763e12`、blob `222eb19f6a800b3bb457c814945623fec29fc617`。

原工作流与固定 action 的 `src/find-python.ts` 全文一起纳入新 source capsule。这里只复用固定选择方法。新 runner 上的实际解释器、共享库、stdlib、工具和内核身份仍须本次真实取得；既往 native78 原件或其外部读者状态不构成 Clock 的资格。

## 3. admission 在安装之前，实际解释器贯穿所有阶段

工作流顺序是：原身份 bootstrap、固定控制 checkout、严格 UNBOUND admission、固定 Python 选择、生产 checkout、磁盘策略、source preflight、工具准备、完整环境冻结、唯一原服务、原件保管。

前两个元数据 Python 用途及 admission 可以使用 runner 初始 Python；它们不编译或测试候选。UNBOUND 必须在 setup-python 之前拒绝。固定解释器选择之后，磁盘策略、preflight、environment、launch、collect 均显式调用 action 的 `python-path` 输出，不猜测安装路径。

preflight 新保存 `FIXED_PYTHON_PREFLIGHT.private.json`，检查实际 `pythonLocation` 与 `sys.base_prefix`、无 virtualenv、setup 输出与正在执行的 ELF、CPython 3.12.16 final、64 位小端。这些新值在完整 environment freeze 中再次比较，并传入原 systemd 独立环境。worker 前后 audit 再核同一实际解释器和共享库的完整字节身份；保存件读者只比较已保存身份，不在读者环境重新执行测试。

## 4. 共享库路径必须明确保留

固定 action 的 Linux 实现会设置所选 installation 下的 `lib` 为 `LD_LIBRARY_PATH` 前缀。原 Clock 的 `env -i` 服务环境不会自动保留它。R3 因而明确验证并传递这个单一目录，拒绝额外的 inherited suffix。

这不是扩大搜索路径白名单：允许值恰为本次实际选定 installation 的 `lib`。实际 `INSTSONAME` 必须是单一文件名，对应普通文件，其全部 bytes/SHA 在 preflight、环境冻结和前后 audit 中固定。若 runner 不满足这个窄合同，就保存真实失败；没有自动删掉 suffix、修文件或重试。

解释器工具选择按既有规则解析入口符号链接来定位真实 ELF。这个操作与 stdlib 文件扫描是不同对象：原 stdlib walker、192 MiB 聚合上限、4096 件上限、O_NOFOLLOW、普通祖先、读取前后身份以及错误前完整 prefix 保存均逐字不变。既定扫描域中的任何链接仍直接拒绝；R3 没有跟随或跳过 `sitecustomize.py`。

## 5. 失败保管与 GitHub shell 语义

Clock 原工作流没有“运行可能失败的命令，然后在下一行赋 rc=$?”的序列；受限 Python 调用本身是其步骤最后一个命令。R3 仍不使用 `continue-on-error`。由此不能借 API conclusion 的转换把失败包装成通过。

固定 Python 选择失败时，不尝试用未知或回退的解释器运行 collector：只保留 bootstrap 和原 GitHub job 日志，资格失败。选择成功之后的任何失败，独立 always collector 可以在原预算内尝试保留已存在的原件；没有完整 archive/receipt/终态就不能接受。

`STATUS_BEFORE_UPLOAD.json` 新记录当时完整 step outcome/结论/输出观察，但明确这些字段不是完整 collection 的证明。末尾 require 分别要求 binding、Python selection、preflight、environment、qualification、custody 和 upload 的实际 outcome 成功。外部读者仍要求真实原 run/job/attempt1、全部 17 个必需步骤、API artifact 身份及原完整 byte/CRC/SHA 链；未得到的退出码或归档不按预期补造。

本轮仅做源码静查；不把这种静查称为 root 另一个原 shell-mode 机械回归的执行结果。

## 6. 未执行发布作者的状态字符串勘误

R2 `author_publication_r2.py` 输出 `status=BOUND_FOR_ROOT_REVIEWED_PUBLICATION`；原 entry 要求的精确字符串是 `root-reviewed-bound`。这是一处尚未进入任何实际运行的作者与入口不一致。

R3 作者仅将其输出对齐为 `root-reviewed-bound`。原 entry 全文件不改，严格布尔、manifest、完整路径、fresh-parent、source identity 与 marker 检查不放宽。R2 作者原件保留，不称它已经能派发或通过。

最终作者仍必须由 root 用实际 fresh parent 和完整 changed-path 集合调用；它只生成供 root 审查/CAS 的字节，不执行网络、编译、测试或 dispatch。不能通过改 UNBOUND 字段替代最终源审查。

## 7. 静态交付边界

R3 的运行时修改仅在 `prepare.py` 和 `read_saved.py`。其余 15 个控制 Python 文件完整相同，包括所有进程监督、source namespace、流式原件、失败清理、资源限额、源码差分、Cargo 图和测试结果解析。

新字段和文件只增加解释器选择的可检查证据与原 R2 不一致的明确勘误。完整 R2→R3 差分、函数逐字复用清单、实际作者终态及全 source manifest 一并交付。原 R1/R2、ACT 的各次失败与所有原数学或 native 结果均不改写。新环境尚未观察，Clock 的实际编译与七项执行数仍为零。

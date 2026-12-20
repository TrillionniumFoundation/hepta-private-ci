# 独立 Torch import-only 诊断合同

## 唯一问题与身份

本包测试当前原 Python 环境能否在给定限制下完成一次 import torch。新身份为 hepta-torch-import-only-profile-v1.service / ndu-torch-import-only-profile-v1，不是原 c1b8 重试，也不是 actual T。ROOT 全文审后以 PROCESS.json 的原字段发起一次 H process_start。child 只生成元数据，未执行 H、源码 AST/compile/import 或科学程序，也未改 ref。

不读取模型、checkpoint、候选、bank、训练数据，不调用 tensor/policy/head/advance/optimizer，只导入 torch 和读取版本。不安装/升级，不更换 backend 或修改原预算。源码不创建任务文件；-B 禁止 Python 字节码缓存写入，但不宣称第三方导入初始化绝无内部副作用。

ROOT 已完成当前资源/目录的只读观察。更小的 find_spec 或版本文件读取不能检验动态库加载是否返回，所以 import-only 是回答这一问题的最小行为范围。

## 固定环境和预算

唯一解释器为 /home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python，保留原 -I -B -u 与 site，要求 CPython 3.12.3、固定解释器 8,014,048 B 的全字 SHA 和 Torch 2.14.1+cpu。原 systemd-run 68,392 B 同样在 import 前核字节身份。

新 service 请求 CPU0/nice15/1GiB/swap0/100% CPU/100ms period，CPU soft/hard10/11秒，NOFILE128，CORE0。AS 不设置或提高，实际要求原 [-1,-1]；源码导入前后核实际 cgroup、AS、CPU、affinity、nice，不合格就拒绝。HOME/home/CODEX_HOME 不重设；原环境清理列表不变，TMPDIR=/tmp。

整次新 service 的独立 wall 门为 RuntimeMaxSec20s，包含 Python 启动和导入。Type=exec、TimeoutStartSec2s、TimeoutStopSec1s、KillMode=control-group、KillSignal=SIGKILL、Restart=no。源码按 /proc/self/stat 的真实进程出生时间检查 whole age，不重置 clock。H 外层 timeout25秒、128MiB、100%、nice15，只承载 systemd-run client；内外 cgroup 分开，不能宣称总量只有1GiB。

若 H 结果不确定，保留原 key/job，不换 key 重跑。外层 client 退出不单独证明 unit 已停。ROOT 以正常终态、全 stdout、完整阶段和资源门判定；没有 COMPLETE 就没有成功。原 c1b8 的85秒 alarm/90秒 service 原字节不改。

## 阶段和采样

阶段为 PYTHON_SOURCE_STARTED、BEFORE_IMPORT_TORCH、TORCH_IMPORT_RETURNED、COMPLETE_IMPORT_ONLY_DIAGNOSIS；异常为 FAILED_IMPORT_ONLY_DIAGNOSIS。初始阶段在其余标准库初始化前写出，BEFORE/COMPLETE 含实际资源。异常仅记录类型；本源码固定拒绝标签可记录，不打印任意第三方错误串、凭据、环境、进程 argv 或局部值。

faulthandler.register(SIGALRM, all_threads=False, chain=True) 先以 native handler 写当前接收线程的 Python 栈，再链接 Python callback。使用5秒 one-shot ITIMER_REAL；仅 import 未返回、arm 少于3次、whole age小于14.5秒时才再 arm 一次5秒。无 repeat timer、无 watchdog 线程/子进程。返回或失败立即取消。

Python callback 可被 C 代码推迟，故不保证绝对第5、10、15秒恰有三份栈。第一次 native dump 后若 callback 不再运行，就只采一次。接收线程不冒称主线程。20秒硬门由 systemd 独立实施，不依赖 callback 执行。

普通 package stdout/stderr 导入前转到 /dev/null；独立保存的 stdout fd 专用于 phase/native 栈，unregister 前保持打开。phase总量≤16KiB、单条≤4KiB、最多12条。Python文档将当前栈限制为100帧、各字符串500字符；按ASCII Unicode转义保守10倍计，三次栈加phase小于4MiB。此为结构界，非 OS pipe 配额；不声称原只读诊断24KiB限制也用于 native 栈。systemd-run 终态 stderr 单独保留。

## 解释范围

成功只证明本次新诊断在这些限制下导入返回，不能倒推原 c1b8 可返回或确认其根因。失败/timeout 同样不直接证明原 OOM、死锁或安装问题。缓存、调度、CWD、日志重定向与采样属于新诊断差异。若 import 返回后资源或版本门失败，保留已返回阶段，不混成导入未返回。

## API 依据

- Python 3.12 faulthandler 的 native/current-thread/chain、帧和字符串界、fd生命周期：https://docs.python.org/3.12/library/faulthandler.html
- Python 3.12 signal 的 handler延迟、主线程和 one-shot setitimer：https://docs.python.org/3.12/library/signal.html
- systemd service 的 Type=exec、RuntimeMaxSec：https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html

最新系统文档不是远端版本证据。远端原解释器/systemd-run字节身份、实际资源读数与 ROOT 原请求/终态分别绑定具体执行。

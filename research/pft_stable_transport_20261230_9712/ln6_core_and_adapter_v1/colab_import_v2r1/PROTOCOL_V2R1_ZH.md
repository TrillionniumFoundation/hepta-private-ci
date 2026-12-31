# Import-only V2R1：准备与执行边界

固定源码 diagnose_imports_v2r1.py：9065 B / SHA256 9b2cd2cfb957a768dcee676f650c664437819540ec63731034614cb26d97357b。固定 sanitizer_v2.py：1860 B / SHA256 210d8ae4e099be37d1faa7e52981ddeab8cf9faa20de4cac1ec571b70bb8dabd。二者已获根授权，仅 create-only 存于 ROG 独立0600文件，正常 file_info 与写入 SHA/size/version 相同；准备代理尚无执行。

REQUEST_DRAFT_V2R1.private.json 给出待根审阅的完整正常请求。首层固定 SDK -I -B -X pycache_prefix=/dev/null -c sanitizer，stdin 为完整诊断源。sanitizer 不调用任何第三方或 auth/provider 函数；按已读 dispatcher 删除 PYTHON*、DYLD_* 和四个精确名字 LD_PRELOAD/LD_AUDIT/LD_LIBRARY_PATH/__PYVENV_LAUNCHER__ 后 os.execve 同 SDK、同 flags，以 - 从保留的 stdin 读诊断源。只有这一个固定 exec，诊断 guard 装好后禁止任何新 process/network。

HOME 从不改写或重设；继承值必须为 /home/qian-qi，否则有限失败。正常 dispatcher 自己从 passwd 取 HOME，本诊断仅验证固定既定值，不宣称已重跑其账户选择或完整启动。release path 固定为 current-contract-control-stage-cpu600-9356-v1，由已读 active map/control 绑定；诊断只插入 sys.path，不调用 account_launcher.configure，也不读取账户配置。

五个原 source pin、两项直接 import、原凭据/写入/network/process 拒绝门和安全异常链输出沿用 v1。只输出安全类型与受限 ModuleNotFoundError.name；不输出异常消息、traceback、凭据、token 或环境值。起初标准库/解释器启动发生在 audit hook 前，不能把该 hook 称为完整 OS 沙箱。

限制：同进程 exec，单CPU，CPU软/硬10/15s、AS512MiB、FSIZE/CORE0；诊断正文 alarm30s；正常任务 timeout40s。sanitizer_body_to_final_elapsed_seconds 从首层标准库导入后的 sanitizer body 开始，不含首次解释器启动，不能写成 whole-launch wall。process_user/system_cpu_seconds 来自同PID getrusage；根还需保存正常终态完整性、日志及所有可得外层成本，未知费用为null。两阶段均无科学模型/权重/候选或旧suite。

v1 已成功仅覆盖其 -I/-B 条件。根随后唯一 RECORD stat 已完成，但只覆盖现存RECORD声明的来源，不能证明所有动态/未安装依赖存在。此 V2 是新启动条件差异的有限诊断，不是 auth 恢复或旧失败重写。任何未知只按原 job/key 正常观察，不自动重启或重复运行。

V2 原草稿未派发且保留。R1 仅恢复实际 V1 的五项广泛 SECRET_ROOTS；修补原因与最小 diff 见同目录 ROOT_REVIEW_REVISION_V2R1_ZH.md、SECRET_ROOTS_ONLY_V2R1.patch。其余范围仍为待根准入的新有限诊断。

# 本地语音读出包装器 v3：独立审阅

## 结论与范围

最终源未发现阻断原 9915 科学入口唯一一次运行的问题。根代理已有运行授权；本审阅只读源码、原控制回执和实际 preflight，未启动 wrapper、模型、求根或新的控制测试。

最终 LOCAL_WRAPPER_FREEZE.json 为 1323 B，SHA256=2c5a7769ac9c3eb0f477f00ddf8e71f8edba2283d2e59fe002e6fb7585ee3db8。原科学冻结 9117 B，SHA256=9915839bf3ce1bb8ac491863471ef4de5962fa853928d27b72334f088e941474，保持不变。

全文审阅六个执行 Py：run_local_once、child_entry、local_supervisor、runner_common、review_result、stage_payload；检查两份固定 JSON 的参数与路径关系，另读 control_checks、协议和新实际回执。独立逐 SHA 核八个执行成员、原36源227917 B，以及已 staging 的14输入3248049 B，均吻合原 pin、精确 namespace、无符号链接。仅对输入字节取摘要，未反序列化 tensor/模型。私人 PLAN 与输入正文不随本审阅公开。

## 三个已处理的真实问题

旧草稿父 DATA hard=512 MiB，非 root 子进程无法提高至1 GiB。修订为父 soft512/hard1024 MiB、子 soft/hard1024 MiB，继承方向合法。新合成控制原件实际记录此继承及最终值。child 同时要求 real/effective UID 非零和 CapEff=0，再于科学导入前设置 NPROC=0、NO_NEW_PRIVS、一线程环境、单核、AS16 GiB、DATA1 GiB、CPU450/455秒等。新实际回执 real/effective UID=1000、CapEff=0、前后一线程，fork被拒绝。

fb777 冻结的实际 preflight 曾因 setuptools 内置 vendor RECORD 被后缀匹配误纳入而失败，science=0，失败原件保留。v3 只增加 len(p.parts)==2，限定顶层 <name>.dist-info/RECORD；其余七成员逐 SHA 相同，原版本/摘要门不变。独审用整文件精确替换比较验证只有这一行差异。v3 实际 preflight exit0，stdout 2533 B/SHA256=1e27f1dc9d265bcf4d9f16fd76baf88cf1b698d6cf674025de736cfde05ba754；Python3.12.3、Torch2.9.1+cpu、NumPy2.3.5、11顶层 RECORD、36源/14输入均通过原 pin。该回执 science=0；检查时 once marker 和输出根仍不存在。

## 执行与结果边界

持久 workspace once marker 和输出根均 create-only，先创建再派发，无自动科学重试。固定 source/input/output/wrapper 路径没有祖先冲突。专用 subreaper 清理只针对自己的子树，以 waitpid 的 ECHILD 证明静止；之前不读取科学结果或产物。540秒监督和最多5秒清理，外层595秒TERM/5秒KILL；强停不能冒充静止或完成。

2 GiB RSS 是约50 ms非原子采样门，可能双计共享页、允许采样间超限，不是 cgroup 硬限；单核 affinity 也不是 CPU quota。依赖 RECORD 是安装元数据 pin，不是第三方安装树逐文件完整性审计。资源限制导致的真实科学拒绝须原样保留。

review_result 与原 ROG 源摘要一致：重算六候选固定 train/validation 门，验证 validation-only 选择先于 test；无候选为合法科学结果。选后实际模型门失败时核完整参数身份回滚，仅允许末层 speech decoder 的 weight/bias 变化。私有候选 checkpoint 可以留存，但不等于内存已采用；质量、功能完成、生产采用分开。production_adoption_authorized 始终 false。账目由完整事件流复算；16/24次 common-value 数是源码派生，不冒充新仪表计数。

## 控制回执范围

已只读核新61项原件：CONTROL_VERIFICATION.json 19301 B/SHA256=4b5a5123642dc4432c569b715bb3612f9ecd81d341c3490d753df26e63fd3422，记录61项通过、5.306382714989013秒。正常/非零/超时/1字节RSS门/遗留后代五例均 ECHILD，异常均拒绝并保留原因；新增资源 shim 覆盖 DATA 继承和 real UID。1字节门不等于2 GiB负载试验。控制使用基础Python3.12.16，0Torch、0原输入、0科学；上述v3实际preflight另核精确环境，未把61项扩称科学实验。

私有结果ZIP可能含候选模型和私人路径，不得整体发布Git；公开投影另审。原输入和科学source payload不在结果ZIP内。该次实际科学的完成、质量和资源表现仍以执行后原件为准。独审没有重新运行61控制或启动科学。

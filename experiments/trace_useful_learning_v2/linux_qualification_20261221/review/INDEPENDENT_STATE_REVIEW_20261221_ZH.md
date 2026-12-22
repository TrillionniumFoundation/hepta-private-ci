# Linux 取消证据包：独立状态解释审核

日期：2026-12-21。审阅者：/root/research_evidence。

被审包位于 main:/private/tmp/hepta-linux-combination-evidence-d01ae8c518bc/v1/linux-combination-desktop-cancelled-v1/。本审阅只读 README、STATUS、范围说明、原 H 终态/请求/取消记录、journal、worker 全部保存日志、CLI receipt 与日志尾，以及来源和缓存观察。归档逐字校验由 root 另行完成；本审阅没有重跑 Rust、请求原作业重新执行或接触 ROG 工作。

## 结论

**README/STATUS 的主要状态解释与保存记录一致，没有把取消、CLI 构建成功或缓存检查冒充 Linux 验收通过；未发现阻止封存发布的实质解释错误。**

| 项目 | 原始依据与准确结论 |
|---|---|
| CLI 构建 | job 1a29b89855f-d253-73d2 的 H 终态 succeeded/exit 0；构建 receipt 同为 0，日志尾为 Finished dev profile。CLI 1,456,902,288 B，SHA eea066652ac0eafea2e681a1728ffcd7750ab3f1bfd9dd46477f85bfd192c97a，在取消后观察中仍相同。 |
| worker 验收 | job 1a29ba3e518-d253-75f6 的 request、started、cancel-request、exit 和 witness 身份相接；exit 为 cancelled=true、−15、timed_out=false。日志末尾是 just recipe 被 signal 15 终止。 |
| 未得到测试资格 | 65,321 B worker 日志没有 Starting/Summary、PASS、测试结果或声明的数值证据标记；没有 wrapper final receipt 或 JUnit。只能称未取得该 Linux 验收结果，不能按失败测试数或通过数补写。后续 route/Agentd 阶段在此尝试未启动。 |
| 请求超时 | 预算为 7,200 s。H supervisor 起点 1797907541893 ms、退出 1797908450228 ms，相差 908.335 s；cancel-request 先于退出。因此“请求超时未耗尽”有依据。 |
| 取消原因 | cancel-request 只有时间、job 和 nonce；保存 journal 没有发起人或理由证据。不能归因于用户、root、OOM、缓存清理或特定执行上下文。包内保持未知正确。 |

systemd journal 的包装服务 main process exit 1，与 H 记录的工作负载 −15 属于不同层，不是相互覆盖的退出码。后来的 systemctl LoadState=not-found、Result=success 不是该运行的成功终态，README 已正确避免误用它。

## 来源、缓存与成本

安装回执和取消后验证均记录 13,585 项、whole tree ee850c3f8d29da5bac7260d9399b173acfb3f6f8、codex tree 0040786aab89b22d17cdd5331437fe5abdd838ad、同一 Cargo.lock；本轮没有重新构建全部树来重复其原资格。Git tracked mode 与归档的 POSIX group-write 位已区分，准备阶段的额外权限假设失败没有改写为源码失败。

取消后目录观察确实没有 deps、.fingerprint、所选测试 ELF 或 JUnit。当前与原 Nextest metadata 都指向该独立 target，不能把另有可复用编译缓存当作已证事实。其缺失时间、原因与取消是否同因仍未知。

CLI 的 1623.742 s 是构建包装器记录的阶段 wall；user CPU 2347.620 s 和 system CPU 317.239 s 是子进程累计用量。worker 的 908.335 s 是 H supervisor 时间戳差；1596.978 s CPU、8,685,993,984 B peak memory、0 swap 来自 unit journal。不同边界已经分别标明，不可把这些数当测试运行时间、训练性能或可直接相加的 CPU/wall 加速比较。来源准备、传输、诊断和封包也不包含在这些阶段数值内。

## 两项非阻断措辞精度

1. README 的“debug 仅剩 CLI 与 Cargo 锁文件”略有省略：实际还保留 codex.d。可理解为 CLI 及其依赖描述与锁文件；codex.d 不是可复用的编译缓存，不改变缺失缓存的结论。
2. LINUX_SCOPE 写 nocapture “可能串行”；本轮日志第 2 行已明确忽略 test-threads 参数。但本次没有产生测试执行结果，不能反过来声称完成了串行测试或测得并发性能。

旧 R2 的四次取消仍只作为历史未资格记录保留；本审阅核对其封存摘要与边界，没有重新请求历史作业的 live 状态。资源发现仅限包内列出的工具、PATH、选定 Python 和主机观察，没有被扩大成所有账户/环境不可用。任何随后 ROG 尝试必须保留独立身份、日志、成本与成功判据，本包没有声称它已通过。

## 读源身份

README SHA256：32388d7d6e57181675b248c0aebb672bb4c2d6a5319bfd1337461e438fa0cbf6。

STATUS SHA256：73f1a52fe8adbfed2f25ca73910ea21e27e096f3dfd7592ba71d855e5aba004c。

原 cancellation diagnostic SHA256：547b509f6352870f23943143b7dc51374aeea472e2f96bc6a2c9fabd022c4b91。

worker 原日志 SHA256：6f3be5d6303439662c92af4b7d538fa35924b9f2db90571f102c7f77e8185bf7。

全部读取文件的路径、长度和工具返回身份另见 READ_INPUT_PINS.json。本结论不替代 root 的 81 文件归档字节核验，也不产生 Linux 功能 PASS。


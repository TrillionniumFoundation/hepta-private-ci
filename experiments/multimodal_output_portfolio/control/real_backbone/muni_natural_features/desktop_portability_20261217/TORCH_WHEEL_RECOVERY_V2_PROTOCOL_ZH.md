# 固定 Torch wheel 的 v2 父监督续接与依赖交接

状态：候选源码，等待独立静审及 Root 最终执行准入。作者仅做文本、JSON 和
JavaScript 哈希处理；未 AST、import、下载、H 调用、pip、模型或科学运行。
文件置于 desktop_portability_20261217；旧源、旧任务和旧回执均保持原样。

## 1. 已发生的失败及本次唯一输入

最初 dependency plan 的 b43d/5425 已实际 exit4，最终失败 receipt 是3479B，
SHA256 3079f23761b67bae0fc37cd74d19b62b6a8cab824686e93c3133135a1b6299b8。
v1 恢复源 d2d584bbc08b422a1a8cb294b003e64017c70734 也已实际执行：
job 1a286569b8f-774e-3715，digest
5cb1bdd4bb7ee18ae1af62e620667d5bb67f833e8a84f175dd864059d3ff4107。
原正常 H terminal 是 timed_out / exit124 / timed_out=true，
at_unix_ms=1797551985152。v1 自写最终 receipt 尚未取得；此时不能断言它
不存在，也不能以新生成的 JSON 冒充它。本方案不读取或要求该自写 receipt。

以下三份外部观察的原始字节由 Root 正常 H 查询取得后冻结，角色清楚分开：

| 输入文件 | bytes | SHA256 | Git blob |
|---|---:|---|---|
| v1_timeout_status.json | 732 | 0f8efda74a12287561457b44c452b39dc7d3d3946c73202246aed1837a332a3d | a55754ae5a939570d598cc7cd2c3e749b3abd0c1 |
| v1_partial_file_info.json | 547 | b1ae46f523bb11ad7929fa8d3bb07452509fe06e0198a7e06da8d5e117de5a16 | a3ac3b4989cc97a940eeaeea4fc6c188449752ce |
| v1_original_launch.json | 1100 | 960151e9c62f0b4bf8f013c0e99fd908fabd40c947b8d77e8a817986858b6264 | d434241b317cbb4492d9b5d5edaccac7740160cd |

taskroot=/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1。
唯一原前缀为 taskroot/torch_wheel_recovery_v1/
torch-2.14.1+cpu-cp312-cp312-manylinux_2_28_x86_64.whl.partial：
140232704B / SHA256
2721ddf3ca010325779111eaa78c625f05b44a654246a8448a75947d559ba7cd。
外部观察为普通0600、uid1000、单链接。父/子只读原文件，不主动改权限、内容、
名称或原日志；核mtime/ctime等稳定签名，普通读取可能更新atime。本次在新文件中
复制并验证这个完整前缀后才发起 HTTP。

## 2. 父监督修复及冻结资源

新父入口 recover_torch_wheel_v2.py，新网络子源 torch_wheel_transport_v2.py，
共同使用不变的 preparation_runtime.py
67b78e9bdd7324b669fcddb787302b5ef1af2e93。
followup=/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-followup-20261217-v1。
只 create-only 添加新父/子及三观察输入；核已部署 common 的 SHA，不覆盖它。
新唯一 key：ndu-natural36-desktop-torch-wheel-recovery-20261217-v2。
新输出 taskroot/torch_wheel_recovery_v2，目录已存在即拒绝，不自动重放。

普通命令：
 /usr/bin/python3 -I -B -u <followup>/recover_torch_wheel_v2.py

正常 H 仍 outer1830s / MemoryMax512MiB / CPU100 / nice15；同一 cgroup 包含父子。
父在读输入前开始 whole1800s，实际 affinity 锁一个 CPU，核 cgroup 与继承限制，
不改 AS 或 FSIZE。完整196253677B wheel 若不被原 FSIZE 允许就拒绝。
实际空闲空间必须足够新的256MiB输出准入；不通过拆 wheel 或改云 profile 绕限。

父仅启动一个 start_new_session 网络子进程；使用固定 common 的 command
监控器，父自己的网络 command 截止为 START+1740，预留60秒清理、独立复核
和最终 publication。子收到剩余 duration 后在自身 clock 上重新起算，
不跨进程解释绝对 monotonic 值。父不等 socket 读返回才检查时间。
超界/日志/磁盘错误时 killpg；即使 leader 先退出，仍核 owned group；
共享2秒 cleanup、reap 和实际 group absence，超界失败，不重置 cleanup。
子设置 Linux PDEATHSIG=SIGKILL 并核原 parent PID，避免父意外死亡留下网络子进程。
这不是实时调度承诺；最终成功必须观测在所有既定截止以内，H1830 为外层保底。

父将自己、worker、common、三观察和旧失败 receipt 原字节各保存一次。
worker 由同次核 SHA 的 raw bytes compile；不盲 import 目录模块。
公开环境与原 common 一致，无继承 LD_*、PYTHONPATH、代理或认证覆盖。
pip/config/netrc/keyring 不用于此传输。无 venv 创建、无 pip、无 Torch import。

## 3. 固定网络、字节及失败证据

完整 wheel 仍为旧289f CPU lock 的 Torch2.14.1+cpu：
 https://download-r2.pytorch.org/whl/cpu/torch-2.14.1%2Bcpu-cp312-cp312-manylinux_2_28_x86_64.whl
固定196253677B / SHA256
5a6363570c753812540a05eb82380e329469cbe668643e88111414c12627711f。

每次只请求<=2MiB的精确 Range；只接受 unencoded206、完全匹配的
Content-Range 起止/总量及 Content-Length。HTTP200 不作重新全量下载。
读块64KiB、socket timeout<=30s；每次读前后检查子本地期限。
持续进展的 socket 仍可能超过单次调用预期，故父独立监督是必需条件，
不能把64KiB改动本身称为 deadline 证明。

待下载56020973B，理想27个 range。最多30个逻辑 range attempts，
其中最多3次显式 transient resume，仅 Timeout/ConnectionError/IncompleteRead
或500/502/503/504；4xx、认证、范围、哈希及本地 deadline 错误不续接。
每个逻辑 attempt 最多5个普通 HTTPS redirects；仅手动 public HTTPS 跳转，
没有 Authorization/cookie 等凭据。30不称为总 wire-level HTTP request 数。
没有新 H key 自动重试，没有静默回滚已经写出的前缀。

worker 在 stream 完整 SHA 匹配后独立重读完整 wheel 及旧前缀；
只在完整固定 SHA 通过后，stdlib zipfile 读唯一<=2MiB真实 METADATA。
Name=torch、Version=2.14.1+cpu必须吻合；保存 raw METADATA，不执行其中代码。
父收到 worker exit0、group absent、成功原 receipt 后再次独立重读 wheel 与
旧前缀，并复核所有 source/observation/snapshot 字节。成功要求这些条件全部成立。

新目录含源、日志、partial或full wheel、METADATA、原 worker receipt 和最终
parent receipt。每条日志2MiB，原 common preparation 观察总额4GiB；
本次新目录最终准入256MiB，预留两份各512KiB publication字节。
这些是观测/写入前准入，不冒称 filesystem quota。原旧 partial 不删除。
worker 被杀时可以没有 worker receipt；父仍记录真实 returncode/cleanup 与
partial stat。stat/stream前缀摘要不等于独立重哈希；失败不追加大文件重哈希。

父最后 stdout 后再次检查截止与输出总额，超界只 failure-only 重写自己的
receipt 并非0退出。先前 stdout 的 identity 可能过时；Root必须正常取回
最终 parent receipt，并同时核原 H 终态 exit0。receipt=true 或已有完整文件名
单独都不准入。若外层中断，保留原身份观察，不自动启动第三次恢复。

## 4. 显式 v2 resolver / installer handoff

旧 dependency_resolution.py6798 和 dependency_install.py38c55 没有执行，
也不会被就地伪改为接受 v2。新增独立文件：

 /usr/bin/python3 -I -B -u <followup>/dependency_resolution_v2.py --wheel-receipt-sha256 <实际最终v2成功receiptSHA>

输出 dependencies_resolution_v2，key
ndu-natural36-desktop-dependency-resolution-20261217-v2。
保留原1200/H1230、MemoryMax1GiB、CPU100/nice15/affinity1。
它只认本次父/子 source SHA、runtime67b、真实三外锚、parent两文件独立哈希与
完整 stopped-worker receipt/commands，重新核完整固定 wheel。
此前 Root 正常 H exit0 的外部准入仍需完成，不能由一个传入的 SHA 自证。
重用已有 venv；Torch使用本地完整文件，其他旧11锁身份/真实 torchvision
METADATA兼容解析、raw pip report 与全部实际 wheel URL/SHA/version冻结不变。

 /usr/bin/python3 -I -B -u <followup>/dependency_install_v2.py --resolution-receipt-sha256 <实际最终v2 resolver成功receiptSHA>

输出 dependencies_install_v2，key
ndu-natural36-desktop-dependency-install-20261217-v2。
保留原600/H630、MemoryMax4GiB、CPU100/nice15/affinity1；五import子步骤<=120s。
只改变 source/schema/输出路径及监测到的原v1与新v2恢复目录；
require-hashes/no-index/no-deps、本地完整 wheelhouse、实际 METADATA、pip check、
五个真实 isolated imports、pip freeze与导入器5d7都保持原方案。
Root须实读安装原件，之后配置 dependency_receipt 指向
taskroot/dependencies_install_v2/receipt.json。配置字段是已知正常接口，
不是改科学源；仍需原120s科学准入重新实际核环境与资产。

42个原文件、12资产、36计划、seeds、metrics和120/300/360科学预算均不改变。
本准备不能被报告成自然质量、科学成功或原 Colab18格数据恢复。

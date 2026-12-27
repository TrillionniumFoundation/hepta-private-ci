# 完整参数实验的单次部署包

本目录只增加部署层。科学 SOURCE_FREEZE 的11个原文件及其 manifest保持原字节；本次没有远端部署、没有 Hepta CLI 调用，也没有执行模型实验。

## 包及固定目录

ZIP包含13个普通文件：full_parameter_inverse 下的六个科学文件和 manifest、兄弟 calibration_forward 下的五个原样依赖，以及顶层独立监督器 supervise_full_parameter.py。监督器不属于旧科学 manifest。构建使用固定时间戳和排序，全部 ZIP 成员均按原始字节读回核对。

ZIP位于 /tmp/pft_53fa14228509_full_parameter_deployment_v1/full_parameter_bundle_v1.zip。同目录 TRANSFER_PAYLOAD.json提供该 ZIP的完整 base64；工作树 DEPLOYMENT_MANIFEST.json提供每个成员和整体 ZIP 的 SHA/大小。LAUNCH_ARGV_TEMPLATE.json是主审可审阅但本次未执行的解包和启动 argv。

固定远端任务根为 /home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219；其下 bundle 为 full_parameter_bundle_v1，科学输出为 full_parameter_inverse_run_v1，监督记录为 full_parameter_inverse_supervision_v1，解释器为 forward_venv/bin/python。已有路径不复用、不覆盖。科学输出由原 launcher 创建，监督器使用另一个目录。

## 边界与停止

外层在启动 ML 前核科学 manifest、11个源文件、无旧字节码、CPU_ENVIRONMENT_QUALIFIED、四个可用CPU affinity条目及512 MiB可用输出空间。科学入口仍独立核实际 Torch2.13.0+cpu、Transformers4.57.3、模型、配置和两份输入。

launcher及模型子进程进入同一新 session/process group，继承四个CPU affinity条目、8 GiB RLIMIT_AS和3600秒 RLIMIT_CPU。900秒墙钟包含 preflight；进程组获得剩余预算。另每0.1秒采样组内 live-process RSS总和，超过8 GiB就清理自建组。

8 GiB RLIMIT_AS是每进程的硬虚拟地址限制；组RSS是采样监控，不是cgroup的硬聚合上限。RSS求和可能重复计算共享页，短暂峰值可能漏采，报告明确区分。

waitid(WNOWAIT)保留 leader直到清理完成。观察排除 zombie；只有自建组收到 TERM、必要时 KILL，每个信号最多等2秒。900秒之外允许至多4秒清理和结果落盘。最后一次 wait4 后不再按数字PID查询或发送组信号。

TERM/INT/HUP handler只记录首个信号，不能用异常打断清理或 receipt 写入。SIGKILL、宿主宕机和不可中断内核等待不在可保证范围；未确认整组停止时返回 unknown。这里只管理冻结程序正常继承的同组子进程，不声称session逃逸防护。

超时和异常保留 stdout/stderr、STARTED、ADMISSION、CHILD_STARTED、最终RESULT及已有科学partial；不自动重试，不重选样本，不删除partial。

## 完成与成本

complete要求 launcher零退出、整组已停止、新结果声明完整流程完成且全部参数/buffers恢复、科学 manifest一致。六组是否都评价另由 all_registered_arms_evaluated记录，准入拒绝不会冒充实际评价。

成本记录外层墙钟/CPU、launcher和其已wait子进程的 wait4 CPU/RSS峰值、采样整组RSS峰值、清理动作与最后成员状态。wait4不声称覆盖未wait孤儿的完整CPU；采样RSS也不是数组内存账本。内外嵌套成本不相加当作独立费用。

## 本地验证

5个小型检查覆盖正常子进程树与末尾回收顺序、超时清理同组父子并保留partial、信号标志触发停止、拒绝非CPU资格、确定性ZIP/原字节读回/变更拒绝。它们使用一个CPU affinity条目、1 GiB地址空间和小型本地Python，不读模型或私有calibration，也不执行远端argv。

本部署检查不证明真实Torch反传或实验收益。主审在已取得资格的CPU环境中负责首次科学执行与产物核验。

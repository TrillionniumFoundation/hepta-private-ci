# Colab 原任务阶段检查：正式控制版本登记与实际回读

日期：2026-12-20。

## 已完成的结果

新的只读阶段检查入口已通过正常发布流程安装到 ROG 的 Hepta Colab 控制版本。实际执行了唯一一次原生文件版本 CAS，随后以原 dispatcher 的完整校验器回读全部 14 个控制文件、登记内容和文件元数据。两项原科学任务分别经正常账户 launcher 调用一次 `manage stage-inspect`。两个检查进程都正常完成，返回相同类型的结果：原固定云运行时当前不存在，因此没有读取远端暂存对象。科学任务仍为原来的 `unknown`；没有重投科学计算、释放原任务或改写原任务账本。

这一结果关闭了“没有可用的正常只读阶段检查入口”的实现及发布阻塞。它不证明原 private-inputs 上传成功，也没有消除两个原科学任务的 `RECONCILIATION_REQUIRED` 状态。观察进程成功与科学计算成功是两种不同事实。

## 正常发布证据

| 项目 | 实际结果 |
| --- | --- |
| 创建新控制目录 | 14 个文件，原 dispatcher 完整校验通过 |
| 原生登记操作 | 一次 `h.binary_write`，使用冻结的精确 `expected_version`，无重试 |
| 登记后内容 | 14,785 字节，SHA256 `2953c8b87965b1856b573e12f855f9e42aa7f7785fb6dbc72ed974ef38c2e73d` |
| 控制闭包 | `12210d11ba08549d4354d42b494b8cf317d9fea9d1d478499b9923cc52f5c150` |
| 登记元数据 | mode 0600、uid/gid 1000、单硬链接；回读前后版本与元数据相同 |
| 科学注册表 | 原 schema 2 的 `job_registry` 值逐项相同 |
| 登记后复核进程 | `1a29476b47d-d253-2b0`，exit 0，输出完整且耐久 |
| 登记后复核原件 | 1,015 字节，SHA256 `33c89f102b45abf13f2913d327b246b5d2bb24423d035879dce3c3e9cb0243b5` |
| 新科学调用 | 0 |

发布的控制目录为 `private-inputs-process-control-stage-observe-v2`。三个修改或新增文件是 `manage_colab.py`、`stage_control.py` 和 `stage_observation.py`；其余 11 个控制文件按原 SHA 原样复制。正常账户 launcher、原 dispatcher、固定 SDK、鉴权、owner/profile 身份检查及科学资源合同保持原来的实现和绑定。

原准备结果为 `PREPARED_NOT_REGISTERED`，SHA256 为 `aa02873b1d62e08b253cd2d4b075ab327aed201d180c9a14f19c5275e92da40d`。登记后复核显式绑定这一原件和实际原生发布工具回执；没有以事后构造的状态替代真实工具回执。

完整登记内容另经正常 `h.binary_read` 使用登记后版本读取，14,785 字节逐字匹配冻结候选及原生全文件 SHA。此前一次多文件读取接口返回通用 `INVALID_ARGUMENT`，收集脚本在显示错误对象时出现 `TypeError`；这两项收集错误完整保留，没有导致再次发布或再次运行任何原任务。

## 两项原科学任务的真实观察

| 原任务 | 原科学 job | 此次只读控制进程 | 原状态 | 观察 |
| --- | --- | --- | --- | --- |
| Joint Q+B | `bd6d1cf0-e854-4614-867c-ff2dfbd52335` | `1a29478c7b3-d253-2c2` | unknown | 固定云运行时不存在 |
| Single-unit | `07710049-2199-4062-b729-32d326c6449a` | `1a2947964f9-d253-2cd` | unknown | 固定云运行时不存在 |

两项控制进程均 exit 0、未超时，stdout 各 1,044 字节，stderr 均为空，输出完整且耐久。它们都返回：

- `provider_observation = UNAVAILABLE_NO_REMOTE_OBJECT_READS`；
- `provider_error = hepta_colab.IntegrityError / fixed_cloud_runtime_no_longer_exists`；
- `read_calls_attempted = 0`，`objects = []`；
- `terminal_job_transition = false`；
- `resume_authorized = false`，`release_authorized = false`；
- `scientific_dispatch_authorized = false`；
- `account_bootstrap_or_job_state_written = false`。

Joint 原 stdout SHA256 为 `a90b978ec72ff05ab8ea4fd4990170af2c2422bd3c57b25277d9e29e603a4c5f`；Single-unit 为 `81c9caa2f2073987f1182a6c3a6fb7f48a25ef411ad83ddd1bce4f4fe86d800b`。归档保留原 stdout/stderr 字节、原工具响应、冻结参数、启动记录及实际终态。

这些事实说明检查入口实际走过正常账户、profile、原账本和 SDK provider 身份校验路径，并得到固定运行时缺失的类型化观察。由于没有远端对象读取，本次不能判断原 claim、inputs.zip、request 或 status 是否曾存在，不能确定运行时消失的具体时间或原因，也不能由当前缺失推断历史上绝对没有执行。

## 功能资格与执行范围

发布使用的入口资格为八个原测试方法的完整证据集合：原部分执行中已明确通过的两项，以及迁移到 ROG 后唯一完成的另外六项。六项实际执行使用固定 SDK venv 的 Python 3.14.4；原两项来自原 Python 3.12.16 环境。不能将这称为八项全部在同一解释器重新运行。

此前 15 项观察器测试和 7 项控制桥接测试均已实际通过，本次没有重复。原八项测试的部分失败、原六项续验超时、bootstrap 诊断终态未知等历史结果全部保留；新的成功没有覆盖它们。

登记后复核程序自身未导入 SDK、未读取账户账本、未运行科学代码。两项正常 stage-inspect 才按原入口读取原 profile/账本及调用正常 SDK provider，只做观察。持久进程记录提供了创建至终态的时间戳，但没有提供这三次控制进程的 CPU 耗时，因此本报告不把其总历时写成科学计算成本。

## 仍然未闭合的科学与观测问题

1. 两个原 private-inputs 科学任务均无完整 archive-verified 及 scientific-child 完成回执，仍不能进入模型质量结论。
2. 原 SDK 的 ConnectionError 发生位置没有由本次补全；固定运行时已经不存在，原远端 stage 对象当前不可读取。
3. 正常只读入口已经可用，但生产阶段 receipt sink 仍需独立源代码、固定事件语义和功能验证。不能用新的 recorder 补造原任务历史。
4. 任何下一项科学实验仍须使用正常发布版本和原有资源、身份、输入绑定，并在执行前说明自己的科学问题及预算；本次没有授予原未知任务续跑或释放权限。

## 证据组织

本报告与完整私有 ZIP 一同保存到 Library。私有包包含此次 19 份原工具观察、全部原始输出、实际登记内容、精确请求、完整源闭包及来源说明、数据核对脚本，并嵌入此前“已准备但未登记”的完整证据和六项入口资格完整包。源闭包的保全仅复制已经匹配冻结 SHA 的源字节，没有执行这些源码。

资格完整包原 Library ID：

`libfile_fde3_f-f731de91f4848191be6a36e2d2da9200_8da960a3c0b48191a74898256d846263`。

已准备但未登记完整包原 Library ID：

`libfile_fde3_f-1682646c312881919c7e1ab05874a71c_8da960a3c0b48191a74898256d846263`。

本次报告及最终包的新 Library ID 记录在相邻的保全回执中，避免把保全回执本身伪装成先前归档成员。


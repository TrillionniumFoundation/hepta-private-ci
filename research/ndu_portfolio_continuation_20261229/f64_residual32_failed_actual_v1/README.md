# F64 残差资格的原始失败证据

本目录保存一次实际运行的完整失败记录。它不是 32 案资格通过报告：原任务 `1a2cba1deca-13a23-3673` 的权威终态为 `failed/1`；尝试 8 个候选调用，7 个返回，P08 在原 5 秒期限触发 deadline 后停止。

## 实际发生的范围

预注册的 32 份输入先完成封存。P01–P07 返回原结果；P08 `large_log_first_word` 抛出 `ResidualDeadline: DEADLINE`。P09–P10 和 R01–R22 未尝试，后置独立 reader 未执行，因此完整资格和参考比较没有完成。

P08 原工作回执记录 attempts=420、completed_work=420、operation_limit=4096、elapsed_ns=5,050,577,019、expired=true。异常链经过残差包围、log-cosh、有理 log 及算术期限检查。原时限、输入、源码、工作帽和所有失败记录均未修改；没有自动重试。

原科学子进程退出 1，监督器确认完整进程树回收与 ECHILD。原执行为 Python 3.12.3、CPU 0、AS 512 MiB；协议中的 aggregate memory 证明字段仍为 false/null。不能据外层资源请求补写该证明。

## 原件与只读验收

原 worker 共 168 个成员、1,747,828 字节，包含 79 个 actual 文件及 73 个科学 partial 文件。完整四 ZIP、delivery 和控制器原始记录保存在 Library。这里逐字公开 168 个允许的成员、完整宿主 stdout/stderr、delivery、安全 lifecycle、来源和审阅。

00 ZIP 含全部 168 成员，为 1,774,172 字节；01–03 各为 22 字节的原空 ZIP。收取逐一验证原 CRC、SHA256、源码和范围。Runtime 的 419 项只读检查与 ROOT 的 168 项身份、18 项语义检查接受的是失败证据的完整性；这些检查没有再次运行候选、参考、fixture 或模型。

旧 Colab 计划拒绝及旧纯镜像 UNKNOWN 保持原状态。ROG 原来源接纳和 readiness 记录单独保留，不能把本次失败归档记为旧镜像成功。后续任何优化都需要独立版本和运行批准。

## 文件结构

- `originals/science_source/`：实际使用的科学源码、原协议、固定输入规则及审阅。
- `originals/transport/`：实际使用的运输源码和容量合同。
- `originals/actual/`：原 partial、输入封存、调用结果、期限错误和完整日志。
- `originals/PACKET.json`、`originals/PUBLIC_SOURCE.py`、`originals/RUN_FREEZE_V1.json`：原 worker 的完整包与执行绑定。
- `external_originals/`：原外层日志、delivery、readiness 及安全回执。
- `reviews/` 与 `SAFE_LIFECYCLE_V1.json`：只读验收和权威终态的安全投影。

原始源码中的未运行或待审字段属于冻结历史，不追改。该目录没有新训练、自然校准、完整费用或 NDU 改进结论。私有控制器状态、会话和凭证不进入 Git；完整私有原件保存在 Library。

# 可见反馈与指数矩校准：一次真实 Colab 资格运行

日期：2026-12-25。冻结源码提交：`2bd5076324c46525ebe703931542862866448ade`。本次科学作业只运行已发布的两组标准库验证器，没有训练模型或加载自然媒体 benchmark。

## 执行结果

| 项目 | 实际观测 |
|---|---|
| Provider / 资源 | Colab standard CPU，2 logical CPUs；本请求实际拥有 runtime 与新 kernel |
| Python | CPython 3.13.18，Linux x86-64 |
| 科学提交次数 | 1 |
| 科学状态 | succeeded；cloud_execution_stopped=true |
| 可见反馈验证 | 135 配置、2,790 个完整确定性策略目标评估，exit 0；1.569822203 秒 |
| 指数矩校准验证 | 50 个二点分布配置、6,870 个计数结果；18 个 critic 配置、1,026 个计数结果；22 个接口拒绝通过，exit 0；7.942786748 秒 |
| 两个子进程总耗时 | 9.514381099 秒，非性能 benchmark |
| 观测控制 log moment 最大差 | $2.220446049250313\times10^{-16}$，对照 60 位 Decimal 完整路径积分 |
| 校准数值最小覆盖率 | 0.9998413496782766；最大错误采用概率 0.00012926329863413382，仅针对已枚举有限分布 |
| 原始云 ZIP | 46,003 bytes；22 个 payload 文件加 MANIFEST.json，共 23 项 |
| 云 stderr | 0 bytes |

源清单中的全部 10 个文件逐一核对字节数、SHA-256 和 Git blob；两份 SOURCE_MANIFEST 同时随单脚本封装。取回后逐一复验原始 ZIP 内 22 个 payload 文件，完整 stdout、stderr、两份结果、环境与冻结源均保留。

## 清理状态

科学任务已停止，完整产物已取回。普通 `manage release` 对本请求拥有的 runtime 执行一次后返回 `AUTH_KEYRING_LOCKED`、`authorization_required`，退出码 3。**当前没有确认释放 runtime/kernel。** 没有重发清理、修改认证、读取密钥或释放其他会话的资源。该原始失败与科学任务成功分别保存在收据中；后续如正常解锁完成，应追加实际释放观测。

## 原件身份

- Driver SHA-256：`86745681d55323080f265ffd60d4c7d811bd7df77300d2fb93ece17dc824f184`。
- 原始云 ZIP SHA-256：`4389223ac5c971d2860cfac8e65f7215688ac225567f37b23db672b2e7f7d355`。
- Public resource contract：`ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc`。

`CLOUD_PUBLIC_RECEIPT.json` 记录 provider、原作业身份、源码绑定、停止状态、产物哈希和清理失败；`RAW_ARTIFACT_MANIFEST.json` 是原始 ZIP 清单。完整原件保留在本任务交付中，公开结果文件是该原件的逐字节副本。

## 结论适用范围

本次关闭的是两组有限数学/数值接口的异机复验：真实可见反馈下的 terminal-entropic Bellman 控制，以及固定有限策略集合的指数矩校准。它没有建立自然文本、声音、图像、视频生成质量优势，也没有证明一般递归 NDU 的训练收敛、全模态端到端收益或 HIA 原生浮点训练能力。合成配对案例的正差值属于验证器预设分布的数学性质，不是模型能力提升。

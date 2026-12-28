# HAR 官方资源配置 V2：独立静态审阅

日期：2026-12-18（America/New_York）。审阅 `research_profile_control.py`、
V2 dispatch、资源定义和输入资源合同，并直接阅读已缓存的当前官方 manager、
account launcher、adapter、resource profile 注册表与 remote runner 源码。
完整文件 SHA 和逐项身份核验见 `HAR_RESEARCH_PROFILE_STATIC_REVIEW_V2.json`。
本次没有分配 GPU、执行 CLI、运行科学源码或修改运行时配置。

**V2 资源路由静态就绪。** 它选择官方公开支持的封闭资源配置，并为每个
seed 建立新任务身份。实际成功绑定、执行、采集和释放仍须由真实回执确认。

## 失败原因与新配置

首个 seed 的原始 wrapper 收据为失败，异常发生在官方外层数据 ZIP 的写入；
`scientific_execution_started=false`，因此它不是一次已运行训练的负面精度
结果。原始字节、异常、归档和生命周期证据应继续保留，不覆盖为 V2 成功。

官方旧配置 `legacy-600s-32m-v1` 的单文件上限为 33554432 字节。源代码确认
remote runner 把配置的 `max_artifact_bytes` 用于子进程文件大小约束，因而也
约束输入下载。固定数据外 ZIP 为 61005872 字节，超出该配置。新配置
`research-3600s-128m-v1` 是注册表的两个合法枚举之一，单文件上限为
134217728 字节；不是调用方任意指定的数值覆盖。

注册表的最大墙钟为 3600 秒，V2 提交命令仍明确请求 600 秒。共享科学预算
仍为 480 秒，准备阶段费用仍计入该预算。原有 9 MiB 输出归档、10 MiB 采集
预算和 8 MiB provider 输出流上限不变。文件限制的适配不证明任务具有足够
显存、时间或实验性能。

## 官方入口与身份传递

当前 manager 的 create 解析器公开 `--resource-profile`，其值限于注册表。
create 将合同写入新 provisioning record；相同 key 的重复观察不重新分配。
`--provision-key` 位于 account 与 action 之间，只有 scoped bind 和 run
使用它；create、reconcile、release 不使用该参数，与 launcher 解析规则一致。

scoped bind 根据任务 key 派生独立 profile 路径，核对原始账户、key 和合同。
manager 通过官方 profile 构造器绑定已注册 limits，并保存合同哈希。
没有传递账户身份覆盖、任意 profile 路径或旧 runtime 配置修改选项。
账户模板须在实际调用时替换为已经观察并验证的原账户 alias。

纯 helper 仅构造 argv、读源哈希和检查回执，没有 process、network 或资源
修改调用。公开 receipt 的 key、phase、actual_spec、ownership、提交次数、
profile_hash、resource_contract、bound hash、endpoint 和 kernel 字段与其
校验器相符。inspect-key 的 request 确实包含源哈希、runner 哈希、实际 wall
上限及 artifact 集合；terminal、fetch、日志和 release 的身份链可对应。

## 科学身份与恢复语义

三个 V1 wrapper 与 payload 保持逐字节身份；其中冻结科学模块、数据 manifest、
协议和已通过 qualification 的 summary 保持原值。V2 dispatch 所记 repository
source commit 是包含这些既有字节的发布版本，不能据此声称重做科学资格。

每个 seed 采用独立新 key。若执行观察中断，应查原 key、job、endpoint 和
kernel；helper 不提供自动科学重试。成功采集必须同时满足源和 runner 身份、
恰好一次科学 submit、终止确认、输出哈希及原拥有 runtime 的释放确认。
完整采集与科学通过仍是不同结论，后者由原始科学结果审计决定。

manager 如复用既有 runtime，ownership 或 runtime submit 数可能不满足该
资格路径；校验器会停止承认“新任务拥有的分配”。不能据此释放非本任务拥有
的 runtime，也不能把未知分配或未知释放状态当作成功继续。

## 输出归档传输补充

另读 `prepare_archive_transfer.py`：上限已从 10 MiB 对齐冻结输出归档的
9 MiB。45000 原始字节编码为至多 60000 字节，三文件批量读取的正文为
至多 180000 字节；210 个分块的固定 HAR 命名清单仍低于 64 KiB。
原归档、全量 SHA、逐块 SHA 和偏移均保留，已有目的地必须完全相同。
此工具只用于已经采集的输出，不能用于拆分输入以规避资源配置。

## 结论

没有发现阻断该固定三 seed 计划的静态接口或身份错误。可在源与审阅发布后
按原科学协议进行一次正式 V2 路由执行，保留首个 V1 准备失败与全部 V2
真实回执；本审阅本身没有执行或通过任何训练。

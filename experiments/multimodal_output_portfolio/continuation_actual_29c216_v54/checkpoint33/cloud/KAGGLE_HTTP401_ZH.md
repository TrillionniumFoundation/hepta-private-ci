# 三个 Kaggle HTTP_ERROR 的只读定位

## 结论与边界

三个已知账号各一次官方 `batch --http-timeout 15 quota` 都返回同一完整 240 字节错误：`rpc_action=refresh`、`http_status=401`、`api_error_code=401`、`api_error_status=UNAUTHENTICATED`、`remote_effect_unknown=true`。全部本地控制任务 exit 1，stdout/stderr 完整且 durable，stderr 为零，未超时。没有取得 quota 或硬件容量结果。因此，本次阻断已定位在适配器自动刷新认证的阶段，不能据此断言 Kaggle 资源不足或 16200 秒档位不支持。

这不是已经修复的认证故障。凭据为什么被拒绝仍未知：没有读取凭据、keyring、账户数据库，也没有修改认证、请求授权、换账号、重试请求或分配云 runtime。官方 quota 命令自身调用正常适配器时自动尝试了 refresh；这里明确保留该事实及 `remote_effect_unknown=true`，不宣称认证端绝无副作用。没有模型、native 数值或科学执行。

## 原始结果

| 账号 | 原只读任务 | stdout |
|---|---|---|
| qiqian | `1a2c4683ee8-49c7-1b84b` | 240 B / `fe751987fadb594eccce20cd7c7a6ef97007a6aa2df92a89604236a94b671447` |
| sunfo | `1a2c468bad4-49c7-1b858` | 同一完整原字 |
| tomas | `1a2c46904c9-49c7-1b860` | 同一完整原字 |

`originals/` 保存三个 exact normal、原 START、STATUS 和 LOGS 工具封套；`decoded/` 保存从工具 `content[].text` 中完整 stdout 解出的原始 UTF-8 字节。数值解析使用原文本和 Python 整数，不把工具结构化投影作为 u64 原件。每个 key 只调用一次，没有另发补偿性或不同 key 的 quota。

较早的完整 `hepta-compute evaluate --accelerator cpu --timeout 16200 --json` 在 `decoded/PRIOR_EVALUATE.stdout.original.json` 保留。它仅显示三个 Kaggle `HTTP_ERROR`，没有丢失字段的历史副本可供逆向恢复；本次三个 quota 是另行取得的当前公开诊断，不能冒称它们就是旧 evaluate 的原网络响应。

## 请求层定位来自当前完整公开源码

`current_source/kaggle_transport.py` 的 `RPC['refresh']` 声明 `users.AccountService / GenerateAccessToken`；`_request` 构造 `API_ORIGIN + '/v1/' + service + '/' + method`，故本适配器声明的 refresh 端点是：

`https://api.kaggle.com/v1/users.AccountService/GenerateAccessToken`

这是完整保存源码的调用路径推导，并非单独捕获的 HTTP 请求 URL。qiqian、sunfo、tomas 使用的 transport 不是同一个源码 blob；三份当前完整源码均已保存，其这两个常量与构造关系相同。原 `_request` 捕获 `HTTPError` 后只发布受控标量，不保留响应正文、头部或令牌。本次得到明确 HTTP 状态，不属于只有 DNS/连接错误而没有 HTTP 响应的诊断层次；但仅凭 401 也不能证明刷新协议实现无误，更不能区分具体凭据失效原因。

## 确定的上层诊断遗漏与独立草案

原 `hepta_compute_base.before.py` 的 `Launcher.call` 只复制 `details.failure_diagnostic`，该字段属于另一类 transport 失败投影。底层 HTTP_ERROR 已保留的 `rpc_action/http_status/api_error_*` 因而在 RouterError 包装时丢失，随后 `Router.probe` 无法在 evaluate 中发布它们。这一处可以用现有完整源码确认；它不解释或修复服务端 401。

`draft/HTTP_DIAGNOSTIC_ONLY.patch` 仅新增有限 HTTP 标量投影，并在 `Launcher.call` 和 `Router.probe` 两处透传。没有修改网络请求、refresh、账户选择、重试、ready、blocker 或资源限制。未知键、正文、URL、头部、任意异常文本和不合类型的值均不能进入新诊断字段。独立 namespace 的 after 源为 137038 B / `2b7d191f53f19c4930c25a6fb9c1437e7e52010385abba7826a2a41e0fc7383a`；原完整源码为 134515 B / `a320e54d55c55f67e23f6a9bb45a29c0cdbf3238d5d5b5128b5ab370802160d2`。

`draft/STATIC_DELTA.json` 记录 AST 除这两函数和一个新投影函数之外逐一相同。这里只做文本、AST 和原始回执关系检查，没有执行草案函数、没有部署现网，没有改变 frozen f4cb89。待根另审后，若决定修复观测接口，仍需新 release 的完整 source/runtime pins；本包不提供修改认证或绕过许可的步骤。

## 能力决策

本次证据足以拒绝把这三个账号记作已获得 Kaggle 容量；也足以停止继续换参数或重复探测。它不把旧 CPU600 私有 profile 当成 Kaggle 全局上限。上一轮完整公开能力源已表明 Kaggle generic wall 可到 43200 秒、私有新输入入口为 64 MiB、底层 artifacts 数值上限可到 64 GiB；这些声明仍未证明任一可用账号/机器能满足 joint 的全部 RAM、磁盘、身份、完整输出及失败保全要求。

f4cb89 的 desktop 来源链保持原样。本次没有更改它、也未替根决定科学执行。跨主机的内容迁移、当前环境重新资格、native ABI 和输出保全必须另立合同；新 schema 草案明确把“声明文件完整装包”与“全部转移依赖/科学准入”分开。

## 未完成项

认证拒绝原因与修复方式未知。公开 safe error 没有给出更多可用证据，因而不推测 token 过期、撤销、账户封禁、服务迁移或 SDK 请求不匹配。没有当前 Kaggle 可执行 joint normal；没有 cloud allocation id；没有新科学结果。所有历史错误和 frozen 源均保留。

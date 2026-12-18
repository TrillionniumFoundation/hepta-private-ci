# Kaggle 普通入口：HTTP 阶段实际定位

记录时间：2026-12-18 11:46 UTC。该检查承接 11:31 正常 `hepta-compute evaluate` 对三账户返回的 `HTTP_ERROR`，唯一调用现有普通账户入口 `hepta-kaggle-account qiqian batch quota`，没有启动 notebook、分配 GPU 或执行模型。

## 实际结果

H job `1a288f92b4d-774e-5273`，幂等键 `ndu-kaggle-http-detail-observation-20261218-v1`。启动于 11:46:00.653 UTC，终态观察于 11:46:04.137 UTC；状态 failed、exit 1、timed_out=false。stdout 完整 240 B，stderr 0 B；output_complete、output_durable、terminal_publication_confirmed 均为 true。

普通入口原样返回：`rpc_action=refresh`、`api_error_code=401`、`api_error_status=UNAUTHENTICATED`、`http_status=401`，并保留 `remote_effect_unknown=true`。据此可以把 qiqian 本次阻断定位到凭证刷新阶段；它尚未进入 quota 查询或 notebook 提交。不能将另两账户仅有的 HTTP_ERROR 自动归因为相同原因，也不能从此输出推断账户余额、GPU 配额或模型源已可用。

## 源码依据与处理范围

同目录的源码追踪说明普通 transport 已保留安全的 HTTP 阶段字段，但较外层 baseLauncher/Router.probe 将其压缩为错误码；普通 quota CLI 可直接显示已有的安全错误对象。本次没有更改凭证、profile、状态库、路由、权限或代理，也没有自动账户轮换或重试。未发现并验证可自动完成的普通重新认证流程，认证恢复仍开放。

`start.original.json` 保留 MCP 原始文本，其 `request_fingerprint` 为十进制 u64 原文，没有经 JavaScript Number 重新序列化。`logs.original.json` 保留原始 stdout 十六进制与文本；`stdout.original.json` 为实际完整 240 B 日志。`request.json` 是调用参数，不含凭证。源审文稿是准备证据，本页及原件才是本次执行事实。

本检查关闭了“qiqian HTTP_ERROR 发生在哪个公开阶段”的观察缺口；未关闭 Kaggle 就绪、四模态资产获取、encoder 执行或科学结果验收。

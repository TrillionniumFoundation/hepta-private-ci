# v23 Kaggle HTTP 诊断投影：独立离线补丁草案

该补丁只保留已经由正式底层 transport 脱敏的 HTTP 元数据，不改变认证、刷新、scope、账号、allowlist、任务所有权、调用次数、成功/失败判定或科学资源合同。当前 v23 原件保留在 before/，候选完整原件在 after/；现网未部署。

现役源 before 为134515 B / a320e54d55c55f67e23f6a9bb45a29c0cdbf3238d5d5b5128b5ab370802160d2；候选 after 为136635 B / 50f2df536a9af4d8419562725e84d11a70f65fadd4a7423987b325374cc15fdd；精确三处统一差分为 HTTP_FIELD_PROJECTION.patch。

1. 新增纯投影 `public_kaggle_http_failure`：只输出新 schema、provider、三个固定 RPC 名之一、严格 int HTTP status、严格 bool remote_effect_unknown，及两个可选的严格 API code/status。忽略原输入的所有其它键；不会返回 message、permission、token、body、URL 或 headers。
2. 原 `public_readiness_failure` 增加新 schema 的严格字段集门，再调用同一纯投影。原网络/Colab schema 和原分支原字保留。
3. `Launcher.call` 的 quota/readiness 原错误分支在旧 diagnostic 不存在且 code==HTTP_ERROR 时使用新投影。仍抛同一 HTTP_ERROR，不把错误改为 ready/success；原 probe 的二次投影可接受新 schema。

范围不包括改变现有 HTTP 请求或敏感错误正文处理。当前 bootstrap 会校验全23件 manifest；不能把 after/ 直接覆盖现役 v23 文件。若根或正式维护方决定部署，应使用独立版本/完整新 manifest/launcher 绑定并审核，不在本任务偷偷放宽 bootstrap。

## 确定性离线测试源码

`TEST_HTTP_PROJECTION.py` 是可单独执行的有限测试，不在本交付中运行。它只读取 before/after 源和根实际的240 B已脱敏错误，从 AST 提取两个纯函数和 RouterError/Launcher 类；不 import 路由模块及其依赖。真实 subprocess 被完全替换为内存假返回，不接网络、不读凭据、不触及运行时。覆盖：真实 refresh401 的完整字段、双层投影、旧网络与Colab诊断保持、未知字段/合成canary不泄露、bool与float等值冒充整数拒绝、非法状态/动作拒绝，以及 Launcher→错误→probe投影的完整保留。

运行合同：本地 `/usr/bin/python3 -I -B TEST_HTTP_PROJECTION.py`，源码内 CPU2/3s、AS128MiB、单CPU、nice15、alarm10s；输入仅本目录固定三件，输出一条有限 JSON。根可在全文审阅后运行，actual test result=null；本次仅 AST/精确差分和原件元数据验证，没有执行候选函数。

真实 qiqian 诊断失败保留为 ACTUAL_HTTP_ERROR.original.json，SHA fe751987fadb594eccce20cd7c7a6ef97007a6aa2df92a89604236a94b671447。此补丁既不修复认证失败本身，也不请求自动重试。

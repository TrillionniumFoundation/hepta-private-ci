# 私有 T4 六次前向：输入已封存，正式计划因认证被拒绝

本记录只覆盖准备、运输校验和一次正式只读计划。六次完整前向尚未启动，没有 allocate、私有上传、kernel 或模型执行，也没有新的准确率、收益或 NDU 结果。

## 固定科学范围

原开发样本 0、15、31 各两次，保持原 token/mask/marker、FP32 参数、未合并 RowLoRA 和原 capture 源。新 T4/兼容框架版本属于独立数值 epoch；历史 ROCm 字级比较仅作诊断。缺依赖、API 不兼容或 strict load 失败均保留，不安装依赖或改精度。WATCH 226 和已曝光 480 不参与选择。

冻结协议 12909 B，SHA256 `642b603a36cf39aa1f46819dff4264a328d8799c4c3cc5a15af613bd21558ecf`；入口 3991 B，SHA256 `f2622062d26dc22bfead5dc2e198442e27d1661e7f0b595a00f21097da79749b`。七份私有输入共 782090 B；清单 SHA256 `815745150a37253180b653a5aa40e51bb9a9cac78ebe0d2269233528377a6f11`。完整源审与最小状态变更差分同时保存。

## 一次仅新建暂存与独立全字读回

H job `1a29cf3f0e2-d253-9046`，key `wsp0b80-pocket72-private-t4-sixff-stage-v1`，原进程 succeeded / durable exit0。九文件 788024 B全部写入并读回，stdout 85 B、stderr 0；测量至 receipt 的 CPU 0.008415926 s、wall 0.019292399054393172 s。独立按固定版本回收全部字节均相等，完整读回记录 SHA256 `b5f47c12ce267b9f139f54e85f36498fb1b4070c60467565812d6c14bcafb867`。

首次工具返回后本地保存曾因 ENOSPC 失败；原 H 调用没有重派。原返回先保存为私有 Git blob，随后恢复本地。该传输/本地存储异常不改写为科学失败。

## 一次正式只读计划的失败

原请求 SHA256 `016ac878b00e34c194c7ced05781a65dff20f518d0386d33093692312b8d1447`，固定 qiqian / Colab / T4 / 180 s，独立入口 `hepta-compute-private-gpu-v1`。H job `1a29cf7426d-d253-9091`，key `wsp0b80-pocket72-private-t4-sixff-formal-plan-v1`，完整终态 failed / durable exit2，stdout 552 B、stderr 0，未取消或超时。

原结果为 `NO_READY_ACCOUNT`，该账号 `authenticated=false`、`ready=false`，阻塞码 `AUTH_KEYRING_LOCKED`。这发生在形成 PLANNED 科学记录之前。当前 owner 身份、active 数、T4 准入和费用没有被本次计划确认；不以旧快照替代，不生成 execute 请求。

固定源的 SecretService 前置检查会在 collection 为 locked 时返回该码。授权源有两次检查，固定码不能区分是哪次，也不能据此断言从未读取缓存凭据或发生认证 HTTP。普通恢复需要账号所有者使用正常 OS 会话解锁；本次不改后端、读出凭据、切换账号或调用 authorize 绕过拒绝。见 `AUTH_REJECTION_SOURCE_TRACE_ZH.md`。

## 旧只读 inventory 的独立未知记录

原 H `1a29ce85474-d253-8f42` 的 launch outcome 未知，随后同身份查询发现原 job 目录不存在；这不是历史零执行证明。经正式 `retire_unobserved`，精确 request digest `435e97e8dc120e222b348ffb5248d5435a5de868b6b4df0a14b20d2bd76d52bc` 的未来原 launch 已 fence，历史未知仍保留。它不是本次正式计划，也不得重放来补费用。

## 证据与边界

完整冻结输入、暂存源/请求/回执、全字读回、计划完整 stdout/stderr、终态及旧未知退休记录保存在同阶段私有档案。没有生产权重、服务或 broker 操作。工程链通过和输入暂存成功不意味着模型兼容性、能力提升或经济收益；认证阻塞未闭合。

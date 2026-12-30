# 原 PFT 云请求：原路由恢复与官方对账

本轮找回了四个 Kaggle 科学请求的原账户与原 provider key，并沿这些身份执行了官方对账。四个原记录都真实存在；当前正式 `resume` 均返回 **HTTP 403 / PERMISSION_DENIED / kernels.get**。其历史执行结果仍未知，未取回新的科学产物。

## 本轮确认了什么

原 full70M 请求 `pft70mfulla20261203d163` 的后续一次 `NOT_FOUND` 来自不同账户路由。现在已根据最初 dispatch、plan 和 source hash 找回原路由，并读到原始 durable 记录。那次不同路由的 `NOT_FOUND` 不能用来证明原请求不存在或没有执行。

| 原科学条目 | 原身份对账结果 | 当前可作的结论 |
|---|---|---|
| full70M 完整比较 | 原记录存在；官方 GET 403 | 历史 submit 仍可能已发送；无原 kernel/version ACK |
| H4 14M | 原 provider key 与包装源码 SHA 一致；官方 GET 403 | 原结果未恢复 |
| 1024 确认试验 | 原 provider key 与包装源码 SHA 一致；官方 GET 403 | 不更新原有科学分数或验收门 |
| 14M 内存试验 | 原 provider key 与包装源码 SHA 一致；官方 GET 403 | 内存科学证据缺口未闭合 |
| bounded70M attempt03 | 返回保留的 succeeded 回执及三件原产物 SHA；刷新报 IntegrityError | 历史产物已保留，当前云生命周期和 release ACK 仍未确认 |
| 替代 Colab allocation r1 | 本轮未重查；既有证据仅关闭当时 current lifecycle | 保留历史 allocation unknown，不重投旧 key |

四个 Kaggle 请求在 `resume` 前后均维持 `UNKNOWN / MAY_HAVE_BEEN_SENT`；event count 都是 4，原 updated_at 均未改变，kernel ID 与 version 仍为空。GET 错误中的 `remote_effect_unknown=false` 只描述这次读取操作，不能取消历史 submit 的不确定性。

## 源码与身份约束

两套实际账户 release 的 CLI、create-only override 与父适配器均逐件核对 SHA，执行前后重复检查相同源码。父适配器 `kaggle_jobs.py` 为 66,760 字节，SHA256 `5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef`；create-only override 为 19,000 字节，SHA256 `cf47a57c22447a2b018d9613dc4b52a6b7bfa30eb76a6a0f930a8d5a11f7d5d1`。

被执行的官方 `resume` 路径仅检查既有 ACK、执行 GET、记录正式观察；没有 submit 或 replay。调用前还核对原 request ID、source SHA 与 input digest。未改授权配置、账户映射或 admission guards，未手工编辑台账。本轮新增科学提交和模型调用均为 0。

另对三个原账户各做了一次自有 notebook catalog 的官方只读请求，page size 为 CLI 允许的 200；三次均返回 HTTP 400 / INVALID_ARGUMENT。未得到目录，也没有观察到“空目录”。拒绝原因尚未证明，不能把该结果解释为对象不存在。

## bounded70M 的证据范围

原 adapter job `1bf65973-6f83-463d-adca-185119c3444e` 返回 `cloud_observation=retained`、`cloud_execution_stopped=true`，并保留：

| 原产物 | 字节数 | SHA256 |
|---|---:|---|
| bounded70m_evidence.tar.gz | 846449 | da7ae9b848414c8aa7d6d7f412b5a2dea7f7bd5187a7582214d65d7fe5fa8251 |
| bounded70m_index.json | 12750 | 5c6767733892f0a92375850d593b4fb17596d0e6c32b0771cc3fee8c2c83f33f |
| bounded70m_receipt.json | 6072 | b18ee52c271fd1e1a2b09a2f235cb40c4fda01ce4120f928a63e4255174b1120 |

这些值与固定历史提交中的 collection/index/receipt 一致。这次状态读取同时报告 `refresh_error=IntegrityError`，因此保留状态不构成新鲜的远端生命周期证明，更不等于 release ACK。该 bounded 实验也不是 full70M 完整比较的恢复结果。

## 可追溯记录

历史来源固定于 [hepta-papers 的 df82092 提交](https://github.com/TrillionniumFoundation/hepta-papers/tree/df82092f0b28a920c3b2406ed936624dad94f1cc)。本轮四个观察 job 为 `1a273e87337-10ced-17c8f`、`1a273f6ce7f-10ced-17dd2`、`1a273f9a763-10ced-17e1a`、`1a273fce579-10ced-17e7e`，均正常结束且日志完整。观察器成功仅表示对账过程完成；四次 provider resume 本身都返回 exit 1。

公开 JSON 保留 request/job/hash 与逐项结论；24 份原始观察、前后状态、完整错误、源码绑定和账户路由保存在私有审计材料中。新云任务的 readiness 或后续独立实验不能关闭这些旧请求的未知状态。

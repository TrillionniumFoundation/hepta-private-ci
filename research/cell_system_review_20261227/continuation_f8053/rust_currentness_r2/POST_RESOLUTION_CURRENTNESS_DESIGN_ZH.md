# Parameter plasticity：owner 解析后的 currentness 边界

## 本轮精确范围

冻结基础为交付分支 c128190fa2a1d1701879b8a79f248aa3c91e0a58 的 Rust 输入；主线 HCSN 合入后的 c695baeb1944d3b65f5d555d1f4fb3854caaca55 不改变这些 Rust 字节。本候选 4 个文件由统一 36 文件构建验证，尚未通过标准门时不标记闭合。

本改动只收紧 parameter proposal 的 owner 解析与 product authentication 之间的边界。它不改变 topology proposal，不把现有只读 owner 解析替换成生产 issuer，不修改 attestation、receipt 时间、digest、授权 policy 或 generator identity。

## 时序与合同

1. 保留 dequeue 前现有 readiness 与宿主时钟样本 t0。
2. 通过已有真实 `PlasticityOwnerEvidenceResolverV1` 完成现有 admission 解析。装饰器只旁观返回的真实 receipts，记录共同有效窗口 `[max(observed_at), min(expires_at)]`；原 receipt 完整返回原有验证器。
3. 先确认重新解析的 admission 与提交 admission 完全一致。
4. 解析返回后重新检查完整 daemon readiness。检查失败、状态已 drain、generation 已变或 readiness 无法取得均拒绝进入 product mutation。
5. 读取第二个真实宿主时钟 t1。时钟读失败拒绝；t1 < t0 拒绝；t1 不在共同 receipt 窗口内拒绝。
6. 向原 `propose_authenticated_parameter_plasticity_v1` 传入原 request、原 verifier、原 writer、原 anchor 与 t1，保留原认证及持久化路径。

到期合同保持 inclusive：`t1 > expires_at` 才因到期拒绝。`t1 == expires_at` 与既有 resolver 合同一致，未自行引入半开区间。

在 resolver 成功返回、receipt 校验成立且 t1 检查通过的条件下，能证明每个已观测 receipt 的 observed_at <= t1 <= expires_at。证明只依赖区间交集；未把签名认证、当前 epoch、业务授权或跨 owner 锁关系化约为 digest 相等。

## 锁顺序与阻塞

装饰器不获取额外 owner 锁、不持有真实 source guard、不发起第二轮 resolver 调用。原 resolver 返回后其 source guard 已释放，才调用 state readiness 与第二次时钟读取。因此没有增加 owner→state 与 state→owner 的同时持锁环，也没有重复解析再度引入同一锁等待窗口。

测试持有配置内同一 NDU journal 的真实 write guard，实际 resolver 必须等待该 journal 的 read guard。通知装饰器只在该真实调用前通知测试，不提供 receipt、signature、source state 或 admission 决策。测试使用两个 Tokio worker；持有 write guard 的词法作用域在等待 proposal response 前结束，避免测试自身保持锁直到 await 完成。

## 必须通过的真实锁等待回归

| 条件在 NDU 锁等待期间改变 | 预期 | 文件合同 |
|---|---|---|
| 时钟从 50 到 61，原 receipt 到期于 60 | Stale | 5 个既有 owner 文件逐字节不变 |
| 真实 registry 进入 Draining | Unavailable | 5 个文件不变；不读取第二个时钟 |
| 第二次时钟读失败 | Unavailable | 5 个文件不变 |
| 时钟从 50 倒退到 49 | Stale | 5 个文件不变 |
| 时钟从 50 到 55 | 原 proposal 成功 | parameter journal/anchor 改变，其他文件不变；保留原 generator attestation digest |

上述用例是 gate 的必需 JUnit 名称，不以辅助模型替代原 resolver、writer 或 daemon registry。

## 尚未声称解决的边界

独立 source locks 不会一直持有到 proposal journal/anchor 持久化。因此读取 A、再读取 B 的过程中 A 可发生新状态变化；t1 后仍可发生 authority/generation 改变或写入 I/O 等待。该候选不建立跨 owner 原子 snapshot，也不建立跨 journal 原子事务。

完整 `full_transaction_freshness` 还需要可审计的同一授权 epoch／transaction lease 或单一 commit owner 线性化协议，以及明确的截止时间线性化点。必须覆盖“所有 owner 解析完成后、首次持久化前”的真实失效竞态，并定义 journal 已写而 anchor 失败时的恢复规则。不能把再次取一次时钟、重新签发 receipt 或本地测试 issuer 当作该协议的替代。

## 实际验证身份

统一组合 manifest：`4a2817d82c4777f5687dbcf72ee091eb7cad85e1ea14ce70481f02a554f2a5aa`。

远端受控源码：`/home/qian-qi/hepta-cell-audit-f8053/currentness-r2/source`。

标准门使用真实 CLI 构建、`just test -p codex-hepta-agentd`、`just test -p codex-hepta-infer-worker-host` 与项目限定的 fix/fmt/diff-check。原源码 `/home/qian-qi/hepta-cell-audit-f8053/source` 保持只读。结果由最终 gate 报告独立记录，不在本设计中预宣告通过。

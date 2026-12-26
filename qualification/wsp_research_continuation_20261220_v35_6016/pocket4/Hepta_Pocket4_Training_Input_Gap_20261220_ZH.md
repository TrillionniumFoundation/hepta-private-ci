# Pocket4：日历窗口后的真实训练输入阻塞

日期：2026-12-20，America/New_York。本文依据本次独立文件快照、实际服务状态和已部署 collector 源码；各文件的采样时间不同，不是跨文件原子快照。

## 已确认的实际状态

纽约 17:15:46 的完整训练控制状态为 **WAITING_FOR_NEW_MATURE_LABELS**。任务累计仍为 114 completed、2 failed、0 running、0 admitted。训练服务的 systemd 状态是 active/running，但当时没有实际训练任务；不能将守护进程存活写成模型正在更新。

当前资源诊断没有阻塞：MemAvailable 为 10,685,206,528 B，full memory PSI 的 avg10/avg60 均为 0；manual hold 不存在。当前存储也满足原准入门。新日历窗口已经到来，原日历 HOLD 被真实的成熟标签缺口替代。

| 原训练池字段 | 实际值 |
| --- | --- |
| primary horizon | 300 秒 |
| maximum anchor age | 86,400,000 ms，即 24 小时 |
| mature / new mature rows | 0 / 0 |
| selected primary anchors | 0 |
| 因超过时效排除的 anchor | 136,821 |
| latest quote | 2026-11-03 23:59:12.990，纽约时间 |
| next training input | null |

原 `new_source_quotes=802232` 字段保留，不能解读成今天新产生了 802,232 条报价；最新时间及合格训练池均不支持该解释。训练配置继续要求 24 小时内的成熟数据，不以过期数据填补短缺。

## 数据链进一步定位

17:21:51 发布的数据健康状态为 `HOLD_NEW_FUSION_WINDOW`，24 个窗口全部 `INPUT_UNAVAILABLE`，可用窗口为 0。原因同时包含完整历史跨度不足、最新权威报价不新鲜以及端点／路径覆盖不足。该状态绑定的最新来源报价与训练池一致，仍为 11 月 3 日。

17:25:23 的真实 feed 状态说明 collector 进程正在运行，但本段 **84 次失败、0 条有效 QUOTE**，全部原因是 `SOCKET_CONNECT_FAILED`。这比“没有成熟标签”更接近根因：新鲜报价尚未进入训练来源。对应部署源码 `shadow_source.py` 的唯一网关操作是原 `market.get_quote`，不重写时间戳，不插值缺失数据。失败调用保留为 FAILURE 记录，不能变成训练样本。

EUR/USD 驱动的独立 observation 状态正在更新错误心跳，其最近错误为 `PNL_READ_STREAM_CLOSED`，历史报价最后一项停留在 11 月 3 日 17:31:58.629。BTC 驱动文件更早，服务为 disabled/inactive；本次不将其历史记录当成新的输入或模型收益。

进一步服务观测中，Laya feed、trainer、source-health 及 EUR/USD driver 均 active/running；gateway 亦显示 active/running，但 execution 为 activating/auto-restart，`ExecMainStatus=6`。这几个独立快照不能证明同一瞬间所有 socket 状态，也不能仅凭 exit 6 推断具体代码缺陷。当前已经确认的阻塞是采集连接失败和数据不新鲜，执行服务的具体失败原因仍需由原服务日志和实际入口绑定确定。

TCP/UDP listeners 读取不覆盖 Unix socket，因此不能拿这次 network snapshot 证明 Unix socket 存在或不存在。一个仅查询四个 unit `FragmentPath` 的有界 `systemctl show` 请求返回 `launch_unknown`，原身份 `1a295917859-d253-1056`；随后同身份只读 status 在目标主机找不到该 job 目录。该请求结果继续记录为未知，未以另一个 key 重投。两个链接 unit 的文件读取被工具的 symlink 能力限制拒绝，原拒绝保留。

## 模型身份与本任务的边界

当前候选仍为 `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`。本次 normal `file_info` 再次给出实际 adapter 9,988 B / SHA-256 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`，与此前完整取得的小适配器一致；本次未重新下载完整 adapter 或底座。

最新候选的原注册仍为 `NO_FORWARD_TRIAL`，其 checked_at 仍是历史记录，future observations 为 0；44 个完成候选没有 forward trial。当前状态未授权自动交易，订单计数为 0。之前研究的 Fit53/Q147 与这里的 Laya/ModernBERT 是不同模型：本次没有据 HIA 功能通过或 Fit53 的设计世界改善宣称 Pocket4 已增益。

**对避免无效训练的直接结论：** 当前障碍先于参数优化。保持原训练目标和时效合同，权重修改不能生成真实未来报价、解除行情连接失败或补造独立 forward 样本。应先修复正常只读数据入口，在实际新数据足够成熟后再由原控制器判断训练资格。不能降低数据门来制造运行中的训练任务。

## 已保全证据

`ORIGINAL_TOOL_OBSERVATIONS.json` 与 `ADDITIONAL_TOOL_OBSERVATIONS.json` 保留原成功、失败和未知响应。`COMPLETE_REMOTE_FILE_MANIFEST.json` 记录 20 份完整远端 UTF-8 文件的独立版本、大小及 SHA；每份原 text 重编码后与原 tool SHA 相同，未做重排或补换行。私有包保存配置、源代码、驱动状态和网络原始记录；GitHub 只发布本摘要与去除私有路径／版本的工件身份清单。

核心原件：17:15:46 控制状态 7,038 B / `ea6119860684ac249e9d8e9f78df6a31ab6ca7cc17b8330a92d4d50451076cf6`；健康状态 64,758 B / `eda815916f11c63840e24a773871529ac883056258da3bfb19f6d08a2a5501a7`；feed 状态 2,829 B / `8e2c51017ea8e647fecc7b5f54c2c4371f61cb308efa7e328fe8fed37a698c01`。本次没有新模型训练、参数编辑、服务重启或交易操作。

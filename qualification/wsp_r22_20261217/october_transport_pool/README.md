# October stage0：连接复用运输试运行

本目录保存一个已冻结且已完成的独立运输试运行。实际结果为首个缺失小时返回 503，40/88 未增加；两次 GET、两次完成 TLS 握手、零次 socket 复用，耗时 20.144 秒。本次没有建立连接复用的真实收益。代码只针对原 manifest 中的 88 个 stage0 小时，不修改原 v3、日期、URL 对应数据、SHA、解码器或实验阶段。

## 设计依据与已完成资格

原 v3 使用 urllib.request；该实现默认关闭每次 HTTP/1.1 连接。历史 16 份完整 source receipt 已证明的失败分布为：503 五次、connection reset 四次、read timeout 四次、TLS handshake timeout 三次。连接复用针对重复建连/握手的开销；它不保证解决源站 503 或断连。

新代码对两台原 canonical publisher host 各保留最多一个 HTTPSConnection，串行读取。最终 body 的 exact bytes/SHA 通过才返回并 create-only 发布。redirect 只跟随服务器 Location，仍必须是当前原小时的相同 path；只把 HTTP 升级 HTTPS，不换主机集合或资料。默认 TLS hostname/certificate 校验保持。显式代理如果不能等价支持，则零请求拒绝，不擅自改直连。

资格在 CPython 3.12.16、OpenSSL 3.5.10 的本地无网络 mock 上完成，9 个 test cases 通过；验证同 socket 复用、server close 后仅在下一请求新建连接、503/连接重置不内部重试、非法 host/path/scheme 不 follow、body 长度/SHA 不符不返回、代理零请求拒绝、大 redirect body 不留未读字节、redirect 上限。该资格不证明 pocket4 的真实吞吐量或 TLS 稳定性，也不涉及模型。

## 唯一请求与当前观测

- 稳定 key：`wsp-r22-stage0-pool-pilot-ef7f2d66edc9-01`。
- 正式 job：`1a282ebeced-774e-de1`。
- 原请求 digest：`3629a9302c03a999096e5202a275242d5ba6fa7fe8dd6bdec3ca0a9fedc8a61a`。
- 最终源码 SHA-256：`bcd41aa5fd626741c4ba2109d3a73d8d4a7d844e3225f5624ef549ffbf501256`。
- 这里的 pass 17 仅指本轮已经逐份绑定的原 v3 八次批次、接续 v3 八次批次与此 pilot 的累计序号；它不声称统计更早版本/helper 的全部历史 HTTP 调用。此前两个 8 次批次都已正式终态。此协议只授权一个 pass。
- 首次启动调用收到 MCP Internal error，执行状态当时未知；同一完整请求/同 key 调和后正式返回 launched。没有换 key 或不同 payload 重放。
- 启动后的首次 status 和 read 均因控制通道 SSH 连接关闭失败；后续同身份读取取得正式 failed exit2、complete/durable 日志和完整 source receipt。HTTP 503 出现在 07:34:10 UTC，首缺仍为 08/12。同小时 503 streak 为 1，未启动新的 source pass。
- `ACTUAL_RECEIPT.json` 15536B 的 SHA 为 `3b853e32c36c83c3bbb8769c9a0c5f8435b32ce0350861407fee16157d6a2fac`；40 个小时的完整身份列表与前一已摄入 receipt 完全相同。

源码的 1500 秒门在每个 GET 之前检查；它不是覆盖任意慢速 response read 的独立进程硬计时器。H owner 的 1800 秒 timeout 才是请求的外部硬上限。socket timeout 为每次阻塞操作 25 秒。若 H 超时杀死作业，应保留正式 failed/timed-out 状态及已有字节，不能因为缺少末尾 receipt 推断成功，也不能自动重试。此说明明确原 LOCK 的预算实施范围，不改已冻结源码或运行。

## 数据和历史连续性

原最后 receipt SHA 为 `e4cfdc9eb6761c9deb4d03687f5441a6f56cf1f5177e8854cb56d7e146300ef3`，40 个小时的身份列表和已完成本地逐字节摄入记录一致。临时存储重置后，本地 raw cache 正从同一远端 immutable archive 恢复；不会重新采集模型或用摘要伪造原始数据。

新的 helper 在网络请求前验证原 v3 完整 SHA、原 manifest、最后完整 receipt、全部现有白名单原字节和同一首缺小时；保持同一个目录锁与 create-only cache 发布，并为这次 pilot 建立唯一 create-only claim。任何身份变化直接停止。当前首缺为原 2026/09/08/12h_ticks.bi5（Dukascopy 的零基月份路径，对应 10 月 8 日 UTC12）。

下一 pass 不能从本目录自行触发。须先获得本次正式终态和完整源站 receipt、摄入所有新增已验证字节、复核失败，并建立另一个明确有界的接续记录，保留总尝试数与同小时 503 streak。503 至少等待 120 秒且遵守更长有效 Retry-After；同小时连续 3 次 503、401/403/429、SHA 不符继续按原规则停止。

## 可发布与私有内容

可发布本目录 Python 源码、LOCK、QUALIFICATION、MANIFEST、两次 launch 观测及本说明。完整原请求含远端路径，只保存在私有目录/恢复 store，不进入公共源码包。原 BI5、archive、checkpoint、任何源代码外的权重/激活也不随此目录发布。

没有读取 stage1/2、解码报价、打开 NPZ/模型、拟合、DP、训练或改变服务。网络运输资格或成功恢复小时数都不是模型/NDU 收益。

来源：[Python urllib.request](https://docs.python.org/3.14/library/urllib.request.html)、[http.client response drain contract](https://docs.python.org/3.14/library/http.client.html)、原 v3 源码与本任务 SOURCE_FAILURE_DISTRIBUTION_16.json 的完整原回执绑定。

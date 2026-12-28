# 本轮资源实际观测

HeptaRuntime 已安装的正式 `hepta-compute evaluate --accelerator T4 --timeout 120 --json` 在 ROG 上执行完成（H0），但六项资源均未 ready。
Kaggle 的三个账户返回 TRANSPORT_ERROR；其中一个明确给出 DNS errno −3，并保留 refresh remote_effect_unknown。
Colab 的三个账户返回 AUTH_KEYRING_LOCKED。以上不能解释为凭据无效、额度耗尽或已取得 GPU。

ROG 官方网络只读观测显示 Wi-Fi wlp194s0 为 DOWN、无地址，无默认 IPv4/IPv6 路由；Thunderbolt 控制链仍存在。
一次正常 `nmcli connection up` 对已有连接 UUID 的恢复请求真实 exit 4：
`Error: Connection activation failed: Not authorized to control networking.`
完整终态和75字节stderr已保留；没有提权、修改路由、改账号权限或重试绕过。
已向用户异步请求在 ROG 桌面恢复既有 Wi-Fi 并解锁 Colab 系统密钥环；其余源码/证明/正常桌面门继续。

另对 desktop 的准确已知路径 `/home/qian-qi/.local/bin/hepta-compute` 做了一次 file_info，返回 FileNotFoundError。
此结果只说明该路径不存在，不证明其他目录或其他主机没有资源入口；没有擅自复制 ROG 凭据或安装来源。

Laya 的两次 bounded 官方目录搜索返回 native_worker_setup_error，遍历覆盖为 false；零结果不能当作模型不存在。
后续 ROG process_list 返回 MCP timeout；另一个并行 DTO 未完成保留，状态未知。没有因此启动训练、读取未准入权重或取消共享进程。
原 Laya owner/训练 guard 和历史 ROG 传输 unknown 保留；新桌面测试或本次网络失败均不解决它们。

`OBSERVATIONS.json` 包含准确请求、原 H text 响应、无损解码记录和 Root 观测范围。
原 MCP `content[].text` 是大整数身份的权威文本；不要用可能被常规 JSON Number 舍入的 structuredContent 重建 fingerprint。
`LAYA_DISCOVERY_SOURCE.json` 保留已阅读全文的原固定包，不将失败搜索升级成完成清点。
原 host 时间按原字保留，只作 provenance；面向用户的日期沿 2026-12-22 America/New_York 客户端上下文。

没有创建 Colab/Kaggle 模型任务、分配 GPU、读取凭据内容或声称真实多模态训练已运行。

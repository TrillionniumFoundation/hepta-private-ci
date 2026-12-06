# Mac 备用接入的只读部署盘点

2026-12-06 的三个原始 durable job 均确认 exit 0、stdout 完整、stderr 为空。首个调用因 executable 不是绝对路径而在启动前被拒绝；修正后沿用原操作键，只启动了一个原始 probe job。`MANIFEST.json` 列出原 job id、逐文件 SHA256 和 Git blob，保留原失败记录。

Mac 是 arm64 macOS 26.6.2。实际 upstream Codex 原生执行文件报告 `codex-cli 0.133.0`；它的 `login status` 返回成功并包含已登录标记，原输出未保存。配置白名单读到模型 `gpt-6.1-sol`、reasoning `high`，没有自定义 model provider。凭证内容未读取、未复制。该结果证明本机有可复用的已配置账号入口，尚不证明一次模型调用成功。

观测到运行中的 Codex 与 Hepta runtime controller/tunnel。runtime controller 是操作者执行控制层，不能充当本任务的生产学习 LedgerWriter、独立 Observer 或 FinalUse authority。有限检查范围内未观察到候选 Rust `hepta-agentd` / `hepta-infer-worker` 的运行实例。

daily-provider 与 daily-bridge 的旧 launch plist 存在，实际脚本指向 `HEPTA/provider/v149-r2/source`，provider 的 Codex 及 state 路径存在；这两个 label 未出现在首轮运行列表中。这里只读取 Label、Program、WorkingDirectory、flag 名和 model/codex/state 等白名单参数，未导出环境变量值、完整敏感 argv、token 或用户轨迹。源码目录名只是后续定位线索，不把历史资格化目录判定为生产 owner。

普通启动路径没有观察到 Observer/ledger/witness/shared-terminal 配置键。这是有限范围的“未发现”，不是证明全机不存在 authority。后续将以现有登录在原主机完成隔离真实调用；生产学习接线仍须使用原始观测、真实 owner 及其授权，不能由此盘点或新建配置自动获得。

没有重启、停止或修改任何现役服务。三个脚本及安全结果均保留，未上传 auth 内容或原始用户会话。

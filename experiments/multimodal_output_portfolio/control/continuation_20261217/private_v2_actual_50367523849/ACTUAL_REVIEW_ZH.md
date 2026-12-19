# Private Terminal-table V2：真实 checkout 失败

run 50367523849 / job 155385454837 已 completed/failure，attempt 为 1。
完整 job log 与正常 jobs API 确认：第 2 步工程事件 checkout 失败，固定 Rust checkout、工具链和全部 build/test/fix/fmt 均 skipped。
本轮没有执行 Rust gate，因此没有 JUnit、编译成功、测试数字或格式化 patch 可报告。

## 原件身份

- 事件头：b8ed08e6391c7ab893523d3fba9639a4af8be088。
- 原声明 source：8c4bc467385f24206fce64d2c05f9e4b4758f16b；format base：2bc2d45fb1d138c76a51160e2e8d8b911242f66b。
- artifact：17262113424；完整 ZIP 880 B，SHA256 fff07eda2dcb9f03980ceab149482be5cbe4c88045f5ad25affaf322b89be19d。
- 完整工具解码 job log：21166 B，SHA256 6bc36c9ab78de68d8471c1e689ee5f3049347b8457ce30b807ce6442385f7a37，保留原 BOM 和时间戳。

## 可确定原因

原 actions/checkout 固定为 de0fac2e4500dabe0009e67214ff5f5447ce83dd。
它对精确事件 SHA 执行普通 git fetch；三次均报告 Failed to connect to github.com port 443，git exit 128。
首次时间 20:08:23.3817378Z；随后原 action 内部等待14秒、20秒，各尝试一次，连接失败分别报告19/19/24 ms。
20:08:57.5988017Z checkout 最终失败；这不是本助手触发的三次工作流或修改后的执行。
后续 auth cleanup、Retain platform outcomes、upload artifact 成功，不改变 checkout 结论。
没有证据表明 SHA 错误、认证被拒或 Rust 源错误；日志不能进一步确定连接故障究竟来自 runner 网络、路由还是服务端。
不据此放宽 pins、换凭据/代理、修改产品或冒称整个 GitHub 全局故障。

## 完整运输核对

唯一纯数据接收命令 exit0，tool wall 0.467436519秒；没有 H、候选运行、测试或科学重跑。
按平台完整880B/SHA核后保存原 ZIP，三成员共1067B，全部CRC、原两行SHA清单和Git framing独立核对通过。
原件为 workflow_context.json（208B）、workflow_steps.json（555B）、workflow_metadata.sha256（304B），无其他成员。
context精确绑定事件/run/attempt/source/base；steps精确为 engineering failure，source/python/tools/rust/gate skipped。
原绝对路径 checksum 原文保留，没有用本地路径替换。
source/base只是 workflow 声明的目标；源码 checkout 没运行，不能宣称68针已在runner检查。
没有 gate execution_receipt、JUnit、source before/after或后处理字节；上传成功不能代替这些缺件。

正常 dedicated API、完整 run 元数据、job log与artifact下载均成功。
两次额外 generic job/artifact URL查询被工具以 INVALID_ARGUMENT/HTTP400 拒绝，错误原件另存，没有绕过限制。
接收器73行只读下载、ZIP/JSON/hash/CRC并保存原件；通过仅指运输核对，实际workflow仍failure。

## 后续边界

旧attempt保持原样；任何由ROOT决定的正常新attempt须另留真实ID与终态，固定事件、source、完整测试和资源约束不变。
原private V1编译超时、旧owner/cache测试错误及其他run均单独保留，不能被本网络失败覆盖。
本次没有取消、重发任何job，也没有修改Git refs。是否准许同workflow新attempt另做源码静态核对，不从本文预先推断。

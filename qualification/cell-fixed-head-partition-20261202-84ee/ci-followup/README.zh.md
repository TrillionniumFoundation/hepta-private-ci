# #7953 自动检查后续记录

初始证据提交 `b8520fcbceb1d71eb1535a78ef6abc548f2923dc` 的两处自动检查失败
已保存完整原始日志。本次仅在项目已有 `.codespellignore` 追加一个技术词
`reencode`，保留所有文件的拼写检查范围。

Codespell job `143224649119` 报告的唯一问题来自基线已有冻结协议：
`qualification/dense-kernel-router-20261201/PROTOCOL.json:27` 中的
`decode/reencode`。该协议没有修改，SHA256 仍为
`27fe4a375e174ce61bbd887fa573bc29276e1d35b578db809a696003b8ce0d1a`。
添加技术词不会改变协议、候选搜索、阈值、测试或科学结论。

Architecture source-head job `143224648452` 在 `apt-get update` 阶段遇到
Ubuntu noble-security 镜像同步：`Translation-en.xz` 实际长度 255572 字节，
索引期待 255760 字节，apt 正确拒绝并退出 100。该次执行未进入后续 Rust
资格步骤。原始失败保留，不用本地 256 项成功替代该 CI 失败；也未关闭 apt
的长度或 hash 校验。Base-merge architecture 在同轮记录为成功。

当原 workflow 完成并允许正常重跑时，可对同一冻结源码执行 GitHub 的
`gh run rerun 46812108637 --failed`。环境重跑产生独立 attempt；初始失败
不会删除或解释为首次通过。此文档不声称该重跑或新的词表提交已经通过 CI。

`original-failures.json` 记录原 source/base 与两个解压日志的 SHA256；
两个 `.log.gz` 是 GitHub job 日志的无损压缩。原始 256 项包测试日志、source
manifest 和环境查询记录保持原样；上级 README 已显著更正工作目录导致的
编译器版本描述，其 `SHA256SUMS.json` 随 README 更正更新。此子目录与
`environment-correction` 各有独立的 `SHA256SUMS.json`。

# 独立 environment-only stdlib 定位 R0

这次新任务仅为取得真实解释器、根目录、原 guard 的触发 path/stat/额度及完整已读取前缀。原 ACT preparation R1 不重试；新结果不能倒填其未知首因，也不授予 B3、Rust、ACT、forecast 或 owner 资格。

## 环境身份

原完整日志记录 runner 2.338.2、Ubuntu 24.04.5、image ubuntu-24.04/version 20261129.29.1。原 disk prepare 实际解析并保留 /usr/bin/python3.12，但没有原 Python ELF SHA 或 full sys.version。原 APT_INSTALL.stdout 为11升级、13新增，列表没有 Python/libpython，但包括 OpenSSL 等。因此这里只固定同 runner 家族和明确解释器选择，分别记录新字节身份，不能声称完整旧环境重现。相同 image version 也不替代字节认证。

## 精简后的固定步骤

1. 新 push marker、完整变更路径、实际父提交、run attempt1 严格绑定。只 sparse checkout 诊断 capsule 和 workflow。R70按实际父提交和完整变更集完成独立绑定；execution_enabled=true仅启用本次环境定位，实际执行等待该固定提交发布。
2. admit 在写新真实 runner/Python/Actions 元数据后，检查 Linux x86_64 little-endian、resolved /usr/bin/python3.12 和3.12版本选择。通过原 custody.run_control 的4条有限 Git 命令核原 HEAD、parent、marker、完整changed-paths；保留原 pidfd 终态，不主张任意后代隔离。
3. observe 在完整 source SHA / namespace 核对后，仅抽取已审 common/prepare 所需诊断函数。先保存 full Python version、ELF SHA、sysconfig 两根、实际 signal mask/resource 和全部输入身份，再做一次 stdlib_inventory。原192 MiB/4096、ordinary/O_NOFOLLOW/稳定身份/EOF/排除项不变。
4. 原 guard 拒绝时，触发证据先落盘，再原退出1；不跳过继续、不换解释器或 image 自动重试。成功才输出完整清单；不使用旧 FROZEN_ENVIRONMENT 名称。
5. collector 封存原 source/manifest、stdout/stderr/退出、观察/拒绝和全清单前缀，逐成员 SHA/CRC 回读后写 CLOSED。原拒绝与保管完整分开。workflow always 保管有限实际剩余文件；不完整ZIP、缺项或超额不视为完整资格。

不需要生产源码覆盖、dc7、V8、Cargo、Rust、DotSlash、Bazel、APT、B3、fix或任何测试。除源码准入的 Git 外，probe不派子任务；没有新样本、拟合或数值候选导入。

## 独立资源和保管

Workflow10分钟；admit CPU30/35秒、alarm30秒、outer40+3秒；observe/collector 各CPU30/35秒、alarm45秒、outer60+3秒；AS512MiB、单文件16MiB。完整 probe 日志各≤2MiB，原件raw+manifest≤16MiB、ZIP≤16MiB；失败时loose目录、原日志和ZIP的上传命名空间再独立核≤48MiB。开始真实空闲≥1GiB。只保存清单，不复制stdlib文件。所有新上限不改变旧ACT preparation预算。

诊断save或fsync失败时保持实际失败，不能覆盖旧诊断、截断清单或降为无证据成功。collector有原件才核原件，不由预期生成缺失字段。上传前容量/普通文件检查失败会阻止过额上传；原日志仍留在原job，不能声称完整artifact已闭合。

## 已有控制回归与后继

诊断已在独立普通文件系统和显式注入门实际36例/678项通过，原ZIP120963B/c76db664…完整113成员。它不证明Hosted环境或旧R1触发路径。这个新probe仍0执行。

取得新真实事实之后，才能按实际消费范围另审额度或非输入分类。本包不预批准follow、skip、扩额，不触发完整ACT重跑。正式下一preparation仍需完整独立环境绑定。

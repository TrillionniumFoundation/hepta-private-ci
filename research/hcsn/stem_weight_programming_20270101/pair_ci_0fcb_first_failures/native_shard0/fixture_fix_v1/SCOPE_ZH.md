# 无效 drain payload 夹具：私有创建

## 范围

本候选基于固定 main `3a17a043393dd6f9612f8a1f7d9f85effc7ec86b`，只修改
codex-rs/hepta-learning-artifacts/src/owner_service_tests.rs 中的一个现有 Unix 测试。
当前前像 blob 是 `56ff31f0e40bbf1579ed267ee422ed819a825b85`；
后像是 `b5283ae585aee12315a78c927b7db67d2cfc89b9`。

失败函数与 0fcb 首轮原件相同；当前文件末尾新增的 live_dataset /
withdrawal_frontier 模块注册全部保留，见 BASE_CONCURRENT.diff。没有以旧文件覆盖当前源。

## 修改依据

原测试通过普通 fs::write 创建不完整 marker，文件权限依赖进程 umask。
生产先验证私有文件元数据，再比较 payload。
因此这个负例需要先满足元数据前提，才能精确检查其期待的 IdentityConflict。

新代码使用标准 OpenOptions 的 write、create_new 和 Unix mode 0600，在创建时便不授予
group / other 位；写完后关闭文件。没有全局 umask 修改，也没有先创建宽权限文件再收紧的窗口。
Unix umask 仍可移除所请求的权限，测试不改变进程全局设置。

已读取共同 test_support 及 artifact_fixture_evidence。前者只有私有目录助手；
后者的私有创建函数专用于环境绑定的子进程证据，不是通用任意文件 writer。
本次采用既有 owner_host 负例中的 create_new + mode 0600 构造方式，
不新建共享 helper、不增加依赖，也不扩大生产 helper 的可见性。

原两处精确 Host(IdentityConflict) 断言、draining / ready 检查及关闭重开流程保持原字节。
生产的私有文件、链接数、摘要、writer fence 和拒绝行为均不改变。

## 证据与下一道门

0fcb 原始日志及有界静态诊断保全在 `b7ad9a40ca78e1c07017ab4cf2747f00828b4e7a`。
日志没有打印实际错误 variant 或 mode；本修正没有将静态条件路径写成实际已观测根因。

本候选只做固定前像及范围检查，未编译、未运行测试、未移动任何 ref。
根代理审阅后，必要的新资格只选择失败的
owner_service::tests::owner_service_invalid_durable_drain_does_not_acknowledge_or_reopen。
不能把旧分片其它通过结果转授为新整分片资格。

原 gzip 的精确大文件登记由根代理单独协调；本候选没有修改 blob allowlist。

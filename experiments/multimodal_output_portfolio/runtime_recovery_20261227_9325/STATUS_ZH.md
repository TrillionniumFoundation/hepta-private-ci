# CPU28 原方法运行环境恢复：已完成的工程证据

本包记录固定七窗口流程的独立运行环境恢复。该版本封存时，实际 CPU28 normal 已启动；N7 G/R/T/S 尚未执行。此包不宣称 CPU28 或 N7 科学结果成功。

## 实际完成

- 39 个原锁定 wheel，合计 289,775,794 字节，全部完整 SHA 命中原 pin。保留第一次 900 秒资产恢复失败及 Torch 64 MiB 前缀；第二次只补剩余 129,144,813 字节，31 个固定 Range 全通过。合计 40 HEAD、82 GET、289,775,794 接收字节；失败历史没有改写。
- 在独立短路径恢复原 CPython 3.12.3、同一可执行文件 SHA、原 39 依赖版本及全部 wheel 字节。离线安装无 resolver、无升级、无新增网络、无模型 import，实际安装和完整比较 40.62512917799904 秒。
- 全部 21,148 个 venv 记录逐项比较：21,048 个逐字相同；100 个路径相关脚本、direct_url、RECORD 和 pyvenv.cfg 差异经明确路径回代及 RECORD 重算后逐项命中原 SHA。所有包代码和 native 二进制逐字相同。旧缺失 venv 路径未修改。
- 新 CPU source manifest 33608dc1bc5cae0536e9ba0129e28f5d71d14f4ce4bb983e63b3dddcbc064bca；原 21 个非接口模块逐字未改。原源清单 9279fbd4994e70a142cbbf3f79d42a672355d1223e0d7f396717ec707cae4825 保留。原失败 job 1a2b89204ea-49c7-52a（子进程未启动、0 forwards）完整保留。
- 旧选择 plan fd694da956c63607a8a129b0a88496b89c0d7338768ceb0b04fbeab894bceac8 与旧 preselection lock 93db30c583ed5b22ea5394308315c2fa9f77d6997e4c65b4ac6992c8bcd6d538 保留；新执行锁明确 selector_has_not_run=false，不伪称重新选择之前的锁。
- 恢复后的零模型 preflight、完整 metadata normal、15 个原资产完整哈希、31 个公开输入文件 staging 均成功。
- 新实际 CPU28 job 1a2b8b0b459-49c7-7e5；once-key ndu-prospective-cpu28-runtime-recovery-93254713-v1。固定 28 forwards、84 named calls、203 captures、86 events、289 frames 的合同未改。实际完成与成本须以之后的完整 normal/两个归档为准。

## 范围

运行接口变化包括独立解释器路径、新 once-key、新输出根与显式 lineage；数值方法、原数据、处理器、pooling、参数、资源上限及目标释放次序没有修改。N7 候选接口源码已 AST 解析，但封存时尚未冻结为实际 N7 执行源，也没有执行 G/R/T/S。候选文件名明确标记 candidate。

本包来源于 ROG/desktop 持久原始证据，不将发生 executor 重启时丢失的本地审查草稿声称为逐字恢复。完整源码 gzip 包通过版本固定分块传回并再次校验；原始科学数据、私有 target 和带签名访问 URL 不在本公开包中。


# 原 H8 失败任务的 adapter 缓存回收

原任务仍为 `ndu-memory-handoff8-282018-colab-qiqian-v1`，adapter job `f9d397e9-2e75-40d4-9149-bc452b195422`。本次只读恢复没有重新提交、执行模型、调用 provider GET 或修改 job ledger。

此前正常 collector 已完整核验 20 件。本目录保存从原 adapter 缓存逐字节读取的另外 5 件：worker 结果、worker 双流、输入 attestation 与资源 attestation。它们全部与原 26 项 manifest 的长度和摘要一致。根端已核对完整缓存记录、原始 Base64 字节、五件原文以及正常输出集合，得到 25 件互异的已核验原产物。

唯一缺失仍是 `H8_SUBMITTED_SOURCE.original.py`，261641 字节，SHA-256 `9fa91223940da9acf15c2b3e7bcd5bdf71a3839717a546be5d3aba55b7567445`。该文件在原缓存中不存在；没有用预持有源码、owner 嵌套内容或其他本地副本填充原缓存。

原科学结果仍为 FAILED：H0 的 admit_handoff 抛出 UnboundLocalError；候选调用开始 1 次、返回 0 次，后续 generation/STOP 未执行。新读取的 worker 原件与此前保留的失败前缀相符。

只读任务 `1a2cff44593-17916-60e` 退出码 0，日志完整持久化。完整 26 项缓存扫描显示 25 exact / 1 absent，原 artifact_cache_failed 事件均指向同一 SOURCE。

SDK.contents.py 是实际安装依赖的完整源码：默认 download 只请求 content=1，遇非 base64 响应就对 content 做字符串编码。这个实现可能损失原文件的字节语义；尚未留存本次失败的真实默认响应，不能把某一种换行或格式机制写成已证实根因。

本次状态是“正常 20 件 + 原 adapter 缓存 5 件的独立核验”，不是正常 collect 成功，也不宣称运行时已释放。后续正常 collector 修复仍须保留原 source、job、account、runner、resource、ownership 与 manifest 检查，并从原远端取回缺失原件。

COMPLETE_RECOVERY_PACKAGE.json、各原件及 ROOT_ACCEPTANCE.json 一并保存。原资源中的主机时钟作为原始证据保留，不作为用户侧日期。

# 原 formatter 收尾

固定 source b0d0a40e65fd3ad8640fbdf51b5cc0b180e2e45b、base b33629dd4317cc12ca359cb4fa611385dc905b7d。ROG job 1a2ca00cb54-13a23-654 使用原 just 1.58.0 执行 just fmt --base，exit 0，7 个物化文件前后相同，补丁为空。原 formatter 对 tools/hcsn 没有分配 owner，因此 stdout 的准确含义是没有需格式化的变化，不是 Ruff/Python 风格检查通过。

原 56 个文件在 original_evidence.zip，ORIGINAL_INDEX.json 保留原命名与逐文件身份；FORMAT.json/stdout/stderr/空补丁是原 ZIP 的逐字节副本。首次工作树准备失败和随后正常物化修正完整保留。没有重跑六项测试，金融核、模型和测试源码均未变。

根独立核 ZIP CRC、56 成员、全部命令原 stdout/stderr、source 前后、原任务终态和空补丁。两次 formatter 的完整 Runtime 原回执及根回读在研究分支提交 16f969c997fe502fc17d749af0fc78d7226970bd 的 integration/two_scoped_fmt_20261230。这里没有将格式化前后的结果重新标为新的训练资格。

# Direct Stem V2 兼容与资格入口

本目录保存经过一次实际资格的显式命令包。正式修复位于上一级的 `source_profiles.py`、`program.py`、`consumer.py` 与 `hia_renewal/native_renewal.py`；upstream 模型/配置保持原字节。

当前模型 schema 为 `hepta.hcsn.direct-orthonormal-programmed-stem.v2`，profile 为 `direct-renewal-stable-gap-3e9df1af-v2`。历史 V1 的已知清单和归档核验不授予当前加载执行许可，不能用相同形状代替来源匹配。

从 `consumer` 调用 `inspect_direct_stem_manifest` 可只核清单，`verify_direct_stem_archive` 核完整归档字节；只有 `load_direct_stem` 执行当前 profile 的模型加载。各函数报告其实际范围。实际导入来源门不清除缓存模块、不接受调用方任意散列作为可信 profile。

完整结果与源映射见 [B01 发布说明](../../../../research/ndu_portfolio_continuation_20261229/natural_inputs/direct_stem_compatibility_v1/README_ZH.md)。唯一实际六次 forward、四次 load、25拒绝门已通过；0 backward/update/native 数值执行。历史 checkpoint 未提供，`historical_payload_qualified=false` 保持。状态续算只属于研究本地绑定，不是 durable owner 权限。

本包的 `qualify.py` 是显式资格入口，不属于自动测试发现。它需要原冻结 source manifest、输出新目录、固定环境及独立监督合同；发布已保存实际 argv 和全部原件，不在 import 或普通加载时自动运行该资格。原协议和清理修订随研究公开包保留。

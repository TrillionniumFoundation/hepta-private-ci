# Newton 确认适配器独立审查

三份执行源与协议范围内没有未关闭的执行源码阻断。19 项有限纯逻辑风险验证全部通过，0 failures / errors / skipped，测试前后源码 SHA 一致。未运行真实模型、校准入口或最终测试。

## 文件身份

| 文件 | Bytes | SHA-256 |
|---|---:|---|
| NEWTON_CONFIRMATION_PROTOCOL.zh-CN.md | 10082 | `85f8c45398b36c67bbd3828ac7b8b0e51fc9e9a844c68e8672613c19d91708b1` |
| confirm_newton_calibration.py | 17578 | `a2d09fd7952ee5818867f0f35101b52c4e5fcc9210b20ed5b050567e274b2125` |
| confirmation_common.py | 21150 | `0ab747e84654ac45f2bb79522ba02ef9cf54a2324ce927c8386550e1b2828642` |
| evaluate_newton_confirmation.py | 36070 | `8863fbd0110b711152bec6b7dbfa9368c1c0dc404a7dac7b61dd6a836810f115` |

## 修复与验证

保留当前未完成校准候选的已消耗 oracle 与截至失败耗时，避免 append 后中断造成重复计数；STARTED 文件及包含目录在 test loader 前 fsync；readout 失败耗时在 finally 中记账；增加旧 D 与新 N 的 batch1/batch16/main 跨臂效应与索引对齐门。目标、网格、候选顺序、校准阈值及预算不变。

19 项验证使用合成数组、模拟观察器与从源码抽取的外层异常处理块；Torch/Transformers/原科学 runtime 导入和 np.load 被显式阻止。原 45ae16… 校准异常块负对照实际复现未完成账本缺失；修复通过 OSError、MemoryError、KeyboardInterrupt、恢复失败和 append 后中断检查。其他检查覆盖预算边界、grid、排序、retention、18 条界、STARTED 顺序、失败计量、parent 重复身份、跨臂对齐及科学 token 总账。

## 冻结与执行范围

最终 source freeze 保持 `42bef774bfcdc8e0f7fb01e65ed63ef4912507fb10139dd15e5ed385973a5467`，运行时 source_check 已通过。负对照 fixture 的原 SHA 已绑定在风险回执中，根代理确认拟发布树包括该 fixture；附加索引见 VERIFICATION_FIXTURE_INDEX.json。

本地环境清理后，common/cal 按已读工具输出逐字恢复并与原 SHA 完全匹配，必要验证在恢复后执行；没有重跑科研。两个源已保存为不可变 Git blob，本代理未改变 refs。根代理另作完整独立源审查。

本报告只确认源码、协议和合成逻辑验证。实际顺序仍须由回执证明：发布并回读冻结源 → 新校准与新选择封存 → 原四臂 → 新两臂。实际安装/恢复、选中候选、最终质量与成本不由本报告推定。

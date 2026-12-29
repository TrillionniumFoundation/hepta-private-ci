# 自然四模态训练结果 JSON 往返修复

固定源 `887c7e8139cacac1f154e58485311b3a47608164` 的 collector 使用 sort_keys=True 保存结果，eval admission 却直接将 panels 传入要求 NAMES 顺序的 selector，导致完整训练结果也被拒绝。

本修复在完整候选集合校验后，按既定 NAMES 重建临时 panels。科学选择、八个候选、同分规则、费用、评分、checkpoint 和 train/eval 分工保持。只修改执行层和 IO 回归，更新 SOURCE_MANIFEST 两份源码身份。

实际回归覆盖三种 JSON 键序、原同分选择、十项非法输入拒绝、不完整结果在 bank 读入前拒绝，以及完整结果通过 runtime_entry.input_view 到一次 bank handoff。3,309,076 字节合成 checkpoint 原字保留。环境重连后从 Git 原件恢复并重验，恢复代码与首次修复 SHA256 一致。完整 JSON 在 results/seal_order_v1。

这是合成 IO 资格，不是自然媒体解码或模型收益结果。后续云端执行须使用新提交和新 SOURCE_MANIFEST 摘要；旧时间与科学结果不自动成为新版本执行证据。旧 Git 提交及原有资格记录保留。

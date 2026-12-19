# PyAV 19.1.0 side-data 源修正

当前源码将 `for s in chosen.side_data` 改为 `for s in chosen.side_data[:]`。固定 PyAV 19.1.0 的容器迭代返回 Type 键，完整位置切片返回按原顺序保留重复 type 的 SideData 对象。原 P4 实际在这里失败，未完成第一个上下文；修正不改变取帧、PTS、RGB、音频采样、损坏规则或旋转处理。

SOURCE_MANIFEST.json 已仅更新这份源码的真实大小/SHA/Git blob，并记录原 manifest 与状态。其余四份源码、输入锁、模型/媒体算法、原输出和资源限制保持原字节。该 manifest 的身份更新是源码闭包维护，不代表运行准入或成功。

此目录旧 CONTRACT_AND_PLAN_ZH.md、RUN_PLAN_CANDIDATE.json、DELIVERY 和各 ROOT_REVIEW/输入记录描述其固定旧版本。原完整源码/manifest 可从 [a355b451 固定目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a355b451d226d24c01d508362ee91f64a92d9437/experiments/multimodal_output_portfolio/control/continuation_20261217/natural_encoder_bank_assembly_v2) 取得，原P4失败原件保留。旧plan的source hash不能用于新闭包，ready_for_launch仍为false。

单媒体诊断只发出一个正常请求，未取得可信终态或输出；随后正常runtime关闭了该原identity的未来派发，历史执行依然unknown。没有重放该请求，没有收到新P16、E64或训练成功结果。完整安装RECORD/实际二进制、完整新P/E原件和原训练admission的两项旧身份仍须依实际结果重新绑定。

静态依据：[官方固定sidedata类型](https://github.com/PyAV-Org/PyAV/blob/v19.1.0/av/sidedata/sidedata.pyi)与[实现](https://github.com/PyAV-Org/PyAV/blob/v19.1.0/av/sidedata/sidedata.nim)。独立源码/API peer已完成；实际媒体验证未完成。

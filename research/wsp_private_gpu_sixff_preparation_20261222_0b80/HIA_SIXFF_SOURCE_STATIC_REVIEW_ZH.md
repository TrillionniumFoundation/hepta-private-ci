# 固定三行六次完整前向：私有 T4 封套静审

本次只读并保存了 `pocket72_cloud_science_preparation_v1` 的六份稿件原字，确切输入 pins 在 `six_ff_cloud_source/REVIEW_INPUT_PINS.json`。主要 SHA：协议 `1293a79d2cf82f04b7923ebf39f8c734cf81dae25ccec04f05173859ff1b2ddd`，入口 `ec9a17670387a774b0a521635a5dfad81825623fe40781c6cc627e1c2d0b8525`，support `9013c92a9f4760f368d844b7dd911130dcbd3a62a3259172c3911f925c5724ed`，science `b6bcdbbe577ac3583a6e3262cc2a82549dd31c4cb5608787b34d9ba79caaa778`。没有 import、包安装、provider、网络下载、GPU 或模型执行。

未发现本轮四个源码文件及 device port diff 的新增执行前阻断。

## 输入和下载链

入口先绑定协议 SHA、FROZEN 状态、固定 event 和正式 GPU private-input attestation；七个私有文件名集合须精确相等，各文件原字 SHA 核完，才从 source ZIP 取已冻结 helper。helper 本身也先核大小、ZIP_STORED 和 SHA 再执行；完整源码/输入 ZIP 进一步核唯一成员、原字、普通文件和路径边界。原 `capture_saved_inputs.py` 的 39942ae2… 冻结身份保持，未发现新增选样或重新分词路径。

公共 base 限同一 repo/revision 和五文件集合，总正文 678,201,614 字节。每对象至多一个公开 GET，标准 TLS、有限 HTTPS redirect、15 秒读取 timeout；读取/尝试/完成计数分开。允许已存在的同 revision 公共 cache，但仍要读回同 SHA，损坏不转下载重试。正文超过各 pin 会拒绝；完整快照身份先成立，随后启用 HF offline 与 Python socket audit，再进入模型加载。此 audit 是 Python 层意外联网门，不是任意 native 代码隔离证明。

## F32 与实际调用范围

唯一 Hepta model.py 差分是独立 T4/CUDA 设备准入替换，未更改 RowLoRA 合成、PROFILE、widening 或网络结构。模型前拒默认 dtype/autocast 改变，加载后核所有浮点参数和 buffer 为实际 CUDA/F32；记录 base 存储 dtype 与训练配置字段，但不据它们宣称 BF16 推理。TF32 和 benchmark 关闭，新框架/设备数值环境有独立回执，不能当原 ROCm 逐字 producer。

六次 host full-model、encoder、scorer、ACT 进入/返回分别计数，原 capture 的同步/observer 仍承担 device 完成条件。没有附加 warmup、optimizer 或新权重候选。既有 capture 的历史 bitmatch 是诊断项；新 epoch 重复性是独立资格项，三行重复检查不构成准确率或收益证据。

## 失败与资源验收

科学入口普通 Exception 写 FAILURE/RESULT 后正常返回，这是明确的“尝试已报告”；上层必须同时核 `science_completed`、`new_epoch_repeat_qualification_passed`、所有冻结调用计数和正式资源/监督回执，不能将 provider succeeded 或 Python exit 0 当科学通过。SystemExit/KeyboardInterrupt 不被普通 Exception 吞掉，仍走已审 GPU resource-return 失败链。

下载/加载/构造的 started 与 returned 分开；失败不从 started 推算完整文件、冻结参数 hash 或 CUDA kernel 成本。writer 对普通/紧急逻辑输出做写前总数门；ZIP 的 2 MiB 是最终写后验收门。紧急输出若使后续 manifest/ZIP 无法完成，事件仍须保持失败及已有原字，不能要求资源成功回执替代缺失科学包。强制终止也可能只保留部分证据，这一限制与草案一致。

新的依赖版本区间仅为根代理批准的 compatibility attempt；缺包、API 不兼容、T4/容量/owner 不符均应原样失败，不安装、不换精度、不换账号或 key 重派。本静审不赋予正式当次 plan/费用/owner 或模型提交权限；该授权仍由根代理按既定完整路由合同决定。

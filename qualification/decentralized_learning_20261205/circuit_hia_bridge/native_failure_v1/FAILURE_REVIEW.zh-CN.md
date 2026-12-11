# HCSN→HIA native bridge V1：依赖身份门槛拒绝

已发布源包 SHA256 `d60b2280b9dd662d883a15ac54b58b7e65eab719d966d82df054a6d7cae50c66`，source seal `150a55c1b6fbe1c1ff9f5c6e52fe94a30ed58fb29d44de9822959d71e94294b7`。根代理确认其先于 native 执行发布于 commit `27a5423b3ba2c579ccb369fe0f4370ef3223e3e8`。

唯一 durable job `1a2495d5a9a-e37d-128a5`，idempotency key `hepta-67ad8f-hcsn-hia-native-bridge-v1`。终态明确 exit 1、无超时、日志完整且已持久化，未自动重试。

实际 source bundle 与 source seal 均匹配。随后对旧 HIA12 build receipt 固定依赖进行 SHA256 复核，在第一个 Neuron rlib 处拒绝。路径为 `/home/qian-qi/hepta-reserved-decision-core-native-5362-v1/target-recovered-v1/debug/deps/libcodex_hepta_neuron-d2d4ff0f40205993.rlib`。

| 身份 | 大小 | SHA256 |
|---|---:|---|
| 原 HIA12 资格固定 rlib | 15,717,190 B | b3dcb7805e4fa0b5a7261f1592cf44ad290cdafc6753925dbadbc40b35fd68eb |
| 本次拒绝后只读 file_info 实测 | 19,946,284 B | 4c606cbd6ec4f8f7b78411b6f218f0af27d92229b7ed1c30a591a94be320bae1 |

新 file_info version 为 `2050:56231295:19946284:1796523149027835840:1796523149028835808`。这证明同一缓存路径的内容发生了变化；本复核不推断修改者、改动原因或新 rlib 的源码身份。

执行收据 `run_v1/RUN_RECEIPT.json` SHA256 `1da9ede24d9aff659d3e8185eb60139ef0bf34484ab8924f9fc6ff8770894b30`，whole wall **0.3253998421 秒**、whole CPU **0.151921262 秒**，单 CPU affinity `[0]`。在编译之前已停止，因此 **0 编译、0 public evaluate、0 HIA native call、0 fit**。退出后的复核也得到相同依赖拒绝。

失败不是量化误差或 ABI 计算不相等的实测结果，因为尚未执行相应代码。它是可重复部署的真实依赖身份 blocker。原 HIA12 已经封存的历史有限资格也不因此自动失效，但不能将那份旧 rlib 的资格继承给同路径的新内容。

保留的远端实际失败 archive `RUN_EVIDENCE.tar.gz`：1,095 B，SHA256 `401e4ac41b5da19f4cafad525d372551ec8299921817f557516262704e581ce2`。本地还保存完整 launch、终态和 process-read 原始工具记录。没有覆盖旧候选、旧 HIA12 原件或共享 target，没有改 pin 后重试。

下一步只能先取得固定旧依赖的可信副本，或找到新依赖的可审核来源并预注册一个独立新版资格。仅将期望 SHA 改成当前 SHA 不足以恢复原资格声明。

# R3 A2：官方 Torch 入口与只读复用合同

本组为尚未执行的新候选。旧 Stage A 曾在 workspace 写成并通过 AST；执行器恢复后该路径实际不存在（f7b23a，exit 1）。A2 独立构造到 ROG，不覆盖旧件、不声称恢复旧源码字节或沿用其资格。
正式采用普通 Colab research-3600s-128m-v1 私有任务路线。public-ml 对私有输入的拒绝不变；不会改档、切割大文件或放宽 RLIMIT_FSIZE。

## 官方来源与完整性

1. 在首次 import torch 前只发一次固定官方 wheel 完整 GET：554,620,639 B，SHA256 3a78ea0a4d6605c1e351b33ab8aabe44ddb815239cec00cc6f85555d26c0a5a5。无 Range、redirect、重试或整 wheel 落盘。
2. 顺序计算全部原字节 SHA，同时仅保留四个已固定压缩 span；完整 SHA 通过后才解压并使用。四普通文件合计 1,477,516 B；最大 RECORD 为 1,308,978 B，小于原 128 MiB 上限。
3. 官方 RECORD 为 12,261 行。仅 RECORD 自身无摘要；其余完整原文件均须符合官方长度与 SHA，不能只核已选 Python 入口。
4. 当前 provider Torch 入口只接受已保留 R2 的 130,557 B/e0a86783… 或官方 130,530 B/bd4a10ff…。已知 provider 差异用于确定可修范围，不作为官方合格字节；实际 import 必须来自新官方入口。
5. 其他任意不匹配直接拒绝，不能改 RECORD、删校验、用观察到的新 hash 追加白名单。所有原 provider 文件保持只读。

## Overlay 与模块解析

新 owned 目录只写官方 __init__.py、METADATA、WHEEL、RECORD；其余为逐文件显式链接到已完整核验的原文件。原路径、stat、SHA 与 overlay 完整成员集合在构造后及关闭时复核。
这不是 pristine install；大 native 文件只是只读复用，不新建、不截断、不复制或分片。新普通输出仍受 128 MiB 限制。
原包树不允许额外源、链接或特殊对象；旧 pyc 忽略的必要条件是独立新空 -X pycache_prefix、-B，且首末缓存仍空。
模块路径与 distribution 元数据均须优先命中新 overlay。旧 dependency_gate.module_identity 继续实际执行，不改为仅版本检查。首次 Torch import 前任何已有 torch.* 都拒绝；不热替换已导入模块。
原 provider RECORD 单独保存原字节；其余证据只在新任务目录，不修改 provider 元数据。同 UID 外部并发恶意改写不由本快照机制排除。

## 仍须完成的 B/C 门

A2 不宣称 CUDA、TorchAudio 或完整第三方加载闭包已合格。B/C 必须核官方依赖/实际 native 库、路径解析、实际 ABI、模型前后新加载文件与完整费用，缺任一门均不能开始 checkpoint 下载。
官方 wheel 验证、其他依赖准备、4 个原 shard 的完整流、4 个固定 text 请求、封存与清理全部在同一个 provider 3,600 秒内；不得把 setup 时间移出总时钟。
R1/R2 的失败、0 forward、真实 release 原件保留。原 metadata UNKNOWN 任务不提交、不改键。新一轮失败保留完整退出/部分接收计数，不自动重试。
本组当前只有 source/AST/字节记录；完整 wheel SHA、12,261 文件复用、模块导入和 ABI 均须具体冻结源码发布并核对后实际执行。

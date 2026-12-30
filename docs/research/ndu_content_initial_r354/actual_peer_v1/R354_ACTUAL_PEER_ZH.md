# R354 真实媒体初态接口：实际原件独立审阅

## 结论与身份

本次唯一原资格运行通过其固定范围，独立保存数据审阅通过 **4,836 项检查**：运输/来源/运行身份 1,373 项，Tensor 与实际菜单 3,463 项。这里的检查数是保存数据的逐项核验数，不是额外科学试验数。审阅者没有导入 Torch/NumPy、调用候选、执行 forward/backward、重求 NDU 根、更新参数或派发 H process。

原任务为 `rog/1a2c4d230bc-49c7-1c480`，key `ndu-observed-content-initial-282018-r354-v1`。Root 提供的 request_digest 是 `222d7edeb1e9286fe8ae90668cf589ea215b672ab2ed70a6e3330803108a3814`；原 START 由 Root 单独保存，本独审不把该通知冒作已重新取得的 START 原文。独审完整保留了实际 STATUS、READ、原双流、file_info 和所有 binary_read 原回应。

H 原终态为 exit 0、succeeded、非 timeout/cancel、完整且持久化，两流未截断且 EOF。stdout 188 B，stderr 0 B。OUTER complete=true、首错 null、cleanup 空，唯一 child rc=0；child 没有另起 session。旧 SOURCE_ONLY 包保持原字，实际结果另立此记录。

| 原件 | 完整身份 |
| --- | --- |
| 科学源码包 | Git `c4bc3dbbb80138ba691ae3f018024cba18ca4dc9`；1,096,354 B；SHA256 `33a49041b726f25b42e65ec32b2a1f8d5db1ff550c2bec3adda9a8d2eb945133` |
| 唯一 owner 包 | Git `b0d959db94229921f0c2f61c1ba891901df4a77d`；695,604 B；SHA256 `7b6d2593605baac20853ab501c1941cc697981abd58eb65be07dd2199e73d683` |
| 原 OUTER | 70,407 B；SHA256 `0047de699595452910e51808e5f32311df6988e815fbfc69943663a5f997543c` |
| 原私有运行归档 | 7,402,904 B；SHA256 `873237e32d8470c3f28d49008bb327afceffe5978a0aed0da5cd1cb7bf8ad9d0` |
| 原 RESULT | 167,810 B；SHA256 `55d615b8f00c0b76730486935f3dbcd8008f4bb56f50267e5839cbb6b390fc8c` |
| 原 TENSORS | 11,610,112 B；SHA256 `0eb5c1e5c8bd8562cfa589de854cb05df514380cd219e68a2b2401be06b8e062` |

## 完整回收和来源接合

运行归档通过 113 个不重叠连续页回收，每页最多 65,536 B，始终绑定同一原路径与版本 `66306:35445301:7402904:1798598441341443103:1798598441341443103`。每页请求、原工具对象、chunk SHA、offset/next/eof 均保留。全包 SHA、单 gzip member/CRC、结束边界、12,216,320 B 解压 tar 和固定 30 个唯一 regular 成员全部核对；成员原字合计 12,181,738 B。没有链接、目录逃逸或额外成员。最终 file_info 与前读完全相同，没有重采集、重跑或改 key。

21 件部署源全文与冻结 owner 的 deploy 内容精确相等；16 件原私有输入和 16 件 staged 副本的 bytes/SHA 全部接到固定声明。运行前后 source、原输入、staged 副本及 runtime config 的九项 decimal metadata 与整文件 SHA 均一致。原输入合计 1,637,120 B，部署源 144,695 B。原 16 输入未重复打进新 tar；原路径、完整身份及前后观察保留，实际使用的输入、输出、参数和梯度出现在私有 Tensor 证据中。

RUNTIME_CONFIG 的对象与冻结 CONFIG 完全一致。其文本使用 owner 明示的 sort_keys/indent 序列化，SHA `cebe78dc…`，因此不将该文本 SHA 与未排序的原 CONFIG SHA `3c13ded0…`混同。SUPPLIED_SOURCE_PACKAGE 则与冻结 H request stdin 全字节一致。

## 逐 Tensor 结果

完整读取 **317 个 Tensor、16 个 Tensor 引用、1,451,264 个保存 words**：315 个 float64 Tensor 和 2 个 int64 Tensor。所有 descriptor 的 shape/dtype/offset/长度/SHA、连续无重叠字节范围与引用目标均核对；全部浮点 words 有限。没有只凭 JSON 的 PASS 字段作接受。

| 模态 | 默认分支与新初态分支全输出 Tensor 对 | 原参数 Tensor/words | 新初态参数 words | 实际反向范围 |
| --- | ---: | ---: | ---: | --- |
| image | 7，全部逐字节相同 | 22 / 68,592 | 3,712 | 1 次原内容 NDU backward |
| speech | 7，全部逐字节相同 | 22 / 285,024 | 8,320 | 1 次原内容 NDU backward |
| text | 6，全部逐字节相同 | 19 / 25,088 | 32,896 | 0；只前向一致性 |
| video | 6，全部逐字节相同 | 22 / 6,656 | 3,264 | 0；只前向一致性 |

26 对比较覆盖实际返回的 reconstruction/logits/predictions、encoded/latent/hidden 与全部返回 state，不只主要输出。85 对原参数 Tensor 和 8 对初始化器参数 Tensor 的运行前后字节完全一致。原模型执行参数均可精确还原为原 f32 值；video 的原 f32 parameter digest 也从保存 words 独立重建到 `a830a48f…`。没有 optimizer update。

四种初始化器的 W/bias 均为零，产生的 16 个 boundary/ready Tensor **全部精确等于 0.5**，与原 HCSN 默认初态匹配；这不是声称状态本身等于零。原默认 None 分支的正文已在冻结源码审阅中证明未变，本次 baseline 是该继任模块中保留的默认分支，不是重新导入另一份旧模块。

## 真实梯度和实际调用

image/speech 各自新增的 weight、bias 梯度均存在、shape 正确、所有值有限且至少一个元素非零。原模型各 18 个 active 参数 Tensor 有有限梯度，末层不被 decoded-content 使用的 4 个 gate/out 参数保持 grad=None。总计 36 个 active 原梯度 Tensor；其他 49 个原参数 grad=None（8 个上述 inactive，加 text/video 41 个）。text/video 的 4 个新初始化器参数 grad 也均为 None。

直接按保存 F64 words 的精确二进制有理数平方求和，原 input encoder、recurrent/MLP body、output decoder 六组范数平方均严格正。下表是该精确保存字节和的 F64 显示值；原 Torch reduction 的最后舍入差另外完整保留，未设置新的科学容差。

| 模态 | input encoder | body | output decoder |
| --- | ---: | ---: | ---: |
| image | 0.0031431565707534135 | 0.0007123616449138262 | 0.0002434430769093022 |
| speech | 0.000001092265453218756 | 0.0000010220261046959165 | 0.0000034743247681847967 |

image/speech 各有一个实际原 NDU forward 与 backward 的 SUCCEEDED trace；每 forward 保留原 80 次二分，合计 160 次原运行迭代。本独审没有重求这些根。保存的 observed leaf 梯度也有限非零。

实际 module hook 为 **8 model entries/returns、4 initializer entries/returns、2 backward attempts/completions**，4 次原模型和 4 次初始化器构造，0 native、0 update，精确符合冻结菜单。video 的两个顶层 forward 内部仍有 2 initialize、6 advance、8 learned decode；不能把“两个顶层调用”说成只有两次神经操作。两次 wrong-kind 拒绝保留在 admission 前缀，尚未进入初态/body。

实际环境记录 Torch 2.9.1+cpu、NumPy 2.3.5、Python 3.12.3，CPU 单 intra/inter-op thread。原 driver 报告科学耗时 0.9415840699948603 s、最大 RSS 274,784 KiB；owner 报告 1.8415205890050856 s。它们只是该固定小运行的原观察，不是硬件基准，也没有兑换为生产 NDU 费用。

## 必须保留的范围限制

1. W=0 时，新初态分支对 raw content 的直接导数为零。非零 W/bias 梯度表明真实内容损失能够训练该分支，**不表明已经学出内容敏感初态**。保存的 raw leaf 梯度还经过原 encoder/body 路径，不能据此把新分支说成已有非零 raw Jacobian。
2. 图像、语音分别用原独立 batch4 的 decoded-content 重建损失进入原 NDU backup。text/video 本次没有 backward、质量比较或训练更新。四个历史请求不是共同语义世界，没有估计共同物理条件 law。
3. 没有新的 heldout、泛化或收益证据，没有生产 adoption；旧 registry/hash 与费用认可未改。本次不是统一进度控制器已经消费真实内容质量的证明。
4. 原 RNG 不变、speech padding 不变是完整保留的运行时断言；本独审没有重新生成它们的 RNG/替代 padding Tensor。失败 backward/IO/清理路径有源码审阅，本次成功运行没有实际注入这些失败。
5. 保存的是能返回的模型/初态参数梯度与选定中间 Tensor，不是可重放的完整 autograd tape，也没有未请求的非叶 cotangent 全量记录。H0、完整输出与语义接受在此分别核验。

## 文件与私有性

`TRANSPORT_AND_IDENTITY_CHECKS.json` 和 `TENSOR_AUDIT_CHECKS.json` 保留全部逐项结果；`TENSOR_INDEX_AUDIT.json` 保留每个 Tensor 的完整身份和有限性/非零计数。两个审计程序、执行 stdout/stderr、原 H 回执、全部分页原件与来源记录一起封存。所有新审计都是本地保存数据计算。

完整原运行 tar、Tensor/RESULT 原件以及含 base64 的 binary_read 回应仅保存到私有本地/Library 档案。普通 Git 审阅包仅含源码、非私有汇总、身份/元数据及哈希，不含 Tensor、媒体、checkpoint bytes 或 binary_read data payload。Library 实际 receipt/ID 另随最终交付，原 START 仍由 Root 合并。

# 当前 event stem 到实际 Rust 消费者的接线结果

本轮闭合了一个明确的接入缺口：当前 Python direct event stem 的真实输出，现在可以在独立 pin 和严格数值边界下，进入仓库原有的 Rust dense projection、SharedFeatureCache、SharedEncoderOwner、两个 CellHead 和 borrowed Stem buffer。ROG 上唯一一次预登记原生资格 **45/45 通过**。这是可复用的研究接入实现；它没有安装到普通产品请求路由，也没有改变生产 owner、BP 或 PFT 的采用权限。[原生输出](native_qualification/stdout.json)、[执行原件](native_qualification/EXECUTION.json)、[接口审查](INTEGRATION_AUDIT_ZH.md)给出直接证据。

## 接入的具体行为

新 [wire.rs](../../../../tools/hcsn/editing_continuation_20261228/native_bridge/rust/wire.rs) 接收原始 Float32 位型以及 checkpoint、源代码、数值 profile、session、generation、cursor 区间和前后状态承诺。调用者必须独立提供预期 frame/spec SHA 与 context；driver 构造器会重新解析并核验原字节。完整的因果输入 identity 包括此前状态、会话和原始输入；输出与最终状态由 frame pin 绑定，不通过改变输出来逃避输入身份冲突。[独立前审](INDEPENDENT_REVIEW.md)核对了这一区分。

[EventStemDriver](../../../../tools/hcsn/editing_continuation_20261228/native_bridge/rust/lib.rs) 实现原仓库的 `SharedEncoderDriver`，不是相似的替代类型。完整 old/new ACT 权重矩阵和偏置经过 Float32→Q24 nearest-even 转换，交给原有 `PinnedQ24ProjectionV1` 做 dense i128 累加、nearest-even 舍入与偏置相加，再写入原有 `SharedFeatureCacheV2`。真实 `SharedEncoderOwnerV1::encode_for_cells` 每次调用 driver 一次，供两个真实 `CellHeadV1` 共享同一 allocation；[consumer.rs](../../../../tools/hcsn/editing_continuation_20261228/native_bridge/rust/consumer.rs) 还实际经过原 `SharedStemQ24BufferV1` borrowed-request 校验。

两个 CellHead 是声明清楚的数值 echo/negate 夹具：value=0、uncertainty=1。它们证明接口与数值接线，不提供学到的行动策略、价值预测或置信度校准。输入不得超出 ±1，hidden/参数不得超出 ±8；拒绝 NaN、Inf、错宽度、错长度、错误独立 pin 和错误调用身份，不做隐式裁剪。[冻结协议](../../../../tools/hcsn/editing_continuation_20261228/native_bridge/PROTOCOL.json)定义了范围。

## 实际执行和保存回放分别是什么

| 资格组成 | 新 body 执行 | hidden 宽度 | 实际原生投影行 | 结果 |
| --- | ---: | ---: | ---: | --- |
| tiny v2 会话：三步 prefix、采用现有 ACT patch、四步 suffix | 7 个事件 | 64 | 旧 head 4 行、新 head 4 行 | 真实状态续用；generation 7→8；原生数值与参考一致 |
| 先前 0.1B v1 原始归档的 hidden、旧/新 ACT 与状态 | 0 | 1024 | 旧 head 4 行、新 head 4 行 | 保存证据原生回放；没有再次执行 0.1B body |

[PRODUCER.json](fixtures/PRODUCER.json) 保存了新 tiny 执行的 ledger 和所有输出。checkpoint load 1 次，forward event attempt 7 次，patch validation 2 次，snapshot write 1 次；head clone 3,640 个标量，model fingerprint 10 次共读取 1,488,480 字节。另有 1 次旧 ACT 的真实 Torch linear，用于新 suffix hidden 的旧 head 对照。前审指出的异常路径漏记问题已在冻结前修复：`finally` 无论成功与否都保存工作计数，无法读取的 ledger 标为未知，不写成零。原有 0.1B 归档先通过原完整 collection verifier，才导出本次回放。

## 正例、负例与数值结果

16 行完整 dense Q24 投影全部与 Python 任意精度整数参考逐元素相等，32 次成功 CellHead 消费分别等于原输出和其相反数。每行都记录 1 次 encode、1 次投影和 1 个 cache entry，共享 allocation 为真；错误 head generation、revoked access 和 stale lease 均按原类型拒绝。另一次错误 native request 在投影与 cache 写入前被拒绝。[全部 45 项检查和 16 行原返回值](native_qualification/stdout.json)均保留。

| 实际 Float32 参考比较 | 最大绝对误差 |
| --- | ---: |
| fresh tiny，旧/新 head 全部行 | 1.1920928955078125e-7 |
| saved 0.1B，旧/新 head 全部行 | 4.172325134277344e-7 |
| 事前固定验收门 | 2e-4 |

这些是给定有限输入的观测误差，不是任意宽度、任意参数下的统一误差定理。正负半 LSB 控制、诚实重算 SHA 的错误 schema/source/profile/session/generation/cursor/state、NaN/Inf/超范围、非法 shape、宽度 1025/513、错误 frame/spec pin 也进入原回执。

数学代理在运行前独立核对数值顺序和身份语义；运行后仅从保存的原始 Float32 位型与 ACTUAL.npz 重新计算全部 16 行，没有导入 Torch、运行模型或启动 Rust。其 [30/30 保存数据核对](SAVED_MATH_REVIEW.json)精确重现上述最大误差。前后 173 项 native source identity 全等，其中 172 项与本地原件相同；另 1 项为明确标记的构建 capsule workspace manifest。[独立审阅](INDEPENDENT_REVIEW.md)没有把这些哈希当作远程可信执行证明。

## 构建、成本与失败完整保留

ROG 实测工具链为 Rust/Cargo 1.100.0、just 1.58.0，见 [原始版本输出](jobs/VERSIONS.stdout.json)。本地没有 Rust formatter；新 Rust 文件已在 ROG 实际 `just fmt`，随后编译并运行。capsule 保留三个原 crate 的 **165 个原始 source/manifest 文件**，只生成一个小型 workspace manifest；不是全生产 workspace CI，也没有改旧 crate 源码或全仓依赖。

| 阶段 | 实测 wall | 结果和时间范围 |
| --- | ---: | --- |
| 新 Rust `just fmt` | 0.148526 s | 成功；原始源码 capsule 未改变 |
| 离线生成 lockfile | 0.094645 s | 成功 |
| 首次 `cargo build --offline --locked` | 0.045749 s | **失败**：本机没有缓存 `block-buffer v0.10.4` |
| 相同 lockfile 的依赖获取与编译 | 56.401496 s | 成功；包括 package cache 等待、下载和编译 |
| 新 tiny producer | 3.419746 s | 从 producer 函数开始；包含证据校验、真实运行、导出和参考计算；不含 Python/Torch import 启动 |
| 唯一 `just test` 原生资格 | 0.135818 s | 包含 just/cargo 启动及资格；未重复计时 |
| 原生资格 wrapper 全范围 | 0.236954 s | 加上前后 source/binary/fixture 核验 |

tiny producer CPU 为 3.370007 s、进程 peak RSS 313,180 KiB；RSS 包括导入后的整个进程。原生资格子进程 user/system CPU 分别 0.045796/0.014302 s、子进程 peak RSS 51,456 KiB。这些不是 Python 与 Rust、BP 与无 BP、或者 HCSN 与 Transformer 的同任务性能比较。producer 的完整进程启动 wall 未单独测量；没有为了补日志再跑一次模型。[失败 build 原件](build_1/BUILD.json)、[成功 build 原件](build_2/BUILD.json)、[执行成本原件](native_qualification/EXECUTION.json)全部保存。

最初一次发现工具因 executable 不是绝对路径而在启动前被拒绝，[原始错误文本](jobs/DISCOVERY_REJECTED.txt)保留。后续使用实际发现的绝对路径。未改变既有主机配置，也未占用正在执行 GPU HAR 套件的 Pocket4。

## 原字节留存与可复核性

[ROG_ORIGINALS.zip](ROG_ORIGINALS.zip) 是本轮自有 ROG 目录中除 build target 和 ZIP 转运容器外的完整原件：**933,776 字节、208 个成员**，SHA256 `d319c2f43e7e26a04a8303a039c80db779485aefc225f4cf1a3b811cc365ca71`。包含真实编译源、lockfile、失败/成功编译 stdout/stderr、20 个输入及来源文件和 native stdout/stderr/执行记录。[逐成员 index](ROG_ORIGINALS.json)与[分页传输记录](ARCHIVE_TRANSFER.json)均保留。31,083,608 字节的 dev 二进制留在 ROG；本仓库保存其 SHA `a933961ee6d5b7ee0d1b48b3400afea11604371735f499f8a354053e47e1994f`，不声称二进制已复制入 Git。

[只读 collection verifier](verify_native_collection.py) 的 [25/25 回执](COLLECTION_VERIFICATION.json)核对了全部 208 成员、13 个已提取原日志镜像、冻结 10 文件、165 原 source、7 新 native 文件、输入 artifact、独立 review 和 173 前后 source pins。旧编辑 seam 的 290 个文件及其 manifest 自身（共 291 路径）仍与旧发布身份相同。未复造旧回执，未把 archive 中的生成 workspace 当成原生产 manifest。

## 对原目标仍然缺什么

这次成功缩小了 producer→native consumer 的工程距离。当前转换源宽上限是 1024，cache/Stem 输出上限 512；SharedEncoder/light CellHead 本身可接收最多 4096 输入，CellHead action 最多 16，不能混为一个统一宽度。更宽的 `.5B/1B` hidden 不能截断后冒称已接通。

普通请求的生产 driver 安装、真实输入 owner 与模型 worker 的 session 管理、受信 current pins、最终授权/撤销、跨进程 crash recovery 和受权模型采用仍需独立完成。本桥没有将研究 `ADOPTED.json` 当成生产 owner 的许可，没有伪造 BP 的 gradient/optimizer receipt，也没有修改既有 PFT boundary handoff。完整 body 仍在 Python；这里没有证明原生 full-body 推理、大模型语义能力、泛化、持续学习保持或训练时间优势。这些边界与前面的实际接线成功同时成立。

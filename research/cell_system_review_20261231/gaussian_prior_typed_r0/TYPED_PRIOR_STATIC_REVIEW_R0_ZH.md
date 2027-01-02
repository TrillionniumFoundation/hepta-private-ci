# Gaussian one-edit typed prior R0 独立静态审阅

## 结论与执行范围

在本次完整读取的七份候选、三份完整父像、四份新增实现／测试及三份接线差异范围内，未发现必须修改的类型、索引或权限语义问题。该结论是源码审阅，不是 Rust 编译通过，也不是 HIA 数值迁移或 owner 采用资格。

冻结胶囊为 171,846 B，SHA256 `b407669a43edadfc8c6ffeb43900599ecff90ab6214552cecabf96cc38209d5c`，Git 对象 `7c2377333f478e62be3000c8146fd11a68a85abc`。三个父像逐字等于 source-pair 候选胶囊 `c314a0e515e33a55421e07892d43f50fa964436f` 中的对应文件；它们尚不能作为 source-pair 实际格式化后的生产父像。正式组合仍须按该原 CI 的末态重新绑定，并保留并发 ACT 的 `lib.rs` 接线。

审阅者只执行了一次独立文本身份检查，实际退出 0：七候选和三父像的长度、SHA256、Git blob、磁盘完整文本及三父来源均匹配；识别六个新增测试名。没有导入或运行候选 Python/Rust，没有 formatter、compiler、Rust test、HIA、native、worker、模型或采用调用。

## 已读的实际接口

完整阅读 `gaussian_prior_migration.rs`、其四个纯字节测试、`cell_journal_gaussian_prior.rs`、两个 journal 结构测试和三个接线差异。另核原 `CellGaussianKernelV1`、完整 checkpoint、source-pair 实现、原 frame codec、journal 的 `require_writable` 和现有 fixture 辅助函数，以及 one-edit HIA 的输入校验和最终发布源码。

类型和可见性方面，`GaussianPairwiseFrameErrorV1` 原定义是 `Clone + Copy + Eq`，支持新增错误枚举的派生；原 kernel 的 `generation()`、`complete_model_digest()` 是固有方法，`model()` 为 crate 内可见。新 journal 子模块使用的原 `require_writable` 来自已导入的 `CellStateOwnerV1`，没有依赖猜测的 owner API。输出构造的所有权均为新有界分配；在建立完整请求后再移动已观察 source，不需要悬垂借用或公开可写字段。仍须由正式 Rust 工具链确认所有编译细节。

## 数值字节边界

输入是精确 21,072 B：64 B 头、旧 1,712 B 模型、新 1,712 B 模型和原 17,584 B frame。长度检查先于固定切片。头中 magic、version、profile 与三个 reserved word 对齐原 `GPEDIT01`；两个模型均先检查长度、固定尺寸头和三个非零标签／规则字段。

旧 frame 的标签必须对应旧模型；任何完整模型变化若仍复用旧标签都会拒绝。动力学区间 `[128,1184)` 保持逐字相同；目标 generation 严格增加，numeric sequence 必须等于 cursor。seed metadata 保持 1 和 1/2。完整模型、完整 frame 与完整输入均单独取摘要，不把 opaque tag 当完整模型认证。

这些检查是结构和绑定检查。新旧 prior 的数值合法性、ratio、pairwise sum、old/new prior_sum 和迁移后 mass 约束仍由独立正式 HIA 门负责。构造器不会计算浮点值，也不会把非零摘要或标签转换成数值证明。

输出是精确 17,648 B，独立 `GPEOUT01` 包住完整 17,584 B 候选 frame。输出头逐项绑定观察 clock、原 generation、目标 generation、cursor、profile 和 publication marker。原 frame codec 先检查所有质量字及 metadata 的有界正常数格式。

输出 frame 的 `[0,32)`、`[64,72)`、`[80,128)`、`[152,160)` 必须和输入原样一致。只允许新模型 tag `[32,64)`、目标 generation `[72,80)`、三个 metadata word `[128,152)` 与全部 mass `[160,17584)` 发生指定变化。这与所读 one-edit HIA 的 copy-then-publish 路径一致：cursor、history、sequence、原 nonce、marker 和 reserved word 不被迁移重置。T64 因而仍是 T64，generation 更新不提供新观测预算。

`decode_transport` 重建请求后比较所有原输入字节。`decode_output` 保管全部回复，而 `verify_request` 比较包含完整输入摘要的私有构造 identity。公共解码器接受的是计算格式，不能证明该回复实际来自正常结束的 HIA/worker；源码和合同均明确这一点，没有产生执行 receipt 或业务 ACK。

## 原 journal 来源与时序

`CellGaussianPriorSourceV1` 的字段私有，只有活的原 journal 方法能构造这个来源对象。先走原 `require_writable`，随后调用已审的完整 File/witness source-pair 路线；新方法不接收调用者替换的 checkpoint。

模型取自原 partition definition 的 kernel；frame 和观察 clock 取自已见证的完整当前 committed checkpoint。还比较完整模型摘要和原 generation。这里使用的是 checkpoint 保留的观察 clock，不是此刻 wall clock、worker exit 时刻或新鲜性许可。current head、current revision/epoch 与历史 commit revision/epoch 仍保存在独立 observed source 中，没有用 revision 减一构造前驱。

对象保存 migration operation ID，但不预留或消费它，也没有 writer、fence、registry setter、单目标 genesis、route CAS 或自动重放。克隆得到过去的观察，不得到持续 currentness。后继正式选择、费用、fence 和目标安装仍须重新核原 owner；这次只读构造没有声称对所有旧 operation ID 完成最终采用时的冲突判定。

## 测试与资格边界

四个纯测试使用保存的 seed、T1、T64 检查完整 transport、独立 clock/generation、标签与动力学、sequence、不可变头区间，以及全部 metadata/mass 字节保管。`shape_only_reply` 明确不重算 prior_sum 或质量，不能作为真实 HIA 输出。这种夹具与解码器的结构职责一致。

两个 journal 测试沿原结构 worker-return fixture 检查 seed 来源、完整模型/frame/clock、原文件 cursor 恢复、journal/witness/snapshot 不变和冷 reopen；并验证 source 推进后旧 operation 拒绝，以及错误身份、标签、动力学、generation 和 pending 拒绝。原 `first_return_fixture` 只重绑已明确声明的 nonce 字段，保持其他原数值字节。测试没有把这种结构夹具称为新 native 来源。

实际成功的非 seed typed-source 捕获尚不在这两个 journal 用例中；本审阅不把其现有 seed 正向用例扩大为所有时点的执行覆盖。现有 source-pair 四例与纯 transport 的 T1/T64 也只按各自边界保留。

固定生产基线 `f9357e12607725ac29e957b7dc683a20b9009025` 的 Neuron `BUILD.bazel` 已只读核实，四个现用 model/seed/T1/T64 fixture 均列在 `compile_data`；本增量没有新依赖或新 fixture 字节。所有六个新增测试仍为 authored、未执行。正式 fmt/fix/Clippy/六例必须在实际末态父源和并发接线合并后另记结果，不继承旧 source-pair、failure49 或 HIA 数值资格。

没有发现本片新增的必须修复项；以上未执行、未证明和未来权威边界应随结果保留。

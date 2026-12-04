# HIA 固定实现正文可达性与实际 CellHead 接口草案

状态：SOURCE/DOCUMENT READ；设计尚未最终冻结。没有生产改动、HIA 执行、Rust/模型/原测试。按 root 最新优先级先转 Q3B 独审，本文保留下一步设计依据。

## 已取得与仍缺失的对象

本次新取得同一 catalog/backend/worker 下的 selfhost guide 33,427 B、support 31,336 B、lowering profile 582 B、original proof evidence 3,224 B；完整 SHA 见 DOCUMENT_IDENTITY_READBACK.json。后两者仍是规则/旧 Core admission 证据，不能当 native execution。support 中固定实现源清单只给相对路径与 SHA，无可用安装根、仓库 URL 或源正文 artifact URI。EXACT_IMPLEMENTATION_BODY_GAPS.json 列出 12 个关键源。根已确认两个本地工作区和已知私有 repo 没有该实现正文；结论是当前观察位置不可得，不是实现不存在。

原 emit 81db 与 Core 文档 ad69 的 UNKNOWN 不变。没有新 emit、替代编译、探测未知 host 路径。

新 selfhost-core-linux-x86_64-v9 是独立 profile：unsigned u8/u32/u64/usize/bool，borrowed readbuf/mutbuf，固定 f0 三 buffer→u32，16 参数上限，直接调用图无非自循环，受限尾自调用与一般循环可不终止。v9 unsigned checked mul/div/rem/neg 不是 signed Q24。checked trap 后先前 stores 仍可见；编译无效/容量错误时不改输出是编译器自己的协议，不是任意程序事务回滚。支持声明明确非完整 HIA 自举、非全输入 compiler correctness、非安全 sandbox、非执行证据。

因此原 direct profile 的 self_hosted=false 和 scalar ABI 不能跨 profile 推为整门语言的结论。反过来，旧三函数、65 scalar 参数、signed row64 也不能 retag 成 v9 的适用程序。LOWERING_PROFILE 明确 fixed slots/registers/source order/control transfers，profitability_passes 空；未证明自动 Cell fusion。

## 已核真实入口

SOURCE_READ_SCOPE.json 绑定固定 113391e5bb2a6e11f70c9f3fd8f470ab622f3acc 的四件全正文。CellHead 相对前次 8456 原件只多四行 partition module 声明/导出，原 evaluate 字节全部相同。

实际单 head caller 是 cell_action_head.rs 中 FrozenCellActionHeadV1::execute：原 request/binding 门→真实 SharedEncoderOwner::encode_for_cells→保存同一次 feature evidence→artifact.head().evaluate(&batch)。批量 caller cell_action_head_batch.rs 只实际 encode 一次，再遍历兼容 heads。旧 frozen spec 的 recipe 是 witnessed sparse activation；不能借该旧绑定取代后续 A/D 的 numerical profile。

## 最小实际接线形状

第一阶段可只把 evaluate 的单行 i128 数值体抽成私有 Rust 函数，仍由原 evaluate 调用；保留 encoder/generation/cell membership/width 顺序。此阶段只是原真实 caller 的机械拆分，不称 HIA 已接通。

未来 native row port 只能借已验证的 SharedFeatureBatchV1 和同一 immutable head 的行 slice，不能提供从冷 JSON/同值 Vec 构造 live batch 的入口。若限定初片为 64 维，则在任何 native 调用之前拒绝不支持形状；旧 generic Rust API 仍支持原 4,096 维，不静默改变既有接受域。

每行用 N=bQ+Σxw，s=trunc0(N/Q)，每次完整精确累加后一次除法。64 维原界直接 i64 前缀可容纳，旧 split kernel 是宽域表达方案，不证明 64 维更快。需 actual signed lowering/refinement 才能接 native；当前 unsigned 小证明 profile 不适用。

重要顺序：每一行返回后立即执行原 i64/±M 检查；失败就停止，不调用后续行。只有已通过的分数进入私有 Vec。全部行通过后才检查 uncertainty 非负、abstain 并生成原 action digest；没有部分 head 发布。多 head 的原 batch 语义保留各 head 独立结果，不改成全组成功才承认所有 head。

未来 immutable code identity 要包含实际 head bytes/digest、row layout/weights/bias、Core/native/backend/target/profile、entry names；一次 head 从同一实际 slot lease 取得所有行的执行版本。代码 slot generation 不能替代 model/source current grant。新 executor 身份/成本放新 attempt profile，不更改旧数学 head digest 以假装 authority。

## 不能省略的未知终态边界

现单/批 owner 只对 Encoder(Driver(Indeterminate)) 维持 dispatch fence。当前 head 是同步纯 Rust，因此这不是现存漏洞。未来 HIA 若出现未知终态，不能映射成普通 Head(ArithmeticOverflow) 再允许重调；需明确 KnownRefusal / Completed / Indeterminate 的执行结果、原 admitted request/immutable code lease/行进度的持久 attempt、冷只读对账与旧 backend quiescence 或隔离。drop/timeout 本身不证明执行已停止。该新异常和外部效果合同必须由真实 host 的原 admission/recovery 路径消费，不能只增无人调用枚举。

当前编译器/slot 服务正文不可得，真实 provider 安装者、锁/epoch、invoke result、release 和恢复语义尚无源码证明，所以不能给出已可用 FFI 构造器或完成生产桥接。须先恢复上述 exact 实现与 actual host caller，再在独立阶段接一次真实 owner；不得从 digest/JSON mint provider。

## 成本与后续验收

最多 action16+value+uncertainty=18 行；现 scalar ABI 可意味着每行一次边界调用，旧 row64 还把权重写成常量，换 head 必须重新生成/绑定实际 Core。原 head_attempts 是逻辑 head 次数，head_products_bound 是保守算术项，非 CPU 或计费。旧 from_bytes 注释明确 load/validation 不在 execute cost；编译、证明、装载、lease、ABI、原后检查、持久化必须另列完整成本。无当前速度结论。

未来 meaningful 原门：前置错 binding/形状时 native 调用为零；负 trunc0 与 ±M 临界/原 uncertainty/abstain/digest；第二行失败后后续零调用；同版本所有行；未知终态保持 fence 并冷只读不重调；真实 batch 共享一次 encoder。保留三个原 cell_head_tests，无新增源/测试/执行。

## 待收尾精度

prior-report/HIA_TYPED_CIRCUIT_CONTRACT_V2.zh-CN.md 目前仅完成 selfhost 分域及两处类型名补正，仍需把 V1 第一段“收齐再验范围”的松散说法收紧为本草案的逐行立即检查再冻结；不得将当前 draft 当最终审核版本。Q12 V2 单段已重建 exact delta，linked-reviews/q12/INDEPENDENT_V2_ADDENDUM.json 接受其实际 execute drive/prediction 澄清，无重跑。

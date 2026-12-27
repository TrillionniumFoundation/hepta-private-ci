# 有界数值 worker：真实类型之后的执行接口候选

这是独立目录中的接口实现，不修改或注册线上 main，也不修改任何已冻结数学源码。固定类型来自 `26eb2d635916be55600fdd1c47cc4d07d24e2805` 的完整 `hepta-types`。根代理已确认到 `0767cb0774c4ef2829f6b432d2f503ae95d9851e` 的相关输入未变；随后见到的 `e97eadd75d6da5222614c97b18b021cb025544c8` 尚无本包独立差分结论，不能称最新 main 或全仓 CI 通过。

## 实际新增的路径

`RuntimeToolIntentV1` → 按 arguments digest 取得完整二进制 invocation → 用原 v1 encoder 逐字段 canonical round trip → 固定注册的 tool/host/profile 准入 → 按 SHA 读取实际参数、embedding、missing、TIAV 原始输入和保留的 G/M → create-only operation 目录保全输入 → 固定 Python 可执行文件与固定 worker → 完整数值原件、typed journal 和原始两流 → 完整输出逐文件 SHA → 真实 `RuntimeReceiptV1`。适配器真正实现 `NativeExecutionAdapter`，不会用同名 stub 替代产品类型。

请求只能指定数据身份和有界资源，不能指定命令、路径、URL、targets 或任意 Python 模块。可执行文件、代码、profile 和 CAS 根由宿主注册配置提供；caller 提供一个 digest 不构成授权。调用者丢弃 Future 不表示实际操作已取消，原 key 必须只读核对；已有目录不会触发重新执行。阻塞磁盘/子进程工作在独立线程，Rust async poll 不执行整个模型。

## 模态及数值 ABI 边界

研究原始输入顺序是 Text/Image/Audio/Video（TIAV），main MP1 的 ModalityV1 与 confirmed outputs 是 Text/Audio/Image/Video（TAIV）。当前接口没有可证明的产品 encoder/codec 语义转换，故 `InputBoundary::UnsupportedMp1Taiv` 在 worker 注册前直接拒绝；不能将位置数组或仅交换 digest 当作模态语义已经等价。Host profile 也必须明确绑定 `research-TIAV-frozen-encoder-F64LE`，逐条原 raw、embedding 和 missing 仍按研究来源准入。

同样，`UnsupportedMainQ24` 在注册前拒绝。main Q24 原整数没有被重新解释或重新贴标为研究 binary64。未来若接 MP1，必须单独实现和验证实际类型、模态排列、codec/encoder 语义及数值转换；这不属于本次接口测试的通过范围。

## 两种明确分开的操作

| 操作 | 本轮允许的验证 | 科学调用 |
| --- | --- | --- |
| `inspect` | 真正启动原件检查 child，读取完整 22 块/F64 words、8 个输入原件、84 个 G/M words；验证回执、两流、完整 ZIP、缺失和篡改拒绝 | 0 NumPy/candidate/native/codec/FD/目标读取 |
| `retained-ndu-vjp` | 本轮仅源码/AST与静审，执行仍需根发布和新实际绑定 | 未来一次 N2 dynamic tree、320 q ticks、一次 native recursive-NDU、一次全22块VJP；8 次 input admit/decode明确计入 |

第二种操作接现有 `natural400_objective_walsh_readout_native.evaluate_independent_inputs` 和 `NativeWalshReadoutScope`，不是抄写数学替代实现。当前 `evaluate_actual` 和 `evaluate_proposal` 原入口仍拒绝，不被绕过。限定 N2、Learned22；原 request descriptor 虽也认识 N1/Actor23，此执行器明确拒绝它们。

22 块共 829263 words。实际 factory 保留请求中的 `legacy_exact` 或 `trainable_mixture`，不调用那个总是选择 trainable 的便利 factory。新生成的真实 owner.identity 必须与请求相同。实际 raw input 解码出来的 missing 必须逐字等于请求；raw/embedding/missing/kernel/fee 全部与宿主准入的 encoder 结果和输入绑定相等，不能只拿一个 encoder_model 字符串为任意数值背书。

## 数学范围和不能识别的结论

第一次接线是保存 G/M 上的完整算子诊断。每个请求只构造一棵 fresh base，将原 `make_extension` 的 STRENGTH=2^-6 系数锚在该 base，一次 recursive cotangents → 一次 attach_leaf_bars → 一次原 adjoint。全部20边、四类状态、head/actor/kernel输入链以及唯一 initial/input pullback 都保全。直接 embedding/missing 与 encoded input 的相加用保存的两次原返回按相同结合顺序核对。

**不同请求分别重新定义局部 anchor，因此不能把这个 API 当成跨请求同一个全局函数的 FD oracle。** 返回的 head/readout bar 是声明的局部连续扩展，不是 argmax、round、codec 或真实硬质量的导数。固定 M 的 external CE 是值诊断，本包不返回它的总 VJP。`qualification_initial_fee` 是固定输入且单独绑定；旧 reference clock/费用常量没有因此变成已标定产品成本。输出没有采纳、训练、资源分配或部署权限。

未来实际 C 结果可作为另一个数据生产者的候选输入，但必须逐项对齐 owner/initial mode、21 paths、G/M 的费用定义、观察信息、normal 成功和原件身份。本包没有自动加载 C、释放新 targets、替换 C 的类型门或伪造旧 tree。若 C 使用 Actor23/其他头或另一 tariff，需要独立的新入口；不能直接把其结果重新标记为 Learned22 的保存 G/M。

## 原件和回执

Rust 先读取并保全真实输入字节，再派发固定 worker。Python 使用已合格的 grouped Store/Reader/Meter/Fraction 原字，保留 actual returned、recorded 与 durable 三个前沿。结束时必须 finish→close→全部 typed readback 收敛；完整 Tree/Objective/cotangents/VJP 在 journal，另有 F64 LE 数值数组包和 offsets/shape/SHA目录，含全部22块梯度、上游条、21节点完整state/readout/head raw/output/bar/actor及 objective 数组。

每个运行保留完整 stdout/stderr、request、profile、body return、source before/after、limits/CPU、actual counts、retention timing、close、typed readback、原件 ZIP 和最终二进制返回目录。Rust 独立读取目录中的全部文件原字；未列名的残留文件或任何 SHA 不符都拒绝 Completed。child exit0但无完整结果、源后验失败、close不一致或预算超界，都不能只凭 exit0 通过。正常宿主作业终态仍是外层独立成功门；本地 `RuntimeReceiptV1` 不是一个虚构的 normal job receipt。

结构完整的未ACK尾帧不成为 durable。失败不覆盖任何此前成功或失败记录，不按新 key 自动重放。不能保全的 I/O 错误返回 error/原 failure prefix，不制造完整成功回执。输出 API 始终 `AuthorityPosture::DENY_ALL`。

## 资源和适用环境

注册的科学 profile 只能沿实际原 Python/NumPy/native ELF和源清单。在原限额内，Python hard CPU 预算减去唯一 native child 的25秒，Python address space减去native128MiB；故科学请求要求CPU≥50秒、内存≥256MiB，绝不把单进程限制称整个进程族限制。实际可用环境还要求原 normal job、nice15、单CPU affinity 和4个线程变量=1；这不是任意产品主机上的隐式兼容承诺。

绝对 deadline、相对 wall limit、总输入512MiB、单 artifact64MiB、输出完整预算和单次原 key 都显式限制。输入检查不产生科学返回。源码已规定 native child 只能启动一次，网络和其他 subprocess 路径拒绝；这是一份固定源执行合同，不声称 Python audit hook 是可防恶意扩展的通用 OS sandbox。外层正常执行器的 cgroup/硬时限仍必需。

单个 science journal 上限仍原3GiB，帧64MiB、组≤32帧/8MiB均未改。新前端不会为了完成而提高原科学资格预算。当前17个接口测试仅运行 inspector和3种明示故障child，不启动新模型、C、native、FD/VJP或旧资格。

## 依赖与接入余项

- `rust/src/{research_contract,runtime_envelope}.rs` 保持已编译原字；新增实际解码/完整原件读取和真实 process adapter。
- `vendor_science/` 是完整 pinned isolated-readout source，数学核心与group记录器原字；其旧9-tree study不被本 worker调用。
- `pinned_main/` 包含完整真实 hepta-types crate和原锁文件；隔离Cargo workspace只编译此类型及新worker。
- HIA current-live manifest 的原件缺口继续保留。这里使用已保存 native finite-law ELF/F64 ABI，没有把它冒充 live HIA 整数执行或全HIA完成。
- 仍需要宿主显式注册工具路由、准备真实不可变CAS/producer admission、发表/绑定新科学入口，以及其唯一实际运行。实际 receipt 可与原 Runtime接线，但本包不改线上router、不移动main/ref。

## V4 返回数组域修订

V3 尚未编译或执行科学时，根审发现：强制 Emit 叶节点合法含 `log_policy=-inf`，通用 finite 打包门会拒绝。原 V3 完整 source ZIP 永久保留；V4 仅为 `log_policy` 定义专门域：原 F64 的 -inf 与同形原 policy 的零位置必须完全一致，NaN/+inf 和不匹配一律拒绝。所有其他数组仍须全部 finite。原 bytes 不改，输出每个数组含域元数据；日志概率额外绑定 paired policy 原字 SHA/长度/shape，不重算 log。七个纯打包域案例包含合法叶、finite、NaN/+inf及双向掩码不配、普通数组负无穷拒绝；不导入或执行模型。

最终 worker stdout 还绑定已持久保存的 RETURN_INDEX 原字 SHA/长度；真实 native receipt 的 stdout digest 因而连接到完整数值目录。Rust 仍独立逐文件读回目录、全部原件 SHA，并要求实际退出和本地归档成功。这个补充不创造新的权限或科学成功。

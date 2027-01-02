# razr HCSN 本地策略与后台执行：018 源码发布

本目录记录 018 候选的实际自有源码、权重、精确字节码修补工具和可复跑 HOST 资格入口。生产版本为 `568766018`。它继续使用本机 HCSN 策略及 HIA 检查接口，默认业务推理提供者是 **Adreno GLES 3.1**。

**目前的权重仍只有 4092 个参数，输入 / 状态 / 动作头维度为 32 / 64 / 28，编辑轮次为 1。** 018 没有训练新的大规模 foundation model，也没有证明通用 RSI、完整 Cell/Neuron 自主学习或任意 App 操作能力。当前公开权重来自已有自有小模型，不能把研究仓库的更新、HOST 检查数量或 NPU 库的存在等同于新的移动端预训练模型。

## 实际状态

| 范围 | 已有证据 | 仍未证明 |
| --- | --- | --- |
| 018 安装 | 原安装流程已成功安装 018 | 安装本身不构成业务通过 |
| 018 后台 Notes | 一次原始任务回执记录 `goal_verified=true`、`tool_workflow_complete=true`，5 次操作、0 物理屏输入、`external_model_used=false`、`cleanup_known=true`；业务 VD、目标任务与 root task 已收回，broker 正常退出，控制 VD 已释放 | 这是一项具体 Notes 任务的历史执行结果，不是所有 App、所有输入或长期并发使用的保证 |
| 018 NPU | 独立显式模式及严格模式兼容 HOST 检查通过；同一 ARM64 JNI 库可从公开 C 源复现 | 本发布未声称普通 App 命名空间的真实 QNN 前向、NPU 业务选择或购物 / 机票成功 |
| 018 JD / Flight | 修复已组合入同一最终 JAR，相关 HOST 回归通过 | 新版本完整真机业务验收尚待单独记录 |
| 主屏并发 | 自有输入只能绑定被拥有的后台 VD；本次 Notes 回执记录 0 物理输入 | 用户同时手动操作主屏时的跨 App、跨旋转稳定性仍需实测 |

Notes 清理阶段的 HOST control 观察中 `runtime_verified` 和 `target_verified` 为 false。它不覆盖原历史成功回执，也不应被写成一次新的顶层 live/currentness 验证通过。本仓库不公开该任务的原始 UI、备忘录内容、账号数据或完整操作回执。

017 的 Notes 曾停在 `SocketTimeoutException`；017 的 Flight 在首 cookie 已成功保存、目标任务可正常回收的情况下，停在 `PROFILE_PHYSICAL_AFTER_LAUNCH` 的 `PROFILE_MONITOR_READ_DEADLINE`。这些失败均保留在原任务证据中。没有将它们归因为“主屏已有任务就一律挡住”，也没有用后续 HOST 成功覆写旧失败。

## 018 的实际变更

### Notes 观测与恢复后的展示

`NotallyPreProofStability` 在调用昂贵的窗口 RPC 前校验当前自有 VD 的几何信息。进入动画中已越出当前 viewport 的窗口提前作为陈旧观测丢弃；正常 inset、IME 缩小窗口和有效旋转场景保留。当前 display、窗口种类、边界与所有权检查继续有效。

原 16 秒 capture 预算和 1 秒 Graph 读取保留量没有放宽。临时 Graph 的关闭责任及原操作所有权保持不变。`GeneralAppRecoveredPresentation` 仅在原恢复结果已确定后更新旧“资源未知”展示，原业务错误仍被保留。

### JD 认证浮层的一次关闭

`GeneralAppHcsnJdQuery` 与 `controller/018/ordinary_hcsn_jd_workflow.py` 增加当前认证浮层的受约束关闭路径。只有原身份、当前观测与唯一可点击关闭节点满足条件时，HCSN 的当前建议才进入原 dispatcher。登录绕过、支付授权和新的动作权限没有被加入。需要登录才能完成的业务仍受原拒绝条件约束。

### Flight 的同事务扫描合并

`BackgroundDisplayBroker` 在首个 public prepare 请求中去掉三处有边界的重复 wrapper 扫描，保留入口完整检查、dispatchGate 中最终完整检查、原两段 owned pre-dispatch 校验，以及最终 ActivityInfo 一致性比较。任何 guard 异常仍中止，实际 launch / input 前后的观察不会跨边界复用。

prepare 的 9500 ms 请求预算、lease 与 MonitorRead 鲜度要求保持不变。`GeneralAppPrepareStageTiming` 为同次请求留下有界阶段耗时，并在首个失败处冻结。这一优化通过 HOST 控制流回归；它不等于手机上 9500 ms 的性能保证。

### 原 RESULT 的正常终态接合

`GeneralAppUnadmittedPermissionRecovery` 只处理尚未 admit 的 permission 分支：把原 broker 的真实 RESULT 送回原严格恢复验证路径。精确工具保留原 `GeneralAppCompletedRecovery` 控制流并加入窄桥接；没有伪造新终态、重放 Start、修改原 deadline 或替换失败回执。

### 显式 NPU retire-and-drain 诊断

018 使用一份双入口 JNI 库。旧 `nativeAllocate` 和严格 abort-signal 路径继续存在；新入口 `nativeAllocateRetireAndDrain` 只能通过 v2 selector 明确选择。selector 绑定原 owner、runtime、配置、实际签名 APK、checkpoint、nonce、TTL、provider、receipt schema 与取消模式。两个模式共用已有的一次性 nonce 账本；模式冲突或已消耗 selector 被拒绝。

新模式在取消后永久退休该实例，等原 QNN 调用真实返回后再清理，迟到输出不能提交为有效状态。**它不保证 deadline 到达时原生调用已经返回，也不伪装成 abort-signal。** 严格模式失败不会自动转为新模式；默认业务仍是 GLES，NPU selector 只允许 probe / shadow，`selected_for_business=false`。

016 的普通 App 严格探测曾观测到 abort 支持、finalize signal 不支持、execute signal 支持，并在 signal capability 门前拒绝；那次没有创建图或完成前向。它提供了显式新模式的动机，不是 018 的 NPU 推理成功证据。

## 源码与构建边界

`source/src` 有 **65 份自有 Java 原稿**，每份都与冻结 018 源清单逐一核对。MainActivity、GeneralAppSession、GeneralAppToolWorkflowOrigins 三份公开副本仅保留原有 EOF 空白规范化，原摘要和公开摘要均写入 [PUBLIC_SOURCE_MANIFEST.json](PUBLIC_SOURCE_MANIFEST.json)。

本任务仍有 **8 个已列明的缺原稿 family，共 64 个继承 class**：

- GeneralAppActionPolicy、GeneralAppFlightResult；
- GeneralAppJdHomeProjection、GeneralAppJdReadOnlyRequest、GeneralAppJdSearchBarNavigation；
- GeneralAppObservation、GeneralAppReadTaskResult、VlmInputDiagnostic。

本目录不能从零编译完整 App。公开增量构建需要合法取得的冻结 017 JAR；它保存所有未声明变更的父类及上述 64 个缺原稿类。没有将反编译结果伪装成 `GeneralAppObservation.java`，也没有声称所有 App 原始源码已恢复。017 已有的观测和首 cookie 修补由父 JAR 保留。

018 的两个精确字节码工具只作用于已固定前像的 `GeneralAppSession$1.class` 与 `GeneralAppCompletedRecovery.class`。源码编译输出按声明的 class delta 逐个选入，不能把整个编译输出目录覆盖到父 JAR。工具会检查前后摘要、非 private 成员 ABI、旧 synthetic accessor 的语义与引用、未声明 class 的字节不变性。

公开构建得到 **2739 个 class、36 个声明 delta、2703 个父 class 字节不变**。额外公开校验确认 113 个旧 accessor 保持，578 个旧 lambda 及其引用零改号且闭合。该 lambda 检查是本次公开构建的附加校验；没有把 017 专用的四处改号断言用于 018。

## 资格结果的口径

完整私有 HOST 冻结记录绑定最终 018 JAR：**1322 项当前检查 + 82 项旧基线对照 = 1404 项**；另列 **98 项运行配置检查**。原 017 的 668 项核心及 22 项对照在最终 018 上已覆盖。已重新执行的 236 项被复用计数，不再重复相加。

这些数量含 Java 断言、字节码检查、selector 案例与合成 callback 格式样本，不是 1404 个真实 Android 业务流程。Flight 的关键方法来自最终 JAR，但 Binder、guard、时钟和 effect 端口是显式 HOST 夹具。完整统计与作用范围见 [ARTIFACTS_018.json](ARTIFACTS_018.json)。

公开入口及结果见 [BUILD_018.md](BUILD_018.md) 和 [PUBLICATION_VALIDATION.json](PUBLICATION_VALIDATION.json)：

| 公开核对 | 范围 |
| --- | --- |
| JAR 重建 | 完整输出与冻结 018 逐字节相同，不是只比较方法名 |
| ARM64 JNI 重建 | 85352 B，8 个导出入口，16 KiB LOAD 对齐，与冻结双模式库逐字节相同；没有加载该库 |
| Java 默认 HOST 回归 | 626 项当前检查、59 项旧 Flight 对照；其中 Flight 60 项使用明确标注的 HOST 端口，其他正常 runtime 组核对实际 JAR class 来源 |
| native HOST 回归 | 101 项严格控制 + 24 项 JNI 生命周期 + 399 项退休/清理，共 524 项；合成 QNN callback，不加载 QNN 运行时 |
| JD Python consumer | 100 项认证路径 + 110 项节点路径；原有测试函数 AST 保持，私有输入以参数提供，不随仓库发布 |

这些公开检查是各自资格的可复跑子集或单独原生断言，不与完整 1404 再相加。私有 JD、terminal 和原 NPU 失败回执夹具不发布。历史 CPU 数值结果及 HIA 生成器仍保留原标识，未把本次未执行的历史测试计为新的 018 通过。

## 主屏并发的具体限制

稳定存在的无关主屏任务并非一律阻止后台准入，但当前 fence 仍要求读取期间的物理状态一致。旋转、尺寸或屏状态变化可触发 `PUBLIC_AUDIT_PHYSICAL_STATE_CHANGED_DURING_READ`；focus、AM、WM、Recents 读取不一致，也可能经 `PublicOwnGroupPhysicalFence.captureCurrentHistory` 与 `InitializationFocusProbe` 拒绝。

“agent 不得向主屏注入输入”已经由自有 VD 绑定来限制；“用户可任意同时改变主屏且后台任务永不中断”尚未被证明。018 没有顺带放宽这些策略，也没有放宽 owned VD、UID、真实 token 或当前观察鲜度。

## 目录入口

- [BUILD_018.md](BUILD_018.md)：公开重建与资格命令、外部依赖和私有夹具边界。
- `source/src/org/trillionnium/hepta/`：HCSN、HIA、策略及 Android 自有源码。
- `source/assets/hcsn/`：自有 4092 参数权重及 NPU artifact 摘要元数据。
- `native/qnn/source/`：自有 C 图、JNI、取消与清理代码；`native/qnn/build_arm64.py` 为参数化重建入口。
- `native/hia/`：已有自有 HIA 程序、JNI 和生成器。
- `tools/018/`：精确变换、class 闭合检查、源码核对与一次性 selector 生成器。
- `qualification/018/`：公开测试源码、合成端口与需要外部私有夹具的测试源码。
- `controller/018/`：与原 API 接合的 JD consumer，不是独立完整手机 controller。

018 之前的复现应 checkout 017 提交 `67fb8de3137f1a30db3263fd12be750036d8225f` 后使用 [BUILD_017.md](BUILD_017.md)。当前树的共享源码已经更新为 018，不能拿旧 017 配方配新源码声称重建 017。

本次 fresh main 读到 `8f76f94205906ce70aeb6d8c558cb5b1524d609b`，与此前 HCSN/Cell 核对的同一提交一致；没有新的相关 tree/blob 变化可并入，也没有把 NDU 更新当作移动模型训练。公开范围只在现有 mobile 分支；SDK 第三方二进制、APK、SO、签名材料、原始 phone UI 和完整私有回执均不进入本次提交。

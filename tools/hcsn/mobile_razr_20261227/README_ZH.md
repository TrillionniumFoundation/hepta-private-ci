# Razr HCSN 本地工具控制器：017 源码快照

本目录保存冻结 Android 候选 **017** 对应的已拥有源码、严格 NPU 接口、HIA 张量边界程序，以及可复核的增量 JAR 构建和 HOST 测试工具。它仍是开发中的手机工具控制系统。

**最新手机验收尚未通过。** 017 的真实 Notes 工作流因 `SocketTimeoutException` 停止，目标未完成；后续确认资源 absence 并恢复控制会话，不构成写入笔记成功。此前的 690 项 HOST 检查通过不能替代这次手机结果。该问题的后续修复必须形成新的隔离候选；本快照不改写 017 的冻结事实。

Flight017 的首次 cookie 捕获及当前 Binder 匹配已有实际证明，目标、根任务和 VD 也正常回收。工作流仍在 PROFILE_PHYSICAL_AFTER_LAUNCH 阶段以 PUBLIC_SCOPE_POLICY_UNAVAILABLE / PROFILE_MONITOR_READ_DEADLINE 停止，尚未进入业务模型或输入；这次失败没有主屏任务冲突证据。读取窗口问题仍待新的隔离候选修复。

本目录不包含手机原始观察、账户数据、完整私有操作回执、机器绑定的部署程序、签名材料或第三方 SDK 二进制。推理权重是已在本分支保存的 16,432 字节 HCSN 文件，没有引入外部大模型或新下载的模型资产。

## 目前的模型和执行能力

当前模型使用 **32 个显式观察特征、64 个状态值、28 个输出头、4,092 个 FP32 参数**，权重 epoch 为 1。中文任务由有限意图解析器转换为结构化字段；HCSN 计算候选动作评分与状态推进；工具执行器再次验证当前窗口、用户、任务、截止时间和权限。模型分数不授予输入权限。

`core/` 中的权重编辑器进行带保护约束的修改，并在 FP32 序列化后重新验证目标误差与保护点误差。这验证的是有限样本上的受约束编辑。017 没有新增通用语义编码器或大规模预训练 checkpoint，也没有完成跨 App 自主学习、完整 RSI foundation 系统或通用购物下单能力。

| 路径 | 017 的实际范围 | 不能据此推出的能力 |
| --- | --- | --- |
| GLES compute | 已有本地 HCSN 数值推理与工具策略接口 | 任意自然语言任务都能成功执行 |
| 严格 QNN/Hexagon 接口 | 保留 016 的 JNI、独立 selector、receipt 校验和取消/清理边界；仅显式诊断选择 | 已选作业务推理后端或普通 App NPU 推理已经验收 |
| HIA | 本地 ARM64 张量形状、有限值、范围和 bias 校验；绑定实际加载代码 | HCSN 权重或整个模型已改写为 HIA，或 HIA 检查授予动作权限 |
| 后台虚拟显示 | 任务、用户、Binder、显示归属的受约束管理及输入路由 | 所有 App 都支持无干扰后台操作 |

在与 017 保持相同严格 NPU 实现的普通 App 探测中，`abort` 与 `execute` 能力可用、`finalize` 能力不可用，因而在 capability gate 停止，尚未执行 graph 或 forward。017 不通过削弱该门来宣称 NPU 成功，也没有接入实验中的 retire-and-drain 模式。

## 016/017 修复内容

本次同步包括 016 的 JD 派发生命周期和 Session 未调用 claim 回收修复，以及 017 的三个变化：

- **Notes preproof 稳定性检查**：在完整观察开始前提供有界、只读的临时 graph 检查，异常路径释放临时资源。原 16 秒工作流窗口、1 秒读取保留量和两次完整稳定观察要求保持不变。HOST 中使用的 225 ms 转换时间是明确的 fixture 假设，不能当成真实手机耗时；最新手机 `SocketTimeoutException` 仍未闭合。
- **原生目标叶任务清理**：只有已核验的 owner、当前 Binder、UID、目标任务和虚拟显示可进入定向 `removeTask`，拒绝物理显示或外来任务。HOST 回归覆盖真实类入口和拒绝路径；本轮 Flight 的正常目标、根任务和 VD 清理已有实机证明，查询业务仍失败。
- **首次 launch cookie 保管**：在原 owner 的同步路径中保存真实 cookie 与 Binder，只补首次 claim 的 cookie 证明；其余当前任务、UID、显示、全局快照与历史排除检查保留。它没有注册新的全局 TaskOrganizer，也不凭同 UID 或历史 JSON 接管任务。

017 相对最终 016 JAR 编译 5 个声明的源文件家族，产生 17 个类文件；另对两个原类执行固定 preimage/output 的 ASM 变换。最终保留原有 2,704 个类，其中 2,701 个字节不变，最终 JAR 共 2,719 个类。严格 NPU、模型、GPU、selector、checkpoint 和已有原生 payload 的字节保持不变。

## 目录与来源

- `source/src/`：54 个已拥有的 Java 源文件，包含 GPU、HIA/NPU 接口、配置、Session、后台任务归属与有限工具工作流。
- `source/assets/hcsn/`：epoch 1 权重。SHA256 为 `cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced`。
- `native/qnn/`：017 使用的严格 JNI 和 graph/control 实现源码及 HOST 测试；QNN SDK 头文件和库由授权环境另外提供。
- `native/hia/`：实际 HIA 张量边界 canonical program、生成器、JNI 包装与链接脚本。它是数值边界校验器。
- `tools/017/`：本次两个精确 ASM 补丁、反向保存校验器、private lambda 闭包校验器及增量 JAR 重建脚本。
- `qualification/017/`：Notes、Session、虚拟显示和严格 NPU 的实际类 HOST 回归；默认公开运行 288 项检查。
- `core/`、`qualification/android/`、`qualification/tests/`：原有数值参考、权重编辑和历史资格源码，保留其自身版本含义。
- `PUBLIC_SOURCE_MANIFEST.json`：公开文件与冻结源字节的逐文件关系；所有公开化变换单独标识。
- `ARTIFACTS_017.json`：不含设备私有内容的最终产物、来源和完整 HOST 资格摘要。
- `BUILD_INPUTS_017.json`、`BUILD_017.md`：精确依赖 digest、构建步骤与可复现范围。

`core/SOURCE.json` 保留数值核与编辑器的上游仓库、固定提交和来源说明。本次没有把其他 HIA 研究分支混入 mobile 分支。

## 验证：各层分别计数

| 验证 | 结果和范围 |
| --- | --- |
| 原完整 017 HOST 资格 | 668 项当前候选检查 + 22 项旧版对照 = **690**；在最终 JAR/APK 上完成 |
| 本目录公开 HOST 子集 | **288 项**，在同一最终 JAR 上运行；属于上述检查的子集，不能再与 690 相加 |
| 历史 JD 原始证据回归 | 原有 34 项包含在 690 中；测试源保留，私有原始 fixture 不上传，默认公开 runner 不运行 |
| CPU 数值资格 | 13 个案例、124 项检查；独立 NumPy 参考与受保护编辑，不执行手机 |
| 字节复现与 ABI | 原 017 重建 JAR/APK 字节一致；公开重建脚本另核对整个 JAR digest、两个 ASM 的反向保存与 lambda 调用闭包 |
| 手机业务验收 | Notes 最新失败为 `SocketTimeoutException`；Flight 停于 monitor 读取截止；业务成功与前台隔离必须以各自真实运行证明 |

运行数值资格需要 Python 3 和 NumPy，输出目录必须尚不存在：

```sh
python3 core/qualify.py --model core/authored_base_v1/weights.bin --output /tmp/hepta-hcsn-cpu-check
```

公开 HOST 回归和增量构建命令见 [BUILD_017.md](BUILD_017.md)。它们不会启动手机、JNI 或 QNN。fixture 中的任务、时钟和 Android 对象用于验证边界，不构成原生 App 任务成功证据。

## 源码完整性与构建限制

这仍是现有应用的源码覆盖层。已审计的缺原始源码清单包含 **8 个类家族、64 个类**：`GeneralAppActionPolicy`、`GeneralAppFlightResult`、`GeneralAppJdHomeProjection`、`GeneralAppJdReadOnlyRequest`、`GeneralAppJdSearchBarNavigation`、`GeneralAppObservation`、`GeneralAppReadTaskResult`、`VlmInputDiagnostic`。017 对其中 63 个类保留 016 原字节，对 `GeneralAppObservation.class` 使用声明的精确变换。

本次 `ProfileOwnedTask.class` 的变化也只提供原类 ASM 变换，没有声称恢复其 Java 原稿。上述清单是已核对的缺源范围，不能用来证明整个应用的源码已经完备。本目录没有伪造 `GeneralAppObservation.java` 或 `ProfileOwnedTask.java`。

增量重建需要授权环境中的最终 016 JAR、固定 Java/Android 编译依赖。完整 APK 构建还需要未随本目录分发的既有 Android 资源、D8/SDK、依赖与原生 payload。因此不能把本目录描述为完整从源码自举的 APK，也不能仅凭 HOST 通过将其标记为 production ready。

## 后台执行与结果核验

目标 App 使用明确的用户和虚拟显示。执行前仍核验当前任务、完整最近任务及归属；主屏上的无关任务可在已证明隔离的情况下并存。同一用户、同一目标 App 的物理屏任务不能被自动拉走或重新挂载。新 cookie/清理修复没有取消这条约束。

每次工具效果都需要新观察与归属证明。笔记保存需要重新打开核验，航班与商品查询需要检查真实结果字段。行政恢复、资源清理、模型 forward 和候选动作输出分别记录，均不能代替业务目标完成。下单付款等有实际外部影响的任务还需要具体授权和明确的提交边界。

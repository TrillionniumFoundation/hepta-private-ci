# Razr 027 本地 HTP 接入源码检查点

本目录保存正在实现的 316-F64 模型 App 内 Hexagon 接入代码。**当前实际安装仍为 026；027 尚未形成可签装 App，也没有新增手机业务通过结果。** 真实 026 签装和 R4 独立数值结果见父提交 [75127b27](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/75127b27cee931fe63ce0f577f62e9dd10eafc42)。

## 已实现的源码范围

- Java：显式 HTP factory、双时钟参数传递、真实 JNI 调用包装、严格的同次调用结果校验，以及原状态 owner 的双时钟传递。
- Native：固定 task/open/event 时限、opaque registry、逐槽调用顺序、跨线程 retire 借用与 owner close，以及调用真实 QNN backend 的实现源。
- 原 State、Result、stepInternal 和 readPhone 块与原 Git 源逐字一致；该比较保留原 F64/StrictMath 数学，不是一次新增数值实验。

R4 runtime/bank 的四份派生接口现已保存，并按原源码哈希和唯一修改位置实际重放核对；完整 App holder/artifact/configuration 接入仍在开发。它们不能直接作为完整已链接 APK 使用。原 R4 源、已安装 026 和 SDK/模型二进制未在这次提交中替换。

## 已执行检查与范围

真实 HOST javac 21 对 JNI 声明、ScopedDenseKernel 和原 DenseKernel 三个源码执行了 -Xlint:all -Werror 编译，并用 javap 读回六个 JNI method descriptors 与 NativeDense 构造签名。包装层、完整 App、ARM JNI、Android 框架尚未编译或执行。本地尝试 --release 8 返回不支持，已单独记录，未将 HOST 21 结果称为 Android/Java8 资格。

原 R4 standalone 的数值成功属于 shell UID。027 必须另行证明实际 App UID 下的库加载、数值、原期限、取消、资源退出，以及完整业务后效。

## 接入约束

保留原 task lifetime、20 秒 open 上限与每轮 1500 ms 观察窗口。最多 64 个候选共享同一原窗口，不能逐候选重置期限。System.nanoTime 的 MONOTONIC 与 elapsedRealtime 的 BOOTTIME 分别传递和核对。尚未取得有效退出结果的原 owner 和模型槽必须继续保留；本 DSO 内的 mutex 本身不等于已经排除了旧 native 路径。

全部手机 UI 验收继续使用明确属于本任务的后台虚拟屏。当前连接中断前的准备会话仍须按原身份核对并释放，900 秒经过本身不是清理证据。没有执行新的 027 手机操作。

源码完整性与恢复范围见 java/SOURCE-RECOVERY.json；检查摘要见 qualification/，未完成事项见 STATUS.json。当前连接状态为手机 connector 不可用、开发工作区 offline；Git 仍可用于保存和审阅源码。

## HOST 生命周期测试入口

`.github/workflows/hepta-razr-htp-host.yml` 为每个固定提交安排四个独立 HOST job：原 C 参数及编辑组件、原手机 stem 精确重现、真实 C/JNI 调用的资源与并发测试，以及真实 Java 包装层的 46 项失败路径测试。前两项使用分别固定的 Python 数值环境；第三项使用显式 synthetic backend 和真实 HOST 内核 UID；第四项使用单独的 Android HOST ports 和只返回失败的 JNI 夹具。所有测试输出保留原始 stdout、stderr 和 RESULT，HOST 结果不授予 Android 或业务资格。

Java 取消测试须在退役控制线程仍被阻塞时，实际观察 owner 停在 `close` 与 `Thread.join`，才允许控制线程返回。Native 测试覆盖并发 retire 借用、清理 pending、相同 owner 重试、晚结果丢弃和 registry 复用。新测试当前待执行；提交测试源码并不表示已通过。

完整任务路径还有独立未闭合项：原 GeneralApp 任务结束后会退出 owner 线程，需要接入原线程留存与 Stop/清理重试。这与包装层允许同 owner 再次 `close` 是不同的资格，尚不能称为 App 集成完成。

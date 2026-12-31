# Razr 027 本地 HTP 接入源码检查点

本目录保存正在实现的 316-F64 模型 App 内 Hexagon 接入代码。**当前实际安装仍为 026；027 尚未形成可签装 App，也没有新增手机业务通过结果。** 真实 026 签装和 R4 独立数值结果见父提交 [75127b27](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/75127b27cee931fe63ce0f577f62e9dd10eafc42)。

## 已实现的源码范围

- Java：显式 HTP factory、双时钟参数传递、真实 JNI 调用包装、严格的同次调用结果校验，以及原状态 owner 的双时钟传递。
- Native：固定 task/open/event 时限、opaque registry、逐槽调用顺序、跨线程 retire 借用与 owner close，以及调用真实 QNN backend 的实现源。
- 原 State、Result、stepInternal 和 readPhone 块与原 Git 源逐字一致；该比较保留原 F64/StrictMath 数学，不是一次新增数值实验。

R4 runtime/bank 的四份派生接口现已保存，并按原源码哈希和唯一修改位置实际重放核对；完整 App holder/artifact/configuration 接入仍在开发。它们不能直接作为完整已链接 APK 使用。原 R4 源、已安装 026 和 SDK/模型二进制未在这次提交中替换。

## 已执行检查与范围

恢复本地执行后，四个真实 Java 核心类与原 DenseKernel、九份原 AOSP JSON 源、显式 Android HOST ports 和只返回失败的 JNI 夹具已实际编译，46 项失败路径测试通过；编译使用 -Xlint:all -Werror，执行使用 -Xcheck:jni。原始 stem 也由精确历史源码与原 exporter 重现，151768 字节结果的 SHA256 为 101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6，运行时身份未被覆盖。固定原 C 参数导出及最新编辑组件通过18项 HOST 测试。原记录、输入快照和输出流已独立核对69项。

Native HOST 的 production JNI、bridge、scope、C 测试与 ASan 版本编译、JNI fixture 链接和六个 export 检查已通过；实际 UID 路径因当前内核 UID1000 且没有 sudo 而拒绝执行。该拒绝仍保留，不能据此宣布原 UID 准入通过。完整 App、ARM JNI、Android 框架尚未编译或执行。早期 --release 8 不支持的失败记录保留，HOST 21 结果不是 Android/Java8 资格。

原 R4 standalone 的数值成功属于 shell UID。027 必须另行证明实际 App UID 下的库加载、数值、原期限、取消、资源退出，以及完整业务后效。

## 接入约束

保留原 task lifetime、20 秒 open 上限与每轮 1500 ms 观察窗口。最多 64 个候选共享同一原窗口，不能逐候选重置期限。System.nanoTime 的 MONOTONIC 与 elapsedRealtime 的 BOOTTIME 分别传递和核对。尚未取得有效退出结果的原 owner 和模型槽必须继续保留；本 DSO 内的 mutex 本身不等于已经排除了旧 native 路径。

全部手机 UI 验收继续使用明确属于本任务的后台虚拟屏。当前连接中断前的准备会话仍须按原身份核对并释放，900 秒经过本身不是清理证据。没有执行新的 027 手机操作。

源码完整性与恢复范围见 java/SOURCE-RECOVERY.json；检查摘要见 qualification/，未完成事项见 STATUS.json。当前手机 connector 仍不可用，开发工作区在本轮实际 HOST 测试后再次离线；已完成源码及原结果已保存到 Git。

## HOST 生命周期测试入口

`.github/workflows/hepta-razr-htp-host.yml` 为每个固定提交安排五个独立 HOST job：原 C 参数及编辑组件、原手机 stem 精确重现、真实 C/JNI 调用的资源与并发测试，真实 Java 包装层的 46 项失败路径测试，以及新 scoped parameter writer 的29项编译与变更范围测试。前两项使用分别固定的 Python 数值环境；第三项使用显式 synthetic backend 和真实 HOST 内核 UID；第四项使用单独的 Android HOST ports 和只返回失败的 JNI 夹具。所有测试输出保留原始 stdout、stderr 和 RESULT，HOST 结果不授予 Android 或业务资格。

Java 取消测试须在退役控制线程仍被阻塞时，实际观察 owner 停在 `close` 与 `Thread.join`，才允许控制线程返回。Native 测试覆盖并发 retire 借用、清理 pending、相同 owner 重试、晚结果丢弃和 registry 复用。Java46项已在本地真实执行通过；GitHub四项job目前仍为queued且没有已执行步骤。Native真实UID执行及完整原owner留存另外记录，不将本地结果写成GitHub CI已通过。

完整任务路径还有独立未闭合项：原 GeneralApp 任务结束后会退出 owner 线程，需要接入原线程留存与 Stop/清理重试。这与包装层允许同 owner 再次 `close` 是不同的资格，尚不能称为 App 集成完成。

## 实际 native HOST 与参数写入资格

普通C和ASan/UBSan运行各完成1028项检查、253条结果记录，真实-Xcheck:jni执行165项断言、37条结果记录，所有测试backend最终计数为0。此轮采用显式HOST getuid/geteuid夹具，内核UID/EUID仍为1000；原真实UID路径拒绝与原LSan在ptrace环境下失败均保留。Android准入、实际内核UID资格与LSan继续未通过。工作线程、时钟、C registry和JNI调用本身均为真实HOST执行。

新参数写入器已通过29项实际检查，使用原编辑器的单目标stdlib合成样例和真实GCC。每次先重现原158188字节绑定，再编译候选并比较全部字节。只允许slot10行21/22/23中排除列68/69的系数变化，207个许可位置已做F32位往返；slot0..9、36个F64、bias与receipt列保持保护。候选具有新的源码身份，旧bank不可复用；没有创建QNN图、Android RuntimeGeneration或采纳新权重。

历史生成器缺项仍作为来源事实保留，新实现有自己的明确身份。真实任务数据、独立held-out收益、原子采用与回滚、跨应用能力和foundation/RSI闭环仍需后续完成。已清理该子任务37个重复C/编译产物，逻辑字节24834875，原源码和结果保留。

Native最终manifest逐条区分Git中已保存原件与仅计算了对象名的本地日志。最终三份大stdout仍在离线工作区，待恢复后导出；没有从摘要重建原日志，也没有声称root对这些完整日志的追加独立核验已经完成。

# Android JNI builder r3 独立源码审阅

## 结论

固定 r3 builder 的两项已发现源码问题均已修复。对该修订与已读构建路径，未发现新的确定性编译阻塞；可以继续使用真实、已核验的 SDK 输入执行构建。

这份报告是独立源码审阅。审阅者没有执行 SDK、javac、clang、linker、readelf、nm、原 HOST 套件或手机操作，也没有修改 builder 或 Git ref。实际 Android SDK 构建仍未执行，不能据本报告宣称 JNI 已产生或 App/NPU 已合格。

## 固定源码

| 项目 | 身份 |
|---|---|
| 审阅开始版本 | Git blob `2ef73281f44705e6a089fef5eb15c1044abc5c3c` |
| 开始版本大小 / SHA256 | 36,463 B / `d00e7fc4e46431a075ad670b8da79356877ecf681de8dfbdb2f61a8ea267dd9a` |
| 修订后最终审阅版本 | Git blob `ff2a79b36f66ad92369c70371e16485157147569` |
| 最终大小 / SHA256 | 37,407 B / `5fb37e4169583811667c1f73d227728e8fd4318b829edbfbd3ba1caa1897938d` |
| 作者最终 manifest | Git blob `33f8e179652b2d2a9e244d09ce61fb5f4594e13a`，10,523 B / `9f6f3a0edf00911e58b4e4055bf505ef8b5551d63b2bc315935638bcb8001f0b` |

同时全文核对了真实 JNI 实现 `e90d889b2eb86af4c00cf3849eb9fb34733b98da`（6,891 B / `38824c979e5fc1f6260ab3b58e3d16e63502da102dabaa968a7d80b6594cd7f2`）、原 Java 声明 `1b7b13fd276fbd7daf4c129c4a1de86439c84b5e`（1,619 B / `73fd24cd9ae921e920416b02bcc7d7309cf125dfad5945f740b10d88cece5ec4`）以及历史 018 SDK 输入 manifest `1b4b567a764b750344ae93598736f7be1e14967a`（5,803 B / `70d8f564625a38b1700fc259389e46ff98a058df99679f2d41b20c04b3c44e50`）。

## 已发现并闭合的两项问题

### 原 runtime 与历史 manifest 目录的输出保护

旧版 `capture` 把八个 runtime 文件的实际 resolved parent 和历史 manifest parent 纳入保护，`build` 却遗漏这两类目录。只要输出目录尚不存在，位于原 runtime 目录内的新输出即可通过旧 build guard，导致写入原输入目录树。这是可直接从固定源码确认的范围缺口。

r3 新增 `build_protected_roots`，补齐全部 runtime resolved parent 与历史 manifest resolved parent，并在创建 BuildRun 前传给 `separate_output`。该问题已在固定新源码中闭合。

### 执行源码身份取得过晚

旧版在完整 SDK descriptor 扫描和源码 preflight 后，才读取并 snapshot 自身 `__file__`。若脚本在这段期间被改写，记录可能对应后来的文件文本，不能准确表示原执行输入。

r3 的 `build` 首句先调用 `recipe_entry_snapshot` 保留源码原字节及身份；后续 `retained_snapshot` 在任何编译进程启动前核对原文件未变，并将最初字节写入 recipe snapshot。既有 `run.unchanged` 在成功结束前再次核验。该问题已在固定新源码中闭合。

完整 v2→v3 源码差异仅六组，与上述修订一致；差异内容保存在 JSON 中。

## 已审构建路径

- 先独立核验历史 clang、lld、API21 CRT、真实 JNI 头与 QNN 头的已知身份，再记录本次完整 SDK 树的新观察；不把本次 inventory 说成历史完整 inventory。
- 真实 Java 源通过 javac 生成 JNI 头，并以 javap 核对六个 native descriptor 和 NativeDense 构造 descriptor。
- 固定 `htpa_jni.c` 确实 include javac 生成的头，C 实现原型会与真实头共同参与编译。
- 生产构建列表为 11 个 translation units，不包含 HOST fixture/backend；原参数与 `936d…` head 身份仍强制固定。
- 各 C 编译的 `-MD` depfile 被读取；解析后的实际依赖只能来自 staged source/header 或声明的 SDK 树。链接后再次检查 staged 文件、完整 descriptor 和原源身份。
- 新 JNI 的 ELF64、AArch64、shared-object 类型、SONAME、无 PT_INTERP、16 KiB LOAD 对齐、无 W+X、RELRO/NOW、非执行栈、动态表边界和允许的直接依赖均有检查；动态 exports 必须精确为六个 JNI 入口。
- 新 JNI 的 16 KiB 检查不会扩展成所有原 vendor 库的资格。
- 成功 native build 仍记录 QNN/手机执行为 false、完整 Android App 编译为 false、App UID admission 和集成资格为 false。没有隐式部署或新权重采用路径。

## 原作者的真实 HOST 记录

已独立完整读取并核对以下原始记录的大小和 SHA256：

| 原记录 | Git blob | 大小 / SHA256 |
|---|---|---|
| RESULT.json | `520bbf89b1b98fd7266b9afb841928fbd998ab73` | 3,996 B / `388bbf79d0e53601f434c1823773326ff93fd00f14eb6d7dc0ab90981f99b843` |
| stderr | `67f73578d311e9c46f92e462a3daf338be87e9bd` | 4,710 B / `76e54967e9392d59a7e91af25cc1be96658f51a009a3055ba3a59fbe6a9f49c6` |
| EXECUTION.json | `d291e0481b5185a6fc9938f1ee0485baa592ee71` | 1,726 B / `17c5bec580e63f5e73a6752921c127a490d89d7a3ec8c7189ab0d2d352bbcb45` |

记录明确绑定最终 builder `ff2a79…`，43 项通过、0 failures/errors、原输入未改，compiler_processes_started=0，actual_sdk_loaded=false，actual_android_build=false。stderr 包含此次新增的 runtime-parent、historical-parent、扫描期间 recipe 改写、保留初始 recipe 字节四项回归。审阅者只读这些已执行原记录，没有重跑；旧 39 项结果没有被重标为新源码资格。

## 剩余实际构建条件

下一步仍须提供并核验真实完整 SDK descriptor、实际调用原 Android 工具链、取得新 JNI/ELF/依赖/原始命令输出，随后完成独立的实际 App 构建与手机验收。当前报告不替代这些动作，也不改变原任务和观测时限。HOST 可执行程序所依赖的全部系统库/模块并未宣称完全封闭，descriptor 已明确保留该限制。

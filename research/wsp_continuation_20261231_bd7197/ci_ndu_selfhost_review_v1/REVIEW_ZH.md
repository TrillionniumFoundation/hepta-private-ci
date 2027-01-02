# NDU CI 默认 selfhost 路由修复独立审查

## 结论和范围

**源码审查通过，未发现阻断。** 绑定 PrivateCI 三叶树 `57b9939ad9720096fe6e625e2f3f1248ac8d4bf7`、完整差异 `4efc9b4119131eeb8f82c7663284a2af831251e9`，基础提交 `a5078eea979cd1de7a67044d495a855c4f8968af`。

逐字读取了新工作流、新保管模块和全部测试源码，并检查原构建器、锁文件、allocator/Cargo admission、GNU 后处理、固定 Hepta native child 的相关原源码。本次没有运行测试、Python 目标导入、编译器、Cargo、SDK、VM、native、模型或 H 进程，没有更新 ref。通过表示源码可进入 Root 控制的真实 CI，不代表实际 CI 已成功。

## 默认构建路线与原拒绝

固定 `hia/build.py` 没有 `--native-selfhost` 参数。未给 seed-only 及 selected-source/archive/ELF/layout/receipt 参数时，默认就是 native-selfhost。锁定 gaussian_pairwise_frame allocator profile 要求 borrowed-buffers-u32-v1，并在创建输出前拒绝 seed-only 或 selected 路由。

旧工作流先准备 selected-source，再把 producer/layout/archive/naming/shared 参数传给构建器，与原 profile 门冲突。新工作流调用默认分支，不改 selector、profile、构建器、Cargo admission 或 native 算法，也不以 captured 报告覆盖拒绝。

默认构建仍是明示的 Python-assisted B0 seed，随后通过固定 native observer 执行 B1/B2/B3，三个输出 SHA 相等且必须等于锁定 bootstrap SHA；使用 B3 编译各组件，再用原 GNU objcopy/ar/ld 后处理。锁定 Hepta commit 为 `dc7c2d68440cc030426054e19665b6f20a85290a`。B0 的 Python 边界及 GNU 边界保留，不能称整个工具链都已 selfhost。

## CPU、库与 owner 门

固定 native child 的 CPU 10/10 秒、AS 256 MiB、stack 8 MiB、FSIZE 16 MiB、NOFILE 32、core 0 和 dumpable=false 均未改。父调用仍有 20 秒超时，使用隔离、无 site 的 child；GNU 子进程仍受原 60 秒限制。工作流 20 分钟上限和工具设置逐字相同。这些是各自作用域的限额，不能扩张为整个 Cargo/host 工作流具有全局 1 CPU 限制。

原构建器继续校验 ELF、目标模块、f0 重命名后 .text 相等、owned 模块仅 calloc/free 导入、重定位身份、archive 成员原字及原链接安全选项。Cargo owner 继续核 target、feature、库路径、source/build/profile hash、B1/B2/B3、canonical receipt，再 staging 核过的字节。相关门没有被补丁修改。

## 新 custody 的能力边界

helper 校验已有 route、固定点链、锁文件、组件原源、compiler input、编译 receipt、对象与库原字、canonical receipt。它拒绝 native 树内 symlink，输出目录独立且 create-only；三个报告通过原 put 写入并 fsync，源文件和 native inventory 前后复核。它只启动两条 Git 元数据读取，不编译或执行被保管算法。

报告明确：status=captured，selected_source_cli_used=false，native_source_preparation_qualified=false，native_algorithms_executed_by_custody=0，behavioral_qualification_transferred=false，whole_native_delivery_qualified=false。

这仅是已保存字节和 producer receipt 的交叉核对，不能独立证明编译器正确性、ELF 已执行、敌对构建者真实性或整个交付资格。平台源身份不等于重跑全部 FD/platform 行为检查；原 build/Cargo 仍须执行。普通 hash 前后快照也不是并发敌对文件系统的原子防护。报告没有复制完整 binaries，artifact 必须保留原 native 树。

## 真正执行门和失败传播

从“绑定实际源与编译器身份”到真实 typed transport 的整个工作流段落与旧版逐字相同，保留：

- 当前源与 HEAD 身份、精确 native dependency feature closure；
- release/locked Rust 协议测试、Cargo release 构建、实际 executable identity；
- typed request/response 摘要；
- advisory abstain、DENY_ALL、safety_certificate=false、whole_ndu_owner_rewritten=false；
- 原源与 native 产物的 after hash、最终 worktree clean。

新增 build/custody shell 使用 set -euo pipefail；tee 不吞失败，两项都成功后才发布 native library 环境变量。没有新增 continue-on-error、skip、seed fallback 或报告覆盖真实执行结果。

always-upload 继续保存完整 native 原件、custody 和日志/JSON，只去掉已不使用的 selected-source preparation 目录。上传成功和 captured 不能替代真实 step/job conclusion。

## 机械差异及固定测试范围

V8 纯文本应用统一 diff 后，新工作流两 hunk（新增 20 行、删除 32 行）、custody 新增 234 行、测试新增 224 行均与固定新 blob 全字节一致。原工具设置、执行门、cleanliness 和 workflow 上限都相同。

12 个 test 方法全文已读，覆盖合法 metadata 保持资格 false，四种不兼容 route，B2/B3、canonical receipt、compiler input、模块清单、helper 身份、inventory 后变更、symlink、create-only/Git-only 和 JSON 重复键。没有运行任何测试。合成伪 ELF 只供 metadata 分支使用，未执行；其 metadata 通过不能绕过未修改的真实 ELF/Cargo 检查。

## 发布口径

可以称“默认 selfhost 路由与锁定 allocator profile 一致，保管及后续执行门保留，源码独审通过”。实际 CI 成功必须等待权威 workflow 和 step 终态，不得由报告或 artifact 存在提前填 native 行为或生产采用资格。

精确源身份见 SOURCE_INDEX.json；机器可读结论与限制见 INDEPENDENT_SOURCE_REVIEW.json。本包附原三叶补丁及完整 diff，作者源码不变。

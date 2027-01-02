# PR8903 / R39 最小合并整合独审

## 结论与固定基线

本补充通过限定的源码整合审查及 18 个真实本地元数据测试。它不是原生编译、完整 CI 或科学运行资格。固定 PR head 为 `a5078eea979cd1de7a67044d495a855c4f8968af`，merge base 为 `8065b452c18e6ae08a15252757164abd695996c0`，最终 main 基线为 `5ff9d72a20db53c7d804d389ab172c98e8522f5e`。初读 main `7815e172…` 后的一个提交仅新增三件 copy_catalog 文件，所审路径未变。

Root 先前取得的 mergeable=false 是历史观察。本次 GitHub PR 查询返回 null/unknown；这里不把它改写成已复现的失败，也未发起远端 merge。使用浅树逐层身份比较，未把 API 限制为 300 件的 compare 列表冒充完整目录。对真正双改的文本及 Root 待并九件分别取原字，再执行 git merge-file；没有运行整仓构建。

## 两个必须解决的整合问题

### 当前状态文档

原 head 与 main 的实际共同双改叶仅为 Rust 文件，文本可自动合并。但是 Root 待并 R39 的 CURRENT_CELL_SYSTEM_STATUS_ZH.md 基于旧 79,606 字节正文；main 已改成 29,776 字节新正文。该待并版本的三方 merge-file 返回 2，保留两个冲突区。将旧正文整体覆盖 main 会丢失上游成果。

候选严格使用 main 正文，只把一个仍存的 href 从退役路线图改到 CELL_RSI_SOURCE_AUDIT_ZH.md。其余字节不动，结果 29,762 字节。MAIN_STATUS_SINGLE_HREF.patch 是这一项的短差分；完整 MERGE_RESOLUTION_FROM_R39.patch 同时保留从 Root 旧待并稿到新稿的完整差分。新增审计索引只把“更新三处链接”改为“更新对退役原文的现行链接”，避免上游重写后继续声明过期数量。

CELL_FRAMEWORK_SOURCE_AUDIT_20270101_ZH.md 在 main 与 base 相同，Root 的单链接修订可干净保留。待删除路线图的 main/base 原 blob 均为 e093d66d3f93c4b463dbcaa075f3e8022b1f4f71；历史原文和已有审计 ledger 不改。

### NDU 原生保管的显式模块范围

main 的 build.py、owned_allocator_backend.py、toolchain lock 及 Rust owned object 已明确支持 gaussian_pairwise_frame 与 gaussian_pairwise_forecast 两个 owned module。旧 R39 custody helper 的 name==MODULE 仅识别 frame，合入 main 后会拒绝真实 forecast allocator_profile。

新 helper 仅加入上述二元显式集合。锁定 ABI 与保存行的 entry_profile 都逐模块检查，allocator_profile 精确匹配，owned receipt 仍按原 canonical 规则逐件验收；其余模块声明 owned profile 仍拒绝。没有泛化 profile、跳过 ABI、放松 receipt 或修改 CPU/库/owner 门。原 frame-only lock 仍可通过。原 helper 的 captured / qualification=false 语义保持，字节保管不代表执行通过。

workflow 保留原三叶修复的 B0→B1/B2/B3 默认 fixed-point 路线及 GNU profile；没有加入不存在的 native-selfhost flag。本地新增测试不运行该路线。

## 可以直接保留的合并内容

hia/cargo_owned_object.rs 的真实三方文本合并 exit 0：head 的三处数组排版与 main 的 frame/forecast 精确断言都保留。合并结果 8,365 字节，SHA256 b7a1826b10b4e2f24261093171571534eebf3b0dc94421a0da04ee35e9c61638。

main 的 scripts 子树与旧 base 相同；Root 的 scanner、测试与 postmerge review 不存在上游双改。main 正常新增的 temporal_secant_hia_q61_r1/proof/check_finite_edit.py 为 5,399 字节，SHA256 8b32aa79202f2ff8e7f4edb19be7afb64fbab460df2f06d91bee2d63d8025373，与 Root review JSON 的对应条目完全相同。应通过真实合并保留此文件与 review 条目，不删除审核要求来让旧 head 单独通过。

head 新增的两棵 wsp 研究目录在 main 不存在；其余 main 子树均应保留。候选四叶树 3ed5c0da6ff7e68eb040b663200a5011a3865c96 只是 overlay，不是整仓替代树。

## 真实验证与边界

执行前冻结八件源码/协议树 1456dd1ffd8f018818c717ddb329638d39166e5b，SOURCE_FREEZE SHA256 aad336479aceb642daf551f14fb6375d31590f9fcd9efbdb9f7a03ce0dedfa29。独立进程只执行 stdlib 合成元数据单元测试，20 秒直接退出闹钟、CPU 10/11 秒、AS 256 MiB；外部会话 46065 真正 exit 0。

原 12 个测试方法保留，新增 6 个方法覆盖 frame-only 兼容、forecast 锁定 ABI、保存行 ABI、缺失/改变 profile、改变 owned receipt、非 owned 模块冒领 profile。18/18 通过，源码前后身份相同，审计拒绝尝试为空。工具原对象、完整合并输出及结果均在 actual_once/。没有重跑已有 71 个 Codespell 业务测试。

驱动 wall 前缀 0.7409701690048678 秒，进程 CPU 自进程起点 0.90047466 秒；起点不同，不相加。compiler/native/SDK/H/science 均为 0。此前 a507 的源审 PASS 原件仍只对应原树，不追认覆盖新 main。

Root 仍须在真实两父合并和实际候选上运行完整 Codespell、文档、格式与 NDU gates；本审未完成整仓引用扫描，也未运行 compiler/Cargo。若 main 再改这些路径，应只重查相应增量。没有修改远端 refs、Root worktree 或原冻结证据。

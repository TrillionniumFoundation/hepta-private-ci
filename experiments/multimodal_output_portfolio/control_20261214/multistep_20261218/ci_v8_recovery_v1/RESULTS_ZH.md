# PR8612 V8配置修复与完整失败原件

观察时间：2026-12-18 15:12:40 UTC。修复分支head为4b00c2af8f447ab64fce3487423c1ed8b394901a；研究证据另保存在当前研究分支。

## 1. 已观察失败

旧head4036f0d5180eaf57884d40eee1400f433275f3e4的GitHub job155110862608（run50279809448）实际完成20,884项运行测试，20,883通过、1失败，另69跳过。sole failure是codex-v8-poc的sandbox_feature_matches_linked_v8：真实链接V8返回true，包装crate cfg!(feature="sandbox")为false，两次尝试相同。命令exit100、wall3814.583451251秒，不是此前3600秒外层终止的重复事件。

CI resolver在该生产合同下取得ptrcomp_sandbox_release archive和binding；PoC本身没有默认sandbox。另一个包统一启用v8依赖feature也不会把PoC自身cfg自动设为true。canary刻意分别测试sandbox与非sandbox原件，因此不能把PoC默认特征整体改变或删除原断言。

## 2. 实际修复

scripts/hepta_ci_dependencies.py只在实际shard的selected packages包含codex-v8-poc时，为test与clippy添加--features codex-v8-poc/sandbox。clippy特征位于--之前。fmt、plan、空shard以及不包含PoC的shard保持原行为；full-workspace仍在index0完整执行一次。blocking scope调用新增四项行为回归。此次修复同时合入main430f7da7的一件不重叠生命周期测试文件中的四行断言，未覆盖其他分支的工作。

本地76项scope/dependency/selection测试在6.101秒通过，既有6项V8环境测试在0.114秒通过，just fmt退出0。当前执行环境未发现Cargo；没有声称本地完成真实V8重新链接。新的必需CI仍需给出实际结果。初次读取新head仅6项queued，PR保持auto-merge，但尚未合并。独立静态设计审阅见PEER_REVIEW_ZH.md。

resolver允许from-source或完整显式artifact override。本文修复限定当前生产CI合同；若未来允许非sandbox自定义pair，须明确选择对应feature，不能靠弱化断言处理。

## 3. 完整原件而非摘录

通过GitHub的正式artifact下载工具获得artifact17235548912，完整ZIP642,795字节，SHA256为86d7e10325c47093435b5316f7f01cc0d39fd5a98ff2372b277b34781a68ca07。五个成员全部实际读取、CRC及SHA核验，见ARCHIVE_MEMBERS.json。包括完整5,249,670字节测试命令日志，其SHA256为86244c13238bcde99c56ebbcdbf86d6a430ba2704318c0dc878a300cf306c213，以及原command receipt、依赖计划和两份磁盘记录。

交付的三件ORIGINAL_CI_ARTIFACT.zip.part000至002严格按顺序连接即可恢复原ZIP；ARCHIVE_PARTS.json记录每件大小/SHA/Git identity，root已执行完整连接等值检查。分件服从本会话512000字节artifact交付合同；没有把它描述为一次已发生的GitHub上传拒绝。完整ZIP仍在本地核验目录，分件内容没有删改日志或测试。

两个旧Windows job155110863409/155110863421的完整日志另通过官方job logs工具读取（分别8,032,453和7,643,659字符），含反复BuildBuddy UNAVAILABLE和最后的The operation was canceled。它们不是这个shard0 ZIP的成员，也没有被本ZIP冒充完整归档。取消不能算测试通过；新CI继续追踪其实际状态。

## 4. 保留的边界

修复的是一次实际构建特征错配。没有禁用sandbox、跳过断言、减少测试、放宽每项测试限制、绕过必需检查或把队列当成功。科研有限验证的通过也不代替Rust/Bazel跨平台验收。

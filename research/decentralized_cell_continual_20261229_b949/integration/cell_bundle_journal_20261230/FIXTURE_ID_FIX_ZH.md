# 首次 journal 资格后的最小 fixture 修复

唯一生产源码父 `d18ca70d53e19ff87f9942ba70e70a3058dc5885`，未把旧 CI-only 源当新生产父。本后继尚未执行。

原 `525e873a94920ab010920fb9d6cf92e0e11fcc18` / run52912415100 / attempt1 的完整失败原件封存于 `9a0611623f138964cc16c541b3ea45874cfef7f6`，`qualification_525e873/terminal`：13项实际12通过、1失败，失败项有原profile第二次尝试，两次均为 fixture ID 的 InvalidCharacter；fix/fmt未开始，原失败保持。

实际差量只有 `cell_parameter_bundle_journal_tests.rs` 内一个字符串：
`request(wrong_scope, "other operation", receipt.head_digest)`
改为
`request(wrong_scope, "operation:other-scope", receipt.head_digest)`。

原字符串含空格，在 helper 的 StableId::new 中先于目标拒绝门 panic。新字符串沿既有ID字符域，仍是独立操作，wrong_scope、期望前驱、容量、历史ACK、所有断言保持。没有修改生产owner/journal/witness/codec或ID规则，没有删除、忽略或放松测试。

新的资格对象必须以本后继实际 commit/tree 为唯一生产父，更新保留的测试文件blob，并沿原13个完整名和原 profile 运行。旧12通过是旧源事实，不能合成新源13通过。只有新13项全部实际准入后才scoped fix→fmt，后处理后不复测。

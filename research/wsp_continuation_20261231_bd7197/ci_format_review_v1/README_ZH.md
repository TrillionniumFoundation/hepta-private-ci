# Codespell 两文件纯格式候选

本包基于已推送的 ae40d9945b37e907a894d39ce4db3cb89e0c78a4 中两份 Python 原字，只调整新增代码的换行、缩进与不改变语义的括号/尾逗号。原历史 ledger、允许诊断、当前扫描路径、旧扫描记录和文档原字均未修改。

## 实际验证

原版与候选的完整模块 AST（含 type_comments）分别完全相同，所有注释 token 也相同。验证只调用 ast.parse 四次，没有导入目标、执行 unittest 或重跑原 71 个业务测试。原两源中分别有 25 和 93 个函数节点，完整 AST 摘要保留在 AST_EQUIVALENCE.json。实际本地工具会话 42430 经原会话等待返回 exit 0；完整原始工具对象保留。

仓内锁定 Ruff 0.15.13。本地离线探测确认缓存不可用，未执行 Ruff format。本包是 Root 已授权的手工格式候选；最终格式资格必须由仓内 CI 的锁定 Ruff 给出，不把 AST 相同声称为 Ruff 已通过。除了两份候选，其他代码和检查策略不需变更。

## 两个应用入口

- scripts/check_codespell_evidence.py：0f289514a48806496ab5ba0abb955f4c9b8b0329，48402 字节，SHA256 b623353667d98bfd78557c9cd268b76a02334314bd96bf4363b7ac71e0d33057。
- scripts/test_codespell_evidence.py：89421b0ae66091dd5b556eb6574b9cdfba70a3f0，77103 字节，SHA256 80d04fe05833f829312ab2910b39042d601a8b1972f9a771143cfbbc2bf0b33b。

FORMAT_ONLY.diff 是相对于本包 original/ 中原两份源的完整差分。candidate/ 是可交 Root 应用的完整候选。Git refs、工作树原源码与 CI 配置均未改。

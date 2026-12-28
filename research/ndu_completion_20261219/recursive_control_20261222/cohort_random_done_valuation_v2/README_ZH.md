# 随机公开 Done 费用的固定公共计划估值

本目录保存不可变 source-only V2 候选及 Root 独立源码审查。
原始完整包为 `75b530a8b420984c642fe59d1308f83e58520e36`，462290 B，SHA256 `c5af30c524985c86a949eaba6d2f203641f7536ea4fefd7db2e2702d2dc1e9df`；53 个成员全文 pin 一致。

费用先在每条真实 Done 分支的 terminal gross 中扣一次，Done 后段估值随后进入同一等待 tick 的完整条件均值，最后执行本 tick 的 Riccati flow。
7 个新文件、4 个父接口增量，14 个 patch hunks 正反重建一致；原 scalar body 和已审五源父件保持原字。
Root 完整阅读证明、接合合同、4 个新生产文件、3 个新测试文件和全部父增量；139 个静态检查与 5 个独立父件接合通过。
27 个测试均为 authored，尚未编译或运行。本目录没有 H 请求、没有部署授权，也不将未来 52 正常门结果挪用到新代码。

`SOURCE_BUNDLE.json` 为原完整字节，内含所有源码、before/after、原始读取、证明、源冻结和未执行状态。
`PROOF_ZH.md` 与 `IMPLEMENTATION_CONTRACT_ZH.md` 作为可读正文逐字导出。
`ROOT_SOURCE_REVIEW.json`、`ROOT_REVIEW_BODY.js` 保存独立审查。
原 verifier 将 `lines` 误作物理行数而遇到一个尾部空行，修正为原 freeze 的 trimmed 行数定义；原失败与原审查体保留，实际 `<500` 门仍按物理行数检查，源码未因此改动。

后继正常候选须准确绑定 52 的最终真实 post-FMT 父源，机械应用增量后再验证。
真实公开信号、terminal assessor、post 动作菜单、跨来源共享 actor、独立输出风险和 HIA 整树采用仍须各自接合；本模块输出固定为 synthetic/DENY_ALL。

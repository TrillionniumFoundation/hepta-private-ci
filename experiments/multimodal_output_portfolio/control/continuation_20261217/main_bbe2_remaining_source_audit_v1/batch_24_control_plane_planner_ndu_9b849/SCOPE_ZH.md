# Batch24：控制面 planner、NDU、WSP 与运行时的全文审阅范围

固定源码 commit：`9b849ab60cb26677831b3fcac409317093e9585e`；root tree：`87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。本批选择直接继承 Batch23 已冻结 NEXT_SCOPE_PLAN，Git `0c5e1cc4f0cd1f1c8e6d9ec80ac01a544d49845e`，不重新挑选较容易的文件。

50 件原 Rust 源共 **728,233 字节、20,931 行**：按既有路径分类为 35 件 implementation candidate、15 件 test/test support。实现文件内部嵌入测试时仍按原路径分类，不能把 35 解释为全是生产执行逻辑。全部原件通过正常 Git fetch 取得，逐字保存到 sources/ 下，未改原源。

## 阅读与覆盖

156 个完整可见分段覆盖每件文件从第 1 行至最后一行，无间隙、无重叠信用。b24r068–071 的一次显示被上下文截断，这四段全部记零信用；b24r072–075 完整补回对应四个范围。不能从原 fetch、本地落盘、rg 命中或元数据校验推导语义阅读信用。

本批开始时沿用 Batch23 的冻结候选集合避重，ROOT 当时正式接受 1,093；阅读期间 ROOT 完成 Batch23 独立接收，回执 Git `50ba98b0c411c6353b500b5776dbc04878a52e3f`，正式前置变成 **1,143**。READ_PROGRESS_010 保留这一历史时点，不覆盖改写。当前本批完整阅读候选并集为 **1,193**，仍须 ROOT 接收。

dd25 是另一个明确固定的 main 基线：`dd25ea192c1be82044066706d38d894f74865ee6`，tree `7dbed7e359f00a64af682449c248624fe734c2d7`。ROOT 已接受其 1,145 路径，回执 `56eaa4c30c85a927964bbd09b02c83390dfc5be8`。本批 50 路径均不在此前已完整证明的四个变化文件中，提供显式同 blob 候选迁移至 1,195；这不是把旧变化文件自动算新，也不代表最新 Git HEAD。

## 授权与执行界限

仅执行 Python 标准库元数据字节/SHA/Git 身份、行范围、集合并集检查，及只读 rg。原源码、项目测试、模型、科学算法、H/native/远端任务均未执行。未创建 tree/commit/ref，未修改生产源码、访问边界、资源 profile 或原结果。不可变 Git blob 的创建及全文正常回读只保存本审阅交付。

标准库元数据检查不会证明 Rust 能编译或测试能通过。后续若 ROOT 实施功能补丁，应沿仓库约束使用 just fmt、just test 及适用的原生 gate；Cargo 依赖变化还须 just bazel-lock-update 并包含 MODULE.bazel.lock。本批仅给最小设计，未生成生产 patch 或未执行测试结果。

## 负面结论的范围

CONSUMER_SEARCH.actual.json 只记录已落盘审计源中的有限 rg 搜索。搜索中 WSP 三类 source 的实现均来自本批 synthetic test support，ControlRuntimeOwner 的构造命中嵌入测试；不能据此宣称 12,636 个仓库文件中不存在其他实现。

本批不进行密码学攻击或弱点研究，也不进行网络、入侵或功能缺陷利用复现。标准签名/摘要调用仅按既有库的接口正确性与身份传递阅读。所有 UNKNOWN、撤销、租约及当前 owner 门槛保留。

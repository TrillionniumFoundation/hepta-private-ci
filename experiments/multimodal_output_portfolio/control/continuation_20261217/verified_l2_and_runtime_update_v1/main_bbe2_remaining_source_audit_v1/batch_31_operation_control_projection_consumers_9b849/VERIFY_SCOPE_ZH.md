# B31 验证和交付范围

固定源 commit：9b849ab60cb26677831b3fcac409317093e9585e。树：87bc796d1993c52fb13ebd1a45edd7b0cc446af2。

50 原文件来自固定 NEXT_SCOPE_PLAN，626236 字节、17785 行；源 Git 全文读取后保存在 sources。正常 Git fetch 及本地逐字身份记录在 SOURCE_FETCH_LEDGER.actual.json；原传输记录 read_credit 为零，最终语义信用只在完整阅读后的 SOURCE_IDENTITIES 和覆盖集合中出现。

完整阅读 ledger 有 135 段接受；原 b31r022/023/117/118 的四次截断零信用，9 段替换精确拼接相同原区间。初始 RANGE_PLAN 和两份补充不改写。COMPLETE_READ_INPUT 包含全部原/替换记录、逐文件 note 和两个相关旧消费者的零新信用上下文。

metadata_validate.py 只做标准库文件字节、Git blob/SHA-256 身份、JSON schema 字段、完整连续行覆盖、零信用替换、继承集合和新并集检查；它不导入任何审计源码，不做 AST、不运行 Rust/SQL/tests/H/native/science。正常元数据结果不能被写成项目测试通过。

ROOT 前置固定1493/DD251495已接受；本批1543/1545是候选，等待 ROOT 接收。DD25转移只靠已正常核验的四叶变化证明与本批确切集合，不自动给变更 blob 旧信用。whole repository complete 始终 false。

不可变 Git 冻结对每件 payload：正常 create_blob，随后正常 fetch_blob，比较整个 UTF-8 内容与本地固定字节。计算出来的 Git 名称本身不当作已上传证据；最终 DELIVERY 提供每件正常回读记录。原源50件可复用已正常全文读取的原 blob，保留完整读取证明与本地精确 bytes/hash。

本包不更新 tree/commit/ref，不直接改变共享生产候选。F31三项是普通功能和防御性 typed-contract 设计，没有利用、攻击复现或密码学弱点研究。模型能力仅以实际数据和真实 forward/训练结果为准，本批静态源码不添加新科学成功。

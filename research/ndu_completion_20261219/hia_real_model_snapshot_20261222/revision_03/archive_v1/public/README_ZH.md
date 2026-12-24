# 已完成 HIA r3 模型副本事务：完整字节归档

本包仅归档已经实际完成的 run_v1；没有重跑事务、模型、HIA、Native 或测试。
原始 436 个普通文件、7,822,083 B 全部在 ZIP 中，保留原相对目录及完整文件内容。
依 PARTS.json 的顺序连接 run_v1.zip.partNNNN，再核完整 ZIP SHA256，得到原 ZIP。
ZIP 固定排序、1980 时间、普通文件模式，deflate level 9；每成员已完整解压并与原件逐字比较。
原 RESULT 与 OUTPUT_MANIFEST 原字节另列，后者含前置 434 文件，另两件为这两个最终元数据文件。
MEMBER_IDENTITIES.jsonl 是完整 436 成员内容身份，不筛除成功、失败、日志、SQLite 或二进制原件。
原 H 1a2a72da831-d253-19ec3 已独立正常 status/read 回读：exit 0、完整持久确认、双 EOF。
原 H stdout 222 B、stderr 173 B 原字节单独保留；后者包含 SyntaxWarning。
上述外层 H 两流不是 run 目录成员，未冒充 436 个 ZIP 成员。run 内 child stderr 为 0 B。
原事务为 64 正向和 64 逆向字调用，另有 2 个正常 fresh 准入 Native 调用；
完整 21 角色、119,864 B 模型副本已恢复。只验证隔离副本事务及字值接口。
没有浮点 continuation 求值、硬件/整批原子 CAS、生产模型采用或全局 NDU 资格结论。
SOURCE_MANIFEST 保留历史 source-only 冻结语义；实际成功以原 RUN_RESULT 和 ORIGINAL_H 为准。
所有原 run 文件及冻结源/34 直接输入在归档前后身份一致；原目录未写入。
完整 ZIP 留在 ROG archive_v1/run_v1.zip；Git 使用固定分片，无需新增大文件例外。

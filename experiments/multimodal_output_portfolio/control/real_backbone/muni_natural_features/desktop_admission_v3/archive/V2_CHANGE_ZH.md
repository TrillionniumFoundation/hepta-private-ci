# V2：保留部分克隆中的原父树

V1 job `1a2870a8b06-774e-405b` 已实际 exit1，非外层timeout。
原 failure 明确 `git write-tree` 在30秒超时，总约102.115621秒；
未到commit-tree，push_intent不存在，unknown_push=false。科学作业未重跑。
原 failure/transport intent/launch/status均保留；stderr862B目前尚未成功回收，不称失败目录全量已读。

V2源 `ed22faba8e7f91b98552ddcc448935018baf28e2` 相对已审75f2仅三处：
新 `artifact_archive_v2` 目录、`write-tree --missing-ok`、receipt schema v2。
仍传入同11件原始科学数据；原OUT不删除、不复用；180秒Git预算和240秒外层均不变。
正常H stdin传入最终源，argv的精确parent由本提交固定。

[Git官方文档](https://git-scm.com/docs/git-write-tree)说明此flag仅停止检查所有被引用对象
是否存在于本地object DB，仍从完整index生成tree。部分克隆中旧blob缺席，
因此这个存在性检查是不必要的；V1没有网络trace，未单独测量lazy-fetch在超时中的占比。
保留相同remote精确parent的所有旧OID，11个新增blob已由git add生成，
仍验staged恰11个A和每个新blob；正常push的对象协商/连通性检查不改。
后续push仍可能按需取对象或超时，成功须看实际原终态，不能据源码审查宣称通过。

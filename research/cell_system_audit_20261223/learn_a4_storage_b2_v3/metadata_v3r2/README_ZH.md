# B2 V3 消费身份：两主机固定八项元数据检查

源码消费者已在 `../source/` 的六模块修复中绑定实际当前A2容量context。这里冻结八个元数据case：ROG三项profile，成功后Pocket五项实际capacity原件。总计预期12次顶层生产函数调用、5返回和7精确ValueError；没有新Reader/native、官方feature/label payload读取或旧资格重跑。

原V3尚未执行，静态审查发现importlib会先尝试读取缓存，审计hook抛ValueError会阻止正常源码回退。V3R2只对已经固定的 `.py` 的精确 `cache_from_source(..., optimization="")` 路径，把只读尝试变成FileNotFoundError；缓存写入仍拒绝。完整新runtime和差分允许逐字重建未执行旧版，`preblocked_v3/`保留其原输入/manifest/plan。case源字节、生产88成员源、原证据与科学规则没有改变。

每stage内部60秒、外部90秒、512MiB/一CPU、8MiB逻辑输出；两stage累计内部预留120秒、外部180秒。ROG只有原h权威终态0、RESULT/TERMINAL/OBSERVED全PASS且精确3项后才允许Pocket。失败不自动重试；原输入和人工profile保持原身份，人工profile须在完整HAR投影中继续拒绝。

两个host的GO须完全同字节。metadata资格不授权正式56单元研究，后者需要新研究身份、原失败成本、当前实际metadata结果和独立的完整输入核对。

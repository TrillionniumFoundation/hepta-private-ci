# Postanalysis revision_02：完整 source wrapper

Root静审确认v1没有执行。其12件原文件与原manifest完整保留在独立的postanalysis_review_v1目录。
本版在兄弟目录postanalysis_revision_02创建，未向v1封闭源码树增添成员。

唯一Python语义改动在post_saved.py：构造
`source_wrapper = {files: current_source, publication: publication, receipt: {bytes, sha256}}`，
并对父RESULT与子DRIVER_RESULT的identity_before.source分别作完整类型保持比较。
before/after全部身份比较、50件文件表、实际普通ref回执门仍保留；未知字段或任一身份差异继续失败。

依据是原execution/bootstrap.py的frozen函数原始返回值：
`return f, dict(files=actual, publication=publication, receipt=identity(receipt))`。
该原件3404 B，SHA256 150412b59506ceeeca42a91163df70faff2ff172a41e1775a4ecc33ada473c87。
usps_gate.snapshot原样把这个wrapper放入source；没有扁平化或重命名。
SOURCE_WRAPPER.patch给出全部Python差异：新增构造2行，修正父/子两处比较。

post_once.py、post_io.py、post_runtime.py逐字不变；两个外部数学原件、计数器上限和资源预算均不变。
原三候选、2007行、原条件均值与新根四门、所有负项与实际H收尾要求不变。
请求、实际控制与输出使用独立v2身份；未知真实科学结果仍pending，不能据内层数学字段预填H0。
PUBLISH_GROUPS和SOURCE_MANIFEST按本版实际文件重新封存。0 import/AST/资格/模型/exp-log执行。

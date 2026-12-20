# 源码和执行历史的保全

第一版 50,604 B 静态草稿已正常创建 immutable Git blob 4c00456c6f18ac463687884cc0bf38bf25f2eebc，并完整 fetch 后逐字相等；SHA256 df5264fabbcc1bb94755179d3a200dd66b23810a2ea68e745fe2d08e0ffed6a9。原件保留为 history/receive_negative_50604.py。

当前版 54,363 B，SHA256 c731e6a235c6dfbec9e86ea54314d3488ddd33681b29959999e36b59ae9baec4，Git blob 366f17e57bf904cbb4d4572aa09c97893984dba1，亦已正常 create/full-fetch 相等。SOURCE_FROM_DRAFT.diff 为完整精确文本差分。两版都没有执行。

差分的目的为：让失败 publication reserve 不因再次触发已耗尽的 work counter 而无条件失败；准确区分 native 的 unique bytes 与两次 hash pass；绑定旧独立媒体验收的真实正常终态；保存实际和原存的全局 root/child 失败诊断；明确旧 entropic 证书未重算；检查固定 Python、实际 cgroup/affinity/nice；绑定原 Phase I 正常 status 原件。科学源码、原科学 INPUT、候选菜单和所有已保存数据保持原字。

此前完整 21-stage IO wrapper 的内存草稿遇 functions runtime replacement 而丢失，未被声明为冻结或运行结果。其固定 core、证明和预算原件仍完整保留。本包是新的 Library 文件与独立管理身份，按 ROOT 的实际负结果收窄独立数据接收范围。

本包仅有两次正常 metadata preparer 执行：prepare_metadata.py 的原返回 chunk 1b797c，exit0；prepare_upload_metadata.py 的原返回 chunk 88f1a6，exit0。它们只进行文件/JSON/base64/hash/复制与请求参数生成，完整原返回保存在 METADATA_EXECUTION_ORIGINALS.json。后续 metadata_preflight.py 若正常执行，其原返回和验证输出另行保存，不冒充 receiver、stage、模型或 solver 的运行。


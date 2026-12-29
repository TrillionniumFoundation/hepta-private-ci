# 实际发布门与唯一首资格模板

本文件只说明门，不是发布成功收据，也未执行资格。

* Git 源前缀：`experiments/multimodal_output_portfolio/natural400_image_coordinate_20261226/source_v2`。27 science 文件平铺；9 executor 文件在 `execution/`。
* 本机原字源码：`/home/qian-qi/work/ndu-natural400-image-interval-29c21622-20261226-v1/frozen_source`，执行器在 `execution/`。目录成员必须完整且精确，不得加入缓存文件或额外脚本。
* 原 `natural400_identity.sources` 核两 manifest 的完整 SHA256、每个成员原字、成员集合和有界大小。源码 `SOURCE_MANIFEST.json` 是 c774e903ccf817e5e8907e32de2cacc93e462f9b4b86444033af31dc807d08bd；执行器是 d3d2b23a77e3e842f0fe411d6be34b5a2c8b6f24818bfbfad08ecaf582050ae4。
* `natural400_identity.publication` 要求实际 repository、40 字节十六进制 commit、真实 `publication_verified=true`，以及与 `PUBLICATION_EXPECTED_FIELDS.json` 所列全27/9文件完全相等的 science/executor 映射。根代理完成实际发布及逐文本回读后，才填入实际 commit 并写 `ROOT_ACTUAL_PUBLICATION.json`。null/false 模板不能通过门。
* `QUALIFICATION_START_TEMPLATE.json` 已固定真实 executor manifest；仅 `--commit` 仍待根的实际发布 commit，publication 文件必须由根实际写入。不能把本静态 AST/compile 成功当作资格通过。
* 输出唯一固定 `/home/qian-qi/work/ndu-natural400-image-interval-29c21622-20261226-v1/first_qualification_v1`。固定 normal h key `ndu-natural400-image-interval-first-29c21622-20261226-v1`；目录存在或实际失败则保留，不更名、自动重试或改矩阵。
* 资格只是18个合成精确区间/拒绝/返回保全用例。0 bank、0 owner、0自然候选、0模型、0参数更新。新的自然多坐标 runner 尚未在此包中，不能借此门授权 owner。
* 意外 keeper 失败时，已记录 case 行的数量仅为已持久调用结果的计数；未保存行不能证明调用没有发生。完整实际计数允许 null，并由原帧前缀说明已知范围。
* 母 ZIP 已逐块读取并核 SHA256，Git create_blob 返回的 object SHA1 又与实际 `blob <len>\\0<raw>` 字节独立核同。当前 Git 文本 blob/fetch 接口拒绝 binary UTF-8；该限制原件已保留。挂入 Git 路径后可用正常 `fetch_file(encoding=base64)` 做完整远端二进制回读，不伪称当前已做到。

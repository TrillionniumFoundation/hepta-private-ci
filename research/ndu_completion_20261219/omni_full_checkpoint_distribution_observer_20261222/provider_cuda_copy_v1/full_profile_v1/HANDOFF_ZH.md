# CUDA 严格字节等同：完整 profile 交接
本目录 SOURCE ONLY；未构建 payload、未操作云、未执行模型。资格下载/运行由根独占，本目录不重放。
## 固定闭包
- stage_v1/source/SOURCE_FREEZE.json：6299 B / 60c693e9479b0c51e7b8c9c2ae3959e71e31154e098bf1e80a3e83962733c0f9。
- MANIFEST.json：7239 B / f7808dce2339e1f01ca6e00dc08ba4cab3a21b1e76c46be6d58e1fbc3d03e8e2；完整54现有stage角色及2 execution文件。
- review_v1/GIT_SOURCE_MAP.json：3176 B / c7d4a28f4e433105706e8eaba3aad71671ca5d2d6476a2bf4b585823fc69edf9，24个生产源/冻结角色的实际父Git路径。
- full_common.py：6774 B / ccaebb3b6b3ec42ec7e35aebd258ed59ac2581ed4ce00354ef84a38e2c4054cd，138行，SOURCES只增加新helper。
- execution/build_payload.py：5008 B / b3fde905a7dd17d907a61a476bed0c868b3fa9a8cf9d31916b845cf336b5b80b，90行。
- execution/bootstrap_template.py：10429 B / 62fe63cdfa957ff059c6ad745427b81f3a32635bfc7f762aeeb48eb7914ce4bd，204行。
父22sources+30inputs+freeze+receipt=54roles/46capsule；本次23sources+30inputs+freeze+receipt=55roles/47capsule，8固定URL不变。receipt未生成时实际stage54roles。
20旧科学源和30inputs逐字复用；loaded_closure/helper为根已发布candidate_v2。full_common与两execution的GLUE_ONLY.patch仅12增删行（60行diff）。
worker/launch/Owner、3600s总钟、128MiB单件/8MiB日志、原4text请求/最多80backbone、完整4shard后READY条件都不变，不加audio。
## 已完成的真实步骤
H1a2a5f2690f-d253-178d2 actual0、314/0B、双EOF、complete/durable/confirmed；16AST、父源与inputs首末一致。只有字节装配，0候选导入/模型/网络/payload。
完整原回包review_v1/ACTUAL_ASSEMBLY.private.json保留；10个小文件全文H读回，三改动源码与预先构造内容相等。
manifest qualification_pending=true描述装配时点；实际资格receipt后续另存，不回填原manifest。
## 根派发前的具体步骤
root实际资格0后发布full_common与freeze，按GIT_SOURCE_MAP完整读回24生产件及normal ls-remote0真实receipt。
review_v1/PAYLOAD_BUILD_REQUEST.template.json逐字继承原父请求的H120s/512MiB/CPU100/nice19，只改新路径/key、固定freeze/template SHA，保留2个actual receipt/publication槽。
receipt到位且root授权后才一次bytebuilder及独立55roles/47capsule/8URL反构；所有qiqian正常云动作仍root独占，旧a34失败不重放。
建议A为production一行改动+freeze+协议/小表；B为execution90+204行和请求/交接（<350行）；可选C为FULL_PROFILE.patch359行+小meta（<500行）。既有helper/closure不复制，私有控制回包不公开。

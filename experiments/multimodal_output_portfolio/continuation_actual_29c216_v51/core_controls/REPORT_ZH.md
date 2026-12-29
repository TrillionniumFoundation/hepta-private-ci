# V51 冻结新增候选

发布前缀为 `experiments/multimodal_output_portfolio/continuation_actual_29c216_v51/`。本包只准备精确原件、引用和分阶段计划，**没有创建 commit/tree/ref，没有 H 或科学执行**。基准为根已报告完成远端验证的 V50 HEAD `447a3b7cf239abb4bb2df5663825929854057ee4`；不是一次新的 ref 查询。根独占的 `root_checkpoints/` 子目录完全不在候选路径集合内。

## 清单及行数

固定 **336 个新增文件、13,107,291 存储字节**。400 个选定原件路径中，64 个与已发布 V50 或本候选较早原件逐字相同，改为明确引用。所有原始 bytes/SHA256/Git blob SHA、行数、来源 stat token、snapshot 和目标路径在 `FINAL_CANDIDATE_ROWS.json` 中。

超过 500 行的文本仅对整份原字作无损 gzip，逐件验证解压等于原件；没有解析后重排任何正常服务内层 JSON、u64 或浮点词。原始字节仍另存 snapshot。`PUBLICATION_PLAN.json` 给出 **42 阶段，每阶段最多 494 行新增文本**。所有路径均为新增；根发布前仍须按实际最新 HEAD 确认无路径冲突。

## 收录与声明范围

| 家族 | 收录 | 声明边界 |
|---|---|---|
| Iterative J | b60f 完整源 ZIP、新活跃源码/公式/协议/资源/模板、正式安装请求和完整同行报告 | source-only 候选，不表示两轮训练已运行 |
| 安装恢复 | 702c 恢复源、完整失败来源、正式 packet/request、同行报告、旧失败和新恢复完整结果及正常服务原件 | 恢复实际成功只证明源恢复；旧失败保留 |
| 旧 lazy N1 | df047 源/交付/peer、完整实际小正常原件及 receipt | 实际 seal ABI 失败，不是质量拒绝或 owner commit 成功 |
| Fresh F 桥 | 544f 源和控制、7c11 consumer、分项 peer、已保存安装/intent/control/F 启动观察 | Fresh F source 准入；7c11 因继承 seal 缺陷 HOLD；F 科学终态不预填 |
| typed StateWords R1 | b01a 源/交付、活跃差分、双 F 模板、完整 peer 和安装观察 | 新类型修复 source 准入，实际科学结果另验 |
| Cached FULL94 | prepare/finalize、来源/资源/binding、正式启动及当前已保存状态 | 运行观察，不是 FULL94 成功或性能结论 |
| Provider reaccess | Colab/Kaggle 正式查询 request/START/STATUS/LOGS 与历史原件 | 查询事实，不是计算资源已分配 |

安装恢复完整结果为 1,388,205 B / `d873d361fa878aff5adb347a855d415d812af62167222f139822165334cb221f`。根保存的实际复核记录：780 个现存件不变、只补三个模板、全 783 件/342 AST、父 733 件字节/stat 前后相同，旧失败报告未覆盖，0 科学调用。候选保留旧失败 410,774 B 与新完整恢复结果，而不只留下摘要。

当前环境 observer 的已保存 normal 是失败终态；结果由资源门拒绝，不能把完整安装或 source-only 审阅推成当前资源已准入。根的后续观察/清理/启动须用新的独立原件追加，不能改写这一历史。

冻结 STATUS 记录中，fresh F job `1a2bf296dd1-49c7-e5eb` 为 running；安装/intent/control 记录成功。N1 R1 安装 job `1a2bf2be3e1-49c7-e65a` 为 succeeded；这只是安装，未预填 N1 运算结果。完整 23 份原 STATUS 的只读投影见 `STATUS_OBSERVATIONS.json`，原完整文件仍在候选中。该投影不证明快照后的状态。

旧 N1 大失败归档 69,243,525 B / 2083 成员的 pin 保留在实际 receipt；**大档不在本候选内，本包不宣称独立读取全部成员**。cached FULL94 和 fresh F 同样不因 source/install/control 完成而获得终态声明。

## 精确引用与省略

每个完整 source ZIP 保留其所有 inherited dependencies/provenance；另列新活跃 source 和文稿便于审阅，没有把数百旧依赖再次展开为源码修改。`EXACT_REFERENCE_MAP.json` 逐件指出省略重复对象的既有路径、SHA 和压缩关系。

旧安装失败的 7 个、恢复结果的 22 个运输 chunk envelope 不重复收录；完整原字结果、INFO、正常服务原件与根读回审查仍在。仓库树发现返回、cached FULL94 写入 ACK/重复上传计划、尚未执行的 mutable draft 也不作为新的实际证据。详见 `EXCLUSIONS.json`。原目录中的文件没有被删除或修改。

## 交付使用

- `FINAL_CANDIDATE_ROWS.json`：336 目标路径与精确本地文件、原字/存储 pin。
- `PUBLICATION_PLAN.json`：42 个只新增路径、最多 494 行的阶段，由根唯一执行。
- `EXACT_REFERENCE_MAP.json` / `EXCLUSIONS.json`：重复原件与运输省略的完整对应。
- `FREEZE_VALIDATION.json`：snapshot/存储读回、无损解压和路径/行数检查。
- `UPLOAD_INDEX.json`：不可变 blob 的已验证或待上传状态；仅实际返回 SHA 已核同者标上传成功。

冻结之后的新结果不回填，根可另加 addendum。本轮只运行标准库读取/hash/gzip/元数据复制，没有调用候选模块或外部执行服务。

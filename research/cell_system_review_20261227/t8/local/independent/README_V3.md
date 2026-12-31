# T8 独立核验 v3：当前入口

当前结论见 REVIEW.md 和 saved-review-1/REVIEW_RESULT.json。
README.md、PUBLICATION_MANIFEST.json 及 v1/v2/preflight-1/preflight-2
保留的是读取科学数据之前的历史交付，未覆盖或改写。

本次唯一实际独立核验已完成：
passed_saved_numerics_with_explicit_lifecycle_gaps。
24/24 主行为出口通过，24 次实际 guard 停止严格成立，异常 0。
全部 72 fits、1,340 候选、2,680 native 标量返回、72 world/720 层曲率证明、
289 次 guard 判决、3,072 个 assessment 评分引用已独立复核。

baseline native=1750，guard native=530，实际减少=1220。
已记录完整 fit CPU/wall 均降低；完整接受序列、终点和 assessment 保持相同。
这不构成质量提升或一般 RSI，也不改写旧 T7 的不同数据结果。

正式文件：

- verify_t8_saved_results_v3.py
- REVIEW_SOURCE_LOCK_V3.json
- REVIEW_PLAN.json（原字节未变）
- run_review_bounded_v2.py（原字节复用）
- dependencies/hepta-cell-222d-t7-saved-results-check-v2.py
- preflight-3/：同一固定代数/AST 预检的真实结果
- saved-review-1/：唯一实际核验的计划、stdout、stderr、完整结果和执行收据
- PUBLICATION_MANIFEST_V3.json：完整交付文件的 bytes/SHA256/Git blob

v3 只修改 verify_cost_records。它对本地独立 packaging 进程单列计费，
不读取 cloud launcher 专属字段，不重复加入已经包含在 outer children 中的
inner child CPU。原 inner/outer 执行记录、finalization 和归档身份均通过验证。
执行结束到 packaging 开始的等待 gap 单列，未计为算法训练时间。
最终收据写入、窗口外进程工作、发布和收集仍是明确的覆盖边界。

保存结果的 gzip 与原 JSON 解压字节完全相同：
REVIEW_RESULT.json SHA256
e0fda8609a14ed5a05be21d55dc5d5e2d6c356f40c53a0d1847ba6d31a7e94b6；
REVIEW_RESULT.json.gz SHA256
8fabdcfac4223c3ffdb53049b296f6b8bfe0a9a5e7dad4c43d8a875c0c23eb3e。

完整源码、固定预检文本及完整结果 gzip 均另有 functions.store 副本。
实际科学原件由 root 的 t8-primary-delivery-1 单独封存，本包不修改或重跑它。

# 审阅入口与复现范围

本目录是 D8 完成后的官方数据源研究与静态数学增量，没有新 GPU、模型、编辑器、DAG 或候选。先读 `OFFICIAL_SOURCE_ENTITY_EXCLUSION_REPORT_ZH.md` 与 `SWIGLU_FIXED_INPUT_BOOLEAN_BRIDGE_ZH.md`，再按 `COMPACT_RESULT.json` 定位完整来源和结果。

`analysis_v1/RESULT.json` 是实际完成的一次源审计，完整源码为 `analyze_official_source.py`，执行前来源冻结、原 intent/response 和原工具初末回执均保留。此前有只读探索，不能把最终源审计说成在看到数据前的预注册。`ALIAS_JOIN_SUPPLEMENT.json` 是事后额外的纯来源一致性核对：257 个名称 ID 无跨父实体冲突，capital feature 与 details 的语言/名称集合在去边界空格后相同；它没有新增 GET 或模型调用。

原始文件在 `raw/`，逐 GET 请求及完整返回记录在目录根部。`REQUEST_LINEAGE.json` 区分原准备请求、未派发版本与实际调用。所有完整原件按大小和 SHA 固定；失败的三个 HTML 直取没有被浏览文本伪装成成功下载。

公开白名单只包括自己的源码、报告、静态推导、计数和身份/传输投影。原始网页、PDF、UNGEGN 表及完整别名表保持本地供审；数据库专属再分发许可尚未核实。官方 URL 不是不可变对象地址，今天重抓可能改变字节，不能将新字节冒充这批已审 snapshot。公开代码可解释派生过程，但要逐字复现本次结果，必须使用清单所指原字；不得拿变化后的现行表通过放宽 hash 门替代。

只读重核已有 JSON/hash 不需要重新执行数据源审计。若要独立重放，应使用另外一个明确命名的隔离输出目录并保留这次原结果，不能删除 `analysis_v1/` 让 create-only 程序重复冒充首次运行。本轮未作这种重放。

32 项预览只是条件性数据修订草案：当前原表有 35 个不重叠实体，保守未修订池为 30；四个官方依据修订加排除 520 可得 34。未执行 tokenizer、未完成所有历史曝光并集核验、未冻结新的科学源或资源请求。没有根据预测选数据或改权重。

Library 的已知容量错误仍保留，本轮没有重试 Library，也没有删除任何既有文件。Git 仍由根节点唯一发布。

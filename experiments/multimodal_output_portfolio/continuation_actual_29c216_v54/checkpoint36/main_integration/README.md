# 当前 main 集成差距：固定 2b590 切点

本包是只读源码/保存记录审计，固定 commit `2b59076f64d65e5068fddbbae5590b07c517368f`，tree `0cae8d561bf82e9992aacc60437ac07bdaa19082`；从 CP31 原件恢复先前完整 commit `0994c51b266e705eb1a9a6b07e2168c19358c9ea`，没有猜测短 SHA。后续 main 变化不在本包范围。

先读 `REVIEW_ZH.md`。新增的具体数学接缝判断在 `ALLOCATION_ERROR_BRIDGE_ZH.md`：已有局部 allocation 误差→moment-NDU 有限层策略损失公式，缺的是同一 cash/reset/finite-fuel 图与初始聚合的实际保存账目接线，不是从零缺少误差传播理论。

## 数据与覆盖

- 全 33,698 路径，29,279 blob，4,419 tree；根加全部目录的 4,420 Git tree 哈希均重构核同。
- 0994→切点 1,210 新增、4 修改、0 删除 blob。产品 Rust 六个变化文件全部全文读取。
- 显式读集 172 个文件版本 / 4,107,999 B；其中 160 个全文、6 个保存结果结构、4 个前件差分、2 个源清单。没有宣称全部仓库语义审计。
- 55 个 Python AST parse；0 项目函数/import、0 H、0 模型/native/训练/科学重跑、0 refs。

## 导航

| 文件 | 用途 |
|---|---|
| `REVIEW_ZH.md` | 当前实现、真实失败、研究范围和集成缺口 |
| `ALLOCATION_ERROR_BRIDGE_ZH.md` | 已有理论精确文件/式与 reset DAG 剩余实施合同 |
| `INTEGRATION_GAPS.json`、`DEPENDENCY_DAG.md` | 可续接节点、源函数、依赖和验收条件 |
| `CLOSING_FULL_PATHS.jsonl`、`PATH_TYPE_MODULE_INVENTORY.jsonl` | 全路径/type/mode/blob身份及纯路径分组 |
| `CLOSING_COMPLETE_DELTA_FROM_0994.json` | 完整差分身份 |
| `SEMANTIC_READSET.json`、`READ_COVERAGE.json`、`CHANGED_BLOB_COVERAGE.json` | 准确阅读范围及未读对象 |
| `CLOSING_PROFILE_COMPARISON.json` | f4/473a 关键原件与切点 exact blob 成员关系 |
| `files/`、`closing_files/`、`extra_files/`、`prior_files/` | Git 精确原字及修改前件 |
| `profile_sources/` | 两研究 profile 选定原件，非本轮全包语义重审 |
| `actual_records/`、`SAVED_RECORD_STRUCTURAL_REVIEW.json` | 现有失败/通过保存记录的结构核对，不重算数学 |
| `originals/`、`*_file_tools/`、`cp31/` | 完整来源封套、清单和 CP31 身份证据 |

最终 `delivery/HANDOFF.json` 固定本包清单与完整证据 ZIP；ZIP 只压缩传输，解压后所有原件字节保持。该包不是源码部署、运行授权、候选采用或 main 修改。

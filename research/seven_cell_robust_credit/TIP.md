# 分支尖端的源码内容与声明交集

[快照范围和增量](REFRESH.md) · [筛选程序](tip_sources.py) · [范围摘要](tip_sources.json) · [内容核对](tip_read.json) · [公共别名复核](tip_supplement.json) · [按树重算](tip_actual.json)

在 5,903 个分支头下索引了 327,627 个不同的叶对象标识。第一次读取 133,565 个不同的程序、配置和说明对象，1,976,731,639 字节。其中有 55,831 个 Rust、405 个 `.hepta`、108 个 `.hia`、41,916 个 Python 和 23,970 个 Markdown 对象。509 个 HIA 文件含程序标记。每个对象都从 Git 数据流核对类型、长度和对象编号，并按编号顺序记录整体摘要。只把输入当文本处理。

**第一轮出现了可定位的漏计。** 若一个对象也在排除目录中出现，最初整项排除。1,155 个候选因此被排除，连主干公开的 [CellRoleV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e97eadd75d6da5222614c97b18b021cb025544c8/codex-rs/hepta-types/src/cell_role.rs) 也未计入。原始七种声明的交集为零。[补充程序](tip_supplement.py)只读取已固定主干及本分支中的公开 Rust 普通文件路径，分别找回 114 和 113 路，去重增加 114 个对象、2,040,940 字节。补充后总计 133,679 个不同对象、1,978,772,579 字节。保留首次摘要与补充摘要，不从被排除的存档或历史版本还原数据。

## 同版的七种 Rust 声明

| 声明匹配 | 命中分支数 | 该主干 | Rust 集成头 | 本研究头 |
|---|---:|---|---|---|
| `enum CellRoleV1` | 1,097 | 有 | 有 | 有 |
| `trait CellKernelV1` | 2 | 未检出 | 未检出 | 有 |
| `struct CellMemCreditOwnerV1` | 5 | 未检出 | 未检出 | 有 |
| `struct CellSplitPlanV1` | 1,181 | 有 | 有 | 有 |
| `struct AgentdLearningOwnerV1` | 4 | 未检出 | 未检出 | 有 |
| `struct LearningIterationCoordinatorV1` | 2,353 | 有 | 有 | 有 |
| `fn run_intelligence_with_learning` | 724 | 有 | 有 | 有 |

[内容定位](tip_read.py)与[目录递归](tip_links.py)得到上述七项全交集 1，落在 [b9b25c5d](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b9b25c5d91af603967b634aac2939d7f8f11054e)。七项再加 `intelligence_forecast_read` 字样的交集为 0。这是七个工程接口，与 PERC 等七项功能职责、[十个固定路径](coexist_nlu.json)的清单不同。不可把两个交集互相替换。尤其只有 2 个头匹配内核 trait 声明，1,323 个头出现相近的 `CellKernelV1` 字符串，词中词也可能命中。

含某段字节不证明已启用该功能。注释、测试、相似名称也可能命中，宏生成、换行、重命名、未取数据可能漏计。全分支仅覆盖这份分支表在该时点指向的树。没有对其全部历史、每个二进制和每个原始结果做同样的内容读取，也没有执行所有研究分支。运行证据请看[宿主签收](INTENT.md)、[完整计时](INTENT_LOAD.md)和[中断恢复](RESIDENT.md)。

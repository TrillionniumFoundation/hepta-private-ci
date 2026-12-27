# 新 cohort 身份库存审计：原四新组方案不可行

## 结论与实际读取范围

这次只读审计独立核对了三份已保存的官方元数据原字：700 行 video info、700 行 split 和 3375 行 publisher MD5，其中包含 700 个唯一 MP4。没有访问其 URL，没有 HEAD/下载新媒体，没有打开目标 payload、annotation CSV 或 embedding，也没有调用 encoder、生成器或数值科学函数。

原 bank 的 16 个 participant 与后来的 Range development 16 个 participant 互不相交，合计 **32 个确定已暴露 participant**。按原冻结选择器的 train/validation、duration≥6/5 秒条件，原先 180 个视频、18 个剩余 participant 的库存，现在只剩下 7 个视频、2 个 participant：

| participant | 尚未被这两个明确清单排除的视频 | 官方 split |
|---|---|---|
| P17 | P17_01、P17_02、P17_03、P17_04 | 01/03/04 为 train；02 为 validation |
| P37 | P37_101、P37_102、P37_103 | 均为 train |

所以旧 v1 要求的四个互斥且全新 participant，在这个冻结库存中**不可满足**。未知历史只能进一步缩小集合，不能使这个 2 组上界增大。本次没有运行旧 `metadata_selection.propose`，没有填入虚假的 `complete=true`，也没有选出四行。

P33、P34、P36 的 26 个视频属于官方 `ar_test`。它们不是现有带 train/validation annotation 的合法 producer 域，不能为了凑组数直接加入。当前也没有证明能获得其匹配、许可和目标来源闭合的原始监督。此审计没有切换 split、访问其媒体或建立目标。

## 暴露层次不能合并

`EXPOSURE_LEDGER.json` 完整列出两份已核清单的 32 行身份、participant、episode、原观察 payload 摘要及原 producer。旧 bank 的 8 个 `eval` 仍是**已经暴露的 development**。P06/P09 的两条旧 Stop 行只是这些排除行的子集，不能只排除这两条就把其它旧组叫作新测试。

原 16 行的 candidate 文档包含 annotation 与目标文本。此次只将该**此前保存、此前用于原 bank 的文档**在隔离步骤中解析为身份投影；读取完整文档 37,741 字节，未输出或用其 annotation、原 CSV 行、目标 hex/token/text 选样。投影记录原 SHA `0314e1f1...`，原文不在本交付中复制。脚本后续只读该投影，不读原标签文件。

该原文明确记录两份已取得的 annotation 原件：train 8,415,872 字节、67,217 行，SHA `a3a7ef2e397bd8af12bd0496b09d61b1f2c1f3f6e1726fa86af50a27f4855e87`；validation 1,184,998 字节、9,668 行，SHA `35f7932ba0a1127a96cac215a98d35398946f343e3cea9ad6688ed17eee9d75d`。旧选择规则按 annotation 的开始时间和 narration ID 选择动作。冻结 `ACQUISITION_AND_ENCODER_ZH.md` 也明确说明旧研究读取过完整 annotation CSV。

因此不能将 P17/P37 称为“项目任何过程从未打开过标签”。这次没有为了确认每个未选视频的具体 annotation 行而重读这些 CSV；其逐视频标签访问、是否被人查看，以及全部历史训练/选模消费的否定证明，仍须分别列明，不能由“未进入两个已知 bank”倒推。

更精确的状态是：

1. **确定的正暴露**：上述 32 participant 的观察/编码/生成评价已存在；旧 bank train/eval 都排除，Range 全 16 行也排除。
2. **历史原标签文件取得**：已记录完整 train/validation annotation 原件和访问说明。这与“未用于某个优化器”是不同命题。
3. **P17/P37 未出现在本次核验清单**：已证明；并不等于完整项目历史里从未读取、从未拟合或从未评分。
4. **固定基础编码器预训练重叠**：未知，不能以项目 split 证明预训练未见。

## owner 绑定与尚缺的否定证据

新 T 的预先固定旧 owner 是 `f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66`，23 块、829287 词。`OWNER_ARCHIVE_IDENTITIES.original.json` 绑定其共享文本头 NPZ，旧 d891 恢复与原47 C 准入均有来源索引。原 bank 的 train/eval 强类型合同和之后 N2 合同把已知自然数据范围限制在旧 16 行的子集；新 T 使用 Range ord0/1，仍属于另16行的子集。

本次没有把这些正证据伪装成所有历史作业的完整访问 DAG。`complete_for_the_two_bound_manifests=true`，但 `complete_for_all_historical_project_or_owner_data_access=false`。仍缺一份能逐祖先 owner、逐实际训练/选择/评价作业覆盖到固定 f7b9 的完整输入与目标访问索引，以及对其它项目访问/编码器预训练的否定证据。缺项不阻止四组不可能性结论，但阻止更强的“从未曝光”宣称。

## 可操作的下一边界

独立 v2 可以把两条已暴露的 P25/P30 数据明确作为训练/设计集，把 P17/P37 全 participant 的 7 个视频封为未来评价候选域。这是**新合同**，不是 v1 完成。其可支持的最强声明取决于历史访问核验；至少不能用“未读标签”措辞，也不能用 n=2 推人口泛化。

新 source asset 目前只有官方 URL、publisher MD5 和元数据身份；没有新的完整媒体 SHA、Range 响应、合法窗口、观察 commitment、embedding 或目标封口。现有 Range producer 可复用算法，但其旧16选样入口不能接受这7个新 ID；需独立绑定新选择、同源窗口规则和新输出目录。未来先冻结组/视频/规则和训练后 checkpoint，再建立私有窗口与公开观察，随后实际编码和整批生成，最后开放测试目标。失败不按质量、caption、LP margin 或 T 结果换样。

所有未来目标、媒体、encoder、生成和科学启动在本交付中均未授权执行。根代理可以继续审阅新 v2 合同，不需要再次向用户询问日常元数据操作许可。

## 原始控制与可复核范围

`build_metadata_audit.py` 是本次独立 stdlib metadata 程序，未导入任何候选/旧选择器。它对完整三表做一一 join、精确有理 duration 门、participant 排除和元数据原 SHA 核验。原进程真实 exit0；它不证明任何模型质量或目标泄漏的全局否定。

文件名搜索只在指定现有任务根进行；一次 `max_bytes=0` 请求被工具拒绝、未启动搜索，随后独立有效请求有明确 search ID。一次文件枚举遇64结果上限，报告覆盖不完整；再用 `*.csv` 限定查询取得3个确切文件名。没有把受限检索当成全仓无其它记录的证明。

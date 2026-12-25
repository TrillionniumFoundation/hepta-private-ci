# PRICE语义增量的独立交付审查

## 结论

**本次增量通过；没有发现需要阻止交付的事实、单位或范围错误。** 审查仅覆盖主报告新增第8.4节、第11.1节的LLM账单限制，以及剩余工作表中pocket4一行。原有审查文件保持原字不变。

已审主报告为55,418字节，SHA-256 `61c12ed59cf648f52ce35278ecf9ae6cc6adc97aedc8ee3bc1f3921508fdda51`。前版为52,763字节，SHA-256 `2a192195c319fa05b63128426a6873a9f2aaa680edf79d29c87c1abdbc87c074`。实际与本地保留的前版逐行比较，只有上述三个改动区域，与 `SEMANTICS_ADDENDUM_CHANGE.json` 一致；没有悄然改变先前的质量数字、两轮确认结果或统计范围。

本审查没有重新执行语义审计脚本、tokenizer、模型、训练或测试。核对来源包括已保存的原始v3 RESULT、经过整理的摘要、两次失败回执、审计源码、此前真实评价worker，以及通过只读文件工具重新取得的六个部署源码/配置文件。六个部署文件的完整SHA-256均与原始语义审计的pins相同；没有将当前仓库checkout误作部署版本。

## 关键核对

| 项目 | 核对结果 | 结论范围 |
|---|---|---|
| 逐行数量 | 原始RESULT为226行，300秒131行、900秒95行；正文明确旧480没有逐行重算 | 不支持把本次核验写成706行 |
| 收益单位 | 部署label为 `10000*(mid_h/mid_0-1)/100`，即百分比；dataset分类前乘100转bp | 未发现多/少乘100的机械错误，不代表模型理解了金融数值 |
| 分类边界 | 六个边界为−10、−3、−1、1、3、10 bp；七个文本与 `bisect_right` 的右侧归属一致 | 没有用评价表现重新排列标签 |
| 最小边界距离 | 原始值793/106931 bp，即0.0074159972318597975 bp | 正文0.007416的舍入正确，只覆盖本队列 |
| 时间链 | 原始RESULT最大到期延迟4986 ms，小于原5000 ms；两horizon分组一致 | 静态读取已保存结果，不新增行情或成熟标签 |
| 输出头结构 | 部署构造器末层为 `nn.Linear(d, 1)`；按marker位置gather后统一执行 `self.scorer(m).squeeze(-1)` | 七个输出槽来自七个选项的隐藏表示，末层是一条共享权重行 |
| marker与长度 | 两horizon均为49、60、76、91、106、121、137；mask ID 4；403–845 tokens，低于1024 | 这些具体位置来自原生tokenizer重构，不是当次HF完整token trace |
| CLS差异 | encoder配置为cls=1、bos=2；tokenizer配置cls为bos；build_head使用tokenizer.cls；common.forward直接传入input_ids | 元数据差异存在，但不能据此宣称已发现根因或首token改成1能改善模型 |
| 成本 | 成功v3记录1.079654164 CPU秒、1.1033941288478673 wall秒 | 正文1.080/1.103正确；这是成功v3记录，不是三次尝试总费用 |
| 评价角色 | 原RESULT及正文保持evaluation-only，拟合/排列搜索为0 | 不支持拿future226规划或拟合新增编辑 |

### 共享标量scorer的表述正确

已直接读回部署的 `laya/common.py`，完整SHA-256为 `09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f`。构造器为LayerNorm→Linear(d,d)→GELU→Linear(d,1)；forward对marker对应隐藏状态统一调用这一个scorer。collate_items按原序填充marker_pos，且按实际marker数填充mask。由此，报告把重点转向选项条件下的隐藏表示及特征差，而没有虚构“七条固定涨跌类别权重行”，是正确的结构解释。

这也与先前真实评价worker一致：对七个marker的hidden应用同一个scorer3，然后squeeze最后的标量维度；current noop已保存与完整forward的原字一致记录。此次审查没有重跑该模型或把已有一致性记录计作新的前向。

### 原生tokenizer重构的证据等级保持清楚

v1确实因HF导入链请求torch而被审计钩子拒绝，终态exit1；不是一次成功HF wrapper执行。v2因把本次source的kind字段误写成event而得到空连接，终态exit1；v3仅改变输出目录、该字段和失败说明。两次失败均有独立回执，原始输入pins未换。

v3使用固定tokenizer JSON及原common.py的纯文本函数，记录 `actual_HF_wrapper_executed=false`、`native_backend_reconstruction=true`。报告明确原模型评价没有保存token ID原字，所以不能把v3重构升级为原始trace的回读，也没有声称已逐字覆盖完整HF wrapper的所有配置分支。摘要与原始RESULT的数量、位置、长度、资源及限制字段一致。

### CLS元数据差异没有被误作已证缺陷

部署配置与tokenizer配置的差异已由独立只读读回确认。可见build_head使用tokenizer.cls_token_id，common.forward在顺序布局分支将input_ids直接交给encoder，没有在该入口按encoder的cls元数据替换首token。报告保留预训练来源待追溯、sequential位置作用未测量的限制，没有据此拟合替代输入或声明原因已锁定。

## 其余两处改动

新增“没有可核实的GPT规划逐请求账单，因此未报告总token或美元费用”的句子，正确划定费用证据范围。它没有把未知LLM费用当作零，也明确官方程序重放未包括作者发现程序的全部成本。

剩余工作行明确只对新226完成静态单位、类别和期限核对，下一步仍限开发数据上的状态表示、scorer1及选项位置作用，并明确不使用future226拟合或规划修改。该变化没有把静态一致性写成模型质量改善、NDU提升或交易收益证据。

## 证据身份与未改变的文件

| 对象 | 字节数 | SHA-256 |
|---|---:|---|
| 语义说明PRICE_SEMANTICS_ZH.md | 7216 | `f6bd3a4809a75d6eab6437d1ccc24d09642eff5620af7c77e44d982b69f3ed47` |
| 语义摘要price_semantics_summary.json | 6895 | `3a7b542205d0c69926ea7389b5f116c54c19c74bf827bd8b8f8be33eb28957bd` |
| 原始v3 RESULT | 原字已核对 | `3a6b50c4294d1ddbadccc7f4339f294d8cdbe034a8b41ffebf2fb499971746fd` |
| 已保存的旧审查REPORT_DELIVERY_REVIEW.md | 20482 | `e1a1141e104819fbfd9b5e6b373673f28bcefa026e6b1621c9f6ce84d49bb86c` |
| 已保存的旧回执FINAL_REPORT_REVIEW_RECEIPT.json | 26597 | `d2912da1ba0f83dbb9780167a0b644fe5c9067c895537827cfee2b4d304eaf35` |

本次仅生成新的增量审查及其机器回执；旧审查、主报告、部署源码、模型和生产服务均未修改。新增模型forward、读出、BP、拟合、tokenizer重跑、场景采样与实验测试全部为0。六个文件的只读取得不是新的模型实验。

完整输入身份、三处实际diff区域和Library保存回执由配套JSON记录。本结论只适用于上述固定报告版本及增量，不自动批准未来版本或未执行的质量改进。


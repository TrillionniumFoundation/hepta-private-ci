# 新实体来源的根复核与页码澄清

根代理独立打开并读取了[赤道几内亚2026年1月2日政府公告](https://www.guineaecuatorialpress.com/index.php/noticias/decreto_ley_por_el_que_se_declara_la_ciudad_de_la_paz_djibloho_capital_de_la_republica_de_guinea_ecuatorial)、[Kiribati政府页面](https://mcia.gov.ki/tuc-council)、[Palau政府页面](https://55piflm.gov.pw/about)与[Australian Army有关Nauru的官方资料](https://cove.army.gov.au/article/kyr-nauru-information)。它们支持对原35实体池中的首都字段作逐项人工来源核对：Malabo不能继续作为赤道几内亚当前首都；Kiribati应采用South Tarawa而不是单一Bairiki ward；Palau采用Ngerulmud；Nauru不具备可在当前任务中无歧义使用的法定首都标签，按预先规定排除。

Tuvalu网页抓取未取得正文，不能用失败的抓取作为事实来源。根代理实际读取了已保存的政府项目PDF：

- 原URL：<https://finance.gov.tv/wp-content/uploads/2026/08/TuSRAP-PESMP_RevE_July2026.pdf>
- 完整PDF：12,413,412 B；SHA256 `7b6dbc56d959734c9573264c65260b027c0caf8a77d9fe00fbb25c18c7b42c87`；234页。
- 相关描述位于**零索引第33页，即印刷第34页**，指整个Funafuti环礁为首都。Fongafale属于其中岛屿，不能直接按相同地理粒度处理。

旧来源报告及其白名单保持原字节，本澄清修正页码定位，不重新运行来源分析，也不改变早已固定的实体排序、六种问法、评分器或候选。Tuvalu虽属于四个标签修订实体之一，但按M49确定的前32选择不包含它；不能把其排除解释成观察模型表现之后的选择。

保留的官方接口版本v1不是数据发行版本；记录中也没有一个可信的统一as-of日期。公开来源的HTTP时间与用户日历时间分开保存。本轮完整第三方原文不在公开研究包内，来源摘要、代码和必要的事实校正随明确白名单发布。

此复核只有公开来源和本地已保存文档读取，目标模型调用、权重编辑、梯度训练和新质量指标计算均为0。原实体交叉表和完整数据合同保留私有，公开冻结入口见[端点身份](../new32_benchmark_source/ENDPOINTS_FROZEN.json)与[数据组装结果](../new32_benchmark_source/DATA_ASSEMBLY_SOURCE_ONLY_RESULT.json)。

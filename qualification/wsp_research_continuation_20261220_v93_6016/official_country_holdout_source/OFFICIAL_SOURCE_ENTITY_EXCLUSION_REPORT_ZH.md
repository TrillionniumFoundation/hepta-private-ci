# 官方国家—首都来源：排除全部 160 项后的实体数量与答案资格

**排除原作者完整 160 项后，UNGEGN 当前取回的 193 国家实体中还剩 35 项，实体数量足够覆盖一个 32 项后继方案。但原表存在已核实的时效和地理层级问题，不能直接把这 35 项称为已通过资格的当前首都测试集。** 本次按明确的保守源审规则标出 5 项，原表不作更改时剩 30 项；若在任何模型评价前单独采用四项有官方依据的数据修订、并排除 Naoero/Nauru 的首都角色问题，可形成 34 项的候选语料。这是来源整合提案，尚未成为可执行测试集。

本轮没有新 target、editor、DAG、候选、训练或模型评价，没有读取 C 的质量。E3 和 Adam 的端点在新来源读取前已由根节点固定；本支没有按新数据改变端点或选择 C 版本。旧 dev30 始终在 160 项排除集合中。[紧凑结果](COMPACT_RESULT.json)、[审计源码](analyze_official_source.py)、[源审规则](DATA_QUALITY_REVIEW_POLICY.json)

## 1. 取得的是真实官方原始接口，版本粒度必须准确

[UNGEGN 官方门户](https://ungegn.un.org/) 直接链接其 [Public Web API / Swagger](https://ungegn-api.azurewebsites.net/swagger/index.html)。本次保留了完整 OpenAPI、国家集合、首都集合、城市搜索返回表、M49 原 HTML，以及 35 个新实体的首都详细记录。新实体之一的 cityID20 已在前序查询中完整保存，后续直接复用；未再次读取它。cityID70 则作为全表完整性异常单独查证。

| 官方原件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| `OPENAPI_V1.json` | 29,813 | `7574de874dfa8bd1e243fef865a5469ed52302aed31b8ab73c7d6767ac1ffaf9` |
| `ALL_COUNTRIES.json` | 227,632 | `56d6d58223207b3769533b87afac0426749c8e3c9990d4a803cfc1a3d79f1be4` |
| `ALL_CAPITALS.json` | 253,919 | `3b5164b7616d6e5a0740012876c11b12883010fa1037e87582a620b2abcfdd9c` |
| `CITY_ROWS_ALL_PAGE1.json` | 1,104,312 | `7fb87a0b2eb832808826210b7d5fd5ac0bf731435f17ef6029cac7469f1d5645` |
| `M49_CURRENT.html` | 2,051,368 | `4d5cabcb10ad9ef184553b5e64c0a34ba8deeb20dab2e02cd0be3599b93bb01d` |

原接口分别为 `API/GetAllCountries`、`API/GetAllCities/GetAllCapitals` 和 `API/GetCitiesWithSearch/10000/1/country/%20`。最后一个请求沿官方文档所列搜索接口取回 3,406 条记录，每条 `total` 都为 3,406，cityID 无重复；它不是通过页面截断列表推测的总数。完整来源 URL、响应身份和成本在 [传输投影](analysis_v1/TRANSPORT_RECEIPT_PROJECTION.json)，所有原字身份在 [来源清单](analysis_v1/SOURCE_IDENTITIES.json)。

OpenAPI 的 `v1` 是**接口版本**，不是一个带发布日期的数据集版本。国家和首都响应没有可用的全库 edition/as-of 字段，核心响应也未给出可作为不可变版本的 ETag。此次固定的是每个完整 HTTP body 的大小和 SHA；多个 GET 不构成数据库的原子快照。

客户端任务日期基准为 2026-12-20，而保留响应的 HTTP `Date` 显示 2026-12-22。这一差异完整保留，不能把服务器头伪写成客户端日期，不能把 HTTP 时间当作记录更新时间，也不能声称得到“截至 20 日”的不可变历史快照。用于具体纠错的赤道几内亚文件落款 2026-01-02、图瓦卢文件标为 2026 年 7 月；其事件/版本日期另列。

[UNGEGN 2025 年官方进展报告](https://unstats.un.org/unsd/ungegn/sessions/4th_session_2025/documents/GEGN.2_2025_21_CRP21_item5b.pdf) 讨论了扩充范围及覆盖、质量问题。不能把报告中的目标数量替代实际 API 内容。此次 live 返回为 193 国家、193 首都 feature，但后者只对应 192 个国家：Bolivia 有两个 feature，Israel 的额外 capital=true 行 cityID70 没有名称记录，未进入首都 feature 集。这个全局缺口不影响本次 35 个新实体的一对一连接，但说明“193 个首都 feature”不等于“193 国各一条完整答案”。

## 2. 排除依据是实体，不是名字是否看起来不同

原排除集合来自已保留作者 `CAPITAL` 字面表及完全相同的 V2/V3 train16、dev30、test114 三分表，并集 160；来源盘点 SHA 为 `aead6c75da6146f4f106b437a98f9e9662bc710dccfe6b399796a1bd2a2485a5`。本轮没有把旧 dev30 留作候补。

自动匹配只接受官方国家别名经明确规范化后指向唯一 M49 的情形，共 149 项。其余 11 项在 [人工实体映射](MANUAL_ENTITY_CROSSWALK_REVIEW.json) 中逐项列明：常用简称/外名包括 Ivory Coast、Laos、North/South Korea、Russia、Syria、United Kingdom、United States、Venezuela；另外两个旧实体位于本次 193 国接口范围之外。该表是研究映射，不冒称 API 原本就刊登了这些英文别名。

[M49 官方表及 FAQ](https://unstats.un.org/unsd/methodology/m49/) 提供三位统计标识及 ISO3。Taiwan 的 158 仅按 FAQ 的统计区域规则保守排除，不据此作政治地位判断；Vatican City 对齐 VAT/336 的统计范围也不表示 Holy See 与 Vatican City State 在法律上完全相同。两者都不在本次 member-country 接口内，所以没有被“改名”后重新加入新样本。剩余 158 个旧实体与接口内 M49 完全相交。

| 步骤 | 实际数量 |
| --- | ---: |
| 完整旧作者来源实体 | 160 |
| 唯一官方别名规范化匹配 / 显式人工映射 | 149 / 11 |
| 旧实体在本次 193 国接口之内 / 之外 | 158 / 2 |
| 接口内排除后的新实体 | **35** |
| 其中有唯一 joined capital 行和 English 名称记录 | **35** |
| 已发现须处理的原表答案问题 | 5 |
| 不修订原表、保守暂留 | **30** |
| 四项明确修订并排除 520 后的条件性提案 | **34** |

完整 160 项 crosswalk、每一匹配 witness 的 JSON pointer、35 国的 M49/ISO3/cityID、详细记录 SHA 和全部名称记录均在本地 `analysis_v1/`；不只保存总数。检查读取了已保存原字，2,192 项结构/身份断言全部通过，源审计实际 CPU 1.489423477 s、wall 1.527048108 s。**这些断言不是 2,192 次模型实验，也不是对每一事实当前性的独立外部证实。** 原结果 168,348 B，SHA `9cf8befc45afea9109c38b02e87e01e2bfafcc1e6f2a86b2db494b6a418cdb9e`。

## 3. 五项不能被名字规范化掩盖的问题

| M49 / 实体 | 原 UNGEGN 英文记录 | 官方交叉核对与处理 |
| --- | --- | --- |
| 226 / Equatorial Guinea | Malabo，cityID62 | [政府 2026-01-02 法令](https://www.guineaecuatorialpress.com/index.php/noticias/decreto_ley_por_el_que_se_declara_la_ciudad_de_la_paz_djibloho_capital_de_la_republica_de_guinea_ecuatorial) 指定 Ciudad de la Paz。需单独的数据时效修订，不能把新旧两城当等价别名。 |
| 296 / Kiribati | Bairiki，cityID131 | [文化与内政部页面](https://mcia.gov.ki/tuc-council) 把 Tarawa Teinainano / South Tarawa 作为首都，并把 Bairiki 列为其 ward。是地理层级区别，条件性提案采用 South Tarawa。 |
| 520 / Naoero / Nauru | Yaren，cityID243 | M49 本次取回标签为 Naoero，UNGEGN 仍为 Nauru，实体 ID 不变；[澳大利亚官方概况](https://cove.army.gov.au/article/kyr-nauru-information) 区分无首都城市与 Yaren 政府办公地。条件性提案排除这一不带角色限定的题目。 |
| 585 / Palau | Melekeok，cityID126 | [帕劳政府会务页面](https://55piflm.gov.pw/about) 指定 Ngerulmud。条件性提案用该名称，但不能将旧 Melekeok 的 cityID126 假装成新城市标识。 |
| 798 / Tuvalu | Fongafale；另有 English endonym Funafuti | [政府 2026 年机场环境方案](https://finance.gov.tv/wp-content/uploads/2026/08/TuSRAP-PESMP_RevE_July2026.pdf) 第 34 个 PDF 页区分整个 Funafuti 首都环礁与 Fongafale 岛。条件性提案采用 Funafuti，保留原 English nameId5221 / variant nameId3243 的差异。 |

四份主要纠错原件均完整取回，包括 12,413,412 B 的图瓦卢 PDF。Naoero/Nauru 的澳方 HTML 直取返回 403，两份 Eswatini 政府 HTML 直取返回 503，均完整保留失败回执，没有当作成功；对应网页由正常浏览工具取得的文本另存 `BROWSER_PRIMARY_VIEWS.json`，明确不是原始 HTML。Eswatini 官方资料仍把 Mbabane 称为首都；Parliament 位于 Lobamba 的事实单独记录，不把议会所在地自动转成同一首都的拼写别名。

所有名称记录都保留语言、type、source、nameId 和原始字段。详细 API 的子 alias 中 `cityID/crM49/geoId` 有占位 0，身份必须经其外层已核对的 cityID/M49 绑定，不能把 0 当真实 ID。English 标签之间也可能指不同地理层级；保留别名不等于将它们全部加入评分器接受集合。普通大小写、标点或变音规范化无法修正一个城市被写成州/岛屿的问题。

## 4. 32 项问题的准确回答

**作为实体集合，35 足够；作为原字不动、已经排除已知当前语义冲突的题组，只有 30，不够。** 四项官方依据允许在读新模型输出前提出独立的数据修订，得到 34 项；这不是改候选，更不是在看到新预测后扩充答案集合。

按照此前静态方案规定的三位 M49 升序、取前 32 规则，条件性预览为：

`028, 090, 108, 132, 140, 174, 178, 180, 212, 226, 262, 270, 296, 308, 426, 462, 480, 548, 583, 584, 585, 624, 626, 659, 662, 670, 678, 690, 702, 728, 748, 776`。

剩余 798、882 仅因顺序未入这份预览；没有使用答案长度、旧得分或任何新预测选择它们。原始 35、保守 30、条件性 34 和预览 32 四个集合分别留存，没有覆写为同一结果。外部纠错城市缺少已验证的 UNGEGN 新 cityID 时，保留官方文档 SHA 与明确文字定位，字段为未知；不挪用旧城市 ID。

正式冻结仍须由根节点合并已知完整曝光记录、明确采用哪个数据版本及答案语义，并完成固定 tokenizer 的长度/提示边界检查和科学来源合同。原 E3 参数仍为 `7f03680a8a0df0ee91f5879b36d06cbc2c784bf6905e9e29b3093ff0ffbd817c`，没有选择新权重；Adam 的具体不透明端点 pin 由根节点持有，本支不通过读取 C 质量补选。这里只证明相对于已核 160 来源实体的集合排除，不能声称这些知识从未进入基础模型或编辑器预训练。

## 5. 许可与交付范围

OpenAPI `info` 只有 title/version，没有 license 字段。本次没有找到可绑定到这份 UNGEGN 数据库的明确开放再分发许可。[联合国通用网站条款](https://www.un.org/en/about-us/terms-of-use/) 与 [版权页面](https://www.un.org/en/about-us/copyright) 对材料复用设有范围和条件，不能因接口公开可读就写成 CC 或 public domain。这是来源许可核实结果，不是对特定使用作法律判断。

因此本轮保留完整原始来源供审阅，但拟公开白名单仅包含自己的方法、推导、分析报告、数量结果、身份/请求投影和许可状态；不把全部第三方原表、网页、PDF 或完整别名表自动推入 Git。数据级再分发状态单列开放，不能悄悄用原表生成一个声称无许可约束的公开 benchmark。Library 已知 quota 失败，本轮未再次调用保存，也未删除或替换任何现有文件。

## 6. 真实成本与后继边界

本轮原始文件取得共 56 次 logical GET，53 成功、3 明确 HTTP 失败，成功 body 共 17,816,963 B。批次逐请求 wall 之和为 255.751862516 s，包含并发重叠，不能当总 elapsed；首次 GET wall 未测。重定向实际 hop、失败 body、header 字节和浏览工具费用没有完整计量，分别保留未知，不写成零。所有已完整文件复用原字，没有为凑成功重复获取。

模型调用、编辑器提案和训练调用均为 0。本轮静态 [SwiGLU 推导](SWIGLU_FIXED_INPUT_BOOLEAN_BRIDGE_ZH.md) 给出七项精确局部干预、秩/范数边界和跨位置反例；不会把 D8 的三阶正确数直接解释成单元的三阶向量。原 D8 全八臂、Arrow 退化、既有端点和全部失败费用保持不变。

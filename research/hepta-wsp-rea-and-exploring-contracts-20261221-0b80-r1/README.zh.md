# REA 与 Exploring WSP：原始来源、可迁移合同与复现边界

本包是只读来源核查和方法合同设计。没有执行模型、训练、优化、推理、REA 模型端口或新的权重编辑。

## 本次新增结论

- **REA**：固定官方 `morluto/rea@70d8c2d7903403051cc4e61c282bcb37624488f7`，逐源核对模型工件身份、张量存储资格、读取覆盖和部分失败记录。其已核模型端口明确不解释张量值及行为。报告提出与 Hepta 对应的六份合同，并给出预声明联合编辑组的四臂比较及回滚规则；这些是设计建议，未冒称已存在接口。
- **Exploring WSP**：原始版本为 `arXiv:2611.09382v1`（2026-11-06），不是 12 月 21 日新版本。固定官方树仅发布一份 PDF。报告区分作者头条结果、推理预算、成功请求计数、候选保留和缺失的完整复现输入；没有用猜测的每题样本数或环境重放模型。

## 阅读顺序

1. [REA_Hepta_Transfer_Contract_ZH.md](REA_Hepta_Transfer_Contract_ZH.md)：源码所证明的接口范围、六份拟议合同、联合故障的有限探索规则、六模块定位问题。
2. [Exploring_WSP_Primary_Audit_ZH.md](Exploring_WSP_Primary_Audit_ZH.md)：版本、原报告条件、推理公平性、发布树与可复现缺口。
3. `rea/SOURCE_MANIFEST.json` 和 `exploring/PUBLICATION_INVENTORY.json`：固定身份与查询范围。

REA 原始 MIT 源与 LICENSE 原字保留。没有复制整篇 Exploring 论文或把论文表格计作本次实验。原 Pocket4 552 FAILED、已曝光开发集合、既有负结果和未知任务状态均不因本报告改变。

## 工件身份与成本

`MANIFEST.json` 列出除其自身以外的全部交付文件及 SHA256/Git blob SHA。所有源码阅读和身份比较均为静态审查；模型、encoder、Actor、DP、梯度、拟合、随机世界生成和生产修改次数为 0。静态阅读和工具传输仍有实际成本，本包不宣称零总成本。

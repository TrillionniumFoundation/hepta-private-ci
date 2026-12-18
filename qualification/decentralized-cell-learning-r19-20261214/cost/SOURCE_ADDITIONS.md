# R19 补充来源绑定

本页只补充主来源表的执行证据与发布布局；不修改已冻结旧报告、数据或协议。

## R17 HIA 的独立证明与有限执行范围

THEORY 第 3、7 节提及的实际 HIA 范围来自下列已完成原件，本次只读核对：

| 原路径 | 字节 | SHA256 |
| --- | ---: | --- |
| r17_hia_gate/README.zh-CN.md | 9355 | 4774abd80fedc5ad439c36526a42c5295d638d709886bf9e6e66d6ff8e062894 |
| r17_hia_gate/results/resource_diagnostic_analysis.json | 3922 | c0efc49df4c69ab8673d496c93b9541ae9cf132512bcc9541d963f057b5b87d3 |

原件记录 Core admission 与 encoding check 通过；独立 lowering refinement 因
int.mul.checked 超出已装 Safe Core 支持而 unsupported。另行冻结的 256 MiB
诊断覆盖 128 输入，21 接受／107 拒绝、两原生加两参考 VM 共 512 个逐例值相等。
旧 64 MiB 的 reference VM fault 仍保留，不能把它解释为机器码算错，也不能把
新有限成功改写为全输入独立 lowering 证明。

这里没有新 HIA 操作，没有重交 conservative UNKNOWN，没有采用 native artifact。
R19 成本合同只能使用实际已有的保证；选择较弱合同须同时约束对照，不能在成本
比较时临时放宽某一臂。

## 六份历史数值输入的发布身份

INPUTS.json 绑定每份原 SHA256、原工作树路径、固定 Git ref 和发布路径；
PUBLISHED_INPUT_MAP.json 用于在完整 checkout 上复核。精确 ref 如下：

- R17 fast：3dad9d9e41a6a80ea1a029e268b8bb7141061d41，
  qualification/decentralized-cell-learning-r17-20261214/fast/results/results.json，
  Git blob 2e70d5209b77cef0d74c2d9b2af909ea8714fa09。
- R17 Direct 两份独立分析：f223871b6cc767ee04fb70d2653eef5f101117fe，
  qualification/decentralized-cell-learning-r17-20261214/direct/results/。
- R18 sparse 与 gate：00f6562501efce2bf0a92b6a3df3fd78d3d4475f，
  qualification/decentralized-cell-learning-r18-20261214/。

发布路径由 root 给出，提取执行使用离线前后均按原 SHA 核验的同一实际 JSON。
即便路径布局将来移动，只要六份内容的原 SHA 不变，映射可以调整，分析不会重训。

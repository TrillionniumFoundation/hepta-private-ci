# 新七行 operator / T 实际公共来源独立追加审阅

## 结论与本次边界

正式 operator 已冻结并实际完成 gate、原件装配和 T，先前需要安装公开 `operator_source_review` 的阻断已经消失。应复用这些实际原件；本次没有安装、重冻或启动任何作业。旧 pending 报告保留原字，仍准确描述其较早观察时点。

本次完整读取并按公开 MANIFEST 核对 53 个公开成员，另保存 MANIFEST；包括五个正式 source 成员、source MF、完整公开控制、收据与两份私有请求的公开 pin。七个已有 normal 的 job、首次 launch、终态、完整 stdout/stderr 的 hex、text、offset、EOF、size 及 status 的 seen/stored/durable 字段一致。本地标准库元数据核对退出 0，stdout 161 B、stderr 0；共 447 个检查谓词，其中 `REVIEW.json` 收录的 446 个谓词先于其自身最终原字读回。它们是文件/元数据检查数，不是科学实验数。

本次没有打开私有 descriptor、payload、operator packet、含其正文的请求 stdin、目标档案或任何媒体/权重；没有导入或调用候选，没有 H、Git、模型、codec、native、评分或新目标调用。T 两档的完整成员验证由保存的 source-run receipt 和后续 admission 证明其原执行结果，本审计没有把这些声明冒称为自己又读取了私有 ZIP 全部字节。

## 可复用的精确身份

| 对象 | 字节 | SHA256 |
|---|---:|---|
| 正式 operator SOURCE_MANIFEST | 634 | `b93054e0c6945beb8415ae8da9928ec5b589dab060e641dc3727ef41831535db` |
| 正式 RELEASE_PLAN | 6375 | `8f0cd1856a7da4f763019bcfac5c083acb5881d908389b26df60d99dce27b507` |
| 原公开 operator review | 2005 | `9bf279657c62d51a0317195cf6b13edb8e628ce91de5638dbb87e515564340dc` |
| 实际 gate RESULT | 10700 | `a93ffc21b43cfc66cdd4d6d86c77bfd21279e5b3e23af350dd227eb7858ca358` |
| 实际 assembly RESULT | 1072 | `ef6aad1d303c8443bbc6c3cc1a3f6e46396fe390358c8e6ed35c5dd2e26a7671` |
| 实际 T binding | 2247 | `b5c7a284c0e827110c7c22c626432f978565a419d50475a0bb6c21ca07ebb9c5` |

正式 source 根为 `/home/qian-qi/work/ndu-n7-target-operator-93254713-v1/source`。四个原已审源码逐字不变，第五成员是实际 `RELEASE_PLAN.json`；不能用较早四源码 review manifest 代替这个正式 MF。

实际 `FREEZE_INPUT.operator_source_review` 为：

```json
{"path":"/home/qian-qi/work/ndu-n7-target-controls-independent-review-93254713-20261227-v3/REVIEW.json","bytes":2005,"sha256":"9bf279657c62d51a0317195cf6b13edb8e628ce91de5638dbb87e515564340dc"}
```

公开本机原件在 `public_originals/reviews/T_CONTROLS_REVIEW.json`；原外部文件在 `/workspace/scratch/93254713cb3c/hepta-private-ci/experiments/multimodal_output_portfolio/n7_target_controls_source_v3_20261227_9325/REVIEW.json`。拟议我方新 ROG 副本未创建，不再是执行前提。`OPERATOR_REVIEW_REUSE.json` 明确取消重复安装建议。

## 实际顺序与证据层次

| 步骤 | 原 job | stdout / stderr | 观察结果 |
|---|---|---:|---|
| 正式 source freeze | `1a2b90be4b8-49c7-dec` | 1520 / 0 | succeeded 0 |
| 两入口零数值资格 | `1a2b90d4a23-49c7-dfe` | 262 / 0 | succeeded 0 |
| 完整目标前 gate | `1a2b90ef28f-49c7-e1a` | 258 / 0 | succeeded 0 |
| 35 返回装配 | `1a2b910093f-49c7-e32` | 265 / 0 | succeeded 0 |
| 原 T 控制准备 | `1a2b910d6ea-49c7-e45` | 4195 / 0 | succeeded 0 |
| 原 T 安装 | `1a2b9118b12-49c7-e50` | 264 / 0 | succeeded 0 |
| T 后完整准入 | `1a2b9128851-49c7-e68` | 2433 / 0 | succeeded 0 |

保存的前一步成功终态观察时间均早于下一步 START 的创建时间；更早的真实 G、R、G/R 最终准入、S V2 源冻结和零科学资格也都早于本次 operator freeze。`at_unix_ms` 是终态观察时间，不冒充精确完成时间。全部原毫秒整数由 Python JSON 整数保留，没有经过 JS Number 再编码。

正式 plan 同时绑定新 G/R 的 1120 payload 准入、七行原公开 collect、S V2 MF `b5d505…`、S 源审/资格、operator review 与七个事先公开 descriptor commitments。完整读取的 gate 源在任何目标读取前再次准入精确 G/R 与 R 的原 G input，核完整 S 源和七行对应关系。保存 gate 的 35 个请求元数据恰为先七 descriptor、再逐行四 payload，路径与同一 plan 完全一致。

公开 assembly RESULT 保留 35 source calls / 35 whole returns、7 descriptor / 28 payload、零 decode/score/encoder/model；并明确绑定上述 gate 与 plan identity `2cff1d4ba72cbbc7b7433d29d367d02e856d5004667edc08520bc5cfced90f1d`。其私有原返回及每个请求的实际时间/正文没有被本审计打开，故“实际 35 个私有工具原件逐一独审”不在本报告范围。目标前的因果依据是已审固定 reader/assembler、保存的 gate/assembly 正常链与其明确 pin，不是对全局历史目标访问作无证据否定。

T 的四份公开 normal 原字均与 `TARGET_RELEASE_BINDING` 的 bytes/SHA 严格相同；实际 stdout、science receipt 和 outer receipt 的两档身份一致。保存 source-run 验证称 science 51 成员、control 252 成员均完整核 SHA/CRC/EOF。本审计仅复核这些已保存 verifier 返回及正常链，未重读私有档案。

有一项必须保留的原字层区别：公开 assembly 的 START/STATUS/LOGS 包装序列化，和 T publication 中另行保存的 OPERATOR_NORMAL 包装有不同原 SHA；本审计不把二者误记为同一字节文件。T publication 明确 pin 其私有控制副本；公开副本用于核相同实际 job 的可见运行状态，私有 REQUEST 只以 pin 交付。完整私人正文没有被公开副本替代。

## S 当前快照，不提前给分数结论

根代理独立 H 原观察已同字纳入 `score_normal_snapshot/`：旧四臂 S `1a2b913a18f-49c7-e7f` succeeded 0，完整 266 / 0；新 joint/Direct S `1a2b9143004-49c7-e91` 当时仍 running、两流 0。不会把 systemd 的中途 `Result=success` 或本地 STATUS 文稿的“已执行”变成完成通过。

旧 S 和新 S 是不同正常作业、源码和比较范围。旧四臂结果不能代替新 24+16 分支、1120 payload 的评分。后续仅在已有公开结果到位后核新/旧 S 的完整评分、读回、同一行费用、固定 Direct mask15 与参与者权重；不重算科学，不重启任何作业。

原 partial 包 `public_target_release_actual_v1/OPERATOR` 的路径拼装失败由 PACKAGING_HISTORY 原字保留，本次未读取这个 partial 文件。该打包失败不等于科学重跑，也不改实际 source 或作业状态。

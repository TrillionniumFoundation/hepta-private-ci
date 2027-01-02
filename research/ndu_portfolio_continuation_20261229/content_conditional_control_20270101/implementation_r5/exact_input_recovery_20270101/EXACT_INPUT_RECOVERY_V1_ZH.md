# R5 原始输入恢复：6/17 原件已保全，11 件尚未定位

本报告对应科学源码冻结 `d21d06dd8e0566665b39b7b80226b746db402a0b6934236b199a42dd4c6830b8` 的原始 17 件输入（859,559 字节）。本轮只读取已经保存的材料、恢复原字节并校验身份，没有执行模型、逆求解、owner、H/SSH 或旧云任务。R5 尚未因本次恢复获得执行准入。

## 已恢复的精确原件

本轮在此前已保存的两个图像资产之外，新增恢复三个原始 JSON 清单和训练银行，累计 6 件、325,647 字节。所有文件均重新按 R5 `INPUT_SPEC_REFERENCE.json` 比较字节数和 SHA-256；没有重新生成媒体、重新训练权重、重算损失或重新序列化银行。

| R5 逻辑路径 | 字节数 | 原件来源 |
|---|---:|---|
| `policy/model_assets/DATA_MANIFEST.json` | 2,858 | 固定 Git 原件 `9ae4d90f737a02c54b439cddded1a73df24e6bf8` |
| `policy/model_assets/SEALED_SELECTION.json` | 1,801 | 固定 Git 原件 `8ccfd00fd73dba6a17c91cbf423cd972148878ba` |
| `policy/model_assets/VIDEO_INPUT_MANIFEST.json` | 2,171 | 固定 Git 原件 `dc8038eb2d00d211790fb9bf1daa214cc89972e6` |
| `policy/model_assets/image.config.json` | 1,267 | 此前保存的原始 speech 输入 ZIP 中的同名图像资产 |
| `policy/model_assets/image.pt` | 282,357 | 此前保存的原始 speech 输入 ZIP 中的同名图像资产 |
| `train_bank.json` | 35,193 | 历史工具响应保存的原始 `files[0].text` |

三份 Git 原件绑定提交 `1eae859c89457baaaa51ecaa8a1913b37c08a3ee`。完整路径、blob、逐件 SHA-256 和恢复来源见同目录 `EXACT_INPUT_RECOVERY_LEDGER_V1.json`。两个图像资产再次从此前完整校验的 speech 原输入 ZIP 读取，只采用与 R5 精确匹配的两件；没有把该 speech 实验的其余输入当作 R5 输入。

训练银行的 35,193 字节直接来自另一审阅代理此前保存的原工具回执。先核其原 SHA `146a33b838aa7f639e7778a4d2f8e22a4e1c61116c4d8781cf15558be5db63b0`，再按原字节复制并再次校验。银行原文含配对损失，保留在私有输入包中，本报告和 Git 账本不包含这些行。

## 尚未定位的 11 件

| R5 逻辑路径 | 原字节数 |
|---|---:|
| `policy/IMAGE.test.u8` | 4,704 |
| `policy/IMAGE.train.u8` | 16,464 |
| `policy/IMAGE.validation.u8` | 5,488 |
| `policy/PAST.test.u8` | 73,728 |
| `policy/PAST.train.u8` | 258,048 |
| `policy/PAST.validation.u8` | 86,016 |
| `policy/POLICY_MANIFEST.json` | 46,960 |
| `policy/model_assets/CONTEXT_MANIFEST.json` | 2,726 |
| `policy/model_assets/INPUT_MANIFEST.json` | 2,427 |
| `policy/model_assets/ORIGINAL_THREE_INPUT_MANIFEST.json` | 4,038 |
| `policy/model_assets/video.pt` | 33,313 |

这些文件共 533,912 字节。逐件原 SHA-256 已列入账本；本轮没有更换任何 pin。`POLICY_MANIFEST`、上下文清单、输入清单、三模态原始清单以及视频权重仍缺原字节，六份 capture 派生媒体文件也尚未找到可用的已保存载体。已有远端路径或哈希声明只能证明预期身份，不能代替文件内容。

## 已检查的范围及限制

检查了本任务 private continuation 的 version 5（重点 round 2–5），R5 私有 wrapper 包、R4 公开原件包、历史完整 ZIP 的独立检查索引，以及 `LOCAL_7UNIT_STRICT_AUDIT_V1.json` 和 `BANK_COHORT2_METADATA_STDOUT_V1.json` 等明确相关材料。最后一个文件及其 543,180 字节 metadata 原件给出了 4,038 字节原输入清单的身份，但没有提供该清单的原字节。历史 speech ZIP 索引描述 14 份 speech 输入及 15 份旧训练张量；没有为本次恢复去下载不相关的历史训练张量。

对固定提交下十个相关 Git 子树检查了 2,465 个树条目，均未被 API 截断；这是路径、大小和身份的范围清点，不能称为逐行审计 2,465 个文件。三个 JSON 的完整原字节经读取后与 R5 pin 精确匹配。其余候选的保留清单给出了位置和摘要。一个被清单明确标为未发布的私有归档 Git 身份只查询一次，返回 404；没有据此启动 H/SSH 或探测其他对象。

Library 查询限定在本任务相关关键词、精确标题和身份。部分查询返回零结果，不能由此断言 Library 中不存在相关载体。本报告的结论是“在已检查且可访问的载体中，仍有 11 件原字节尚未定位”，并不等同于这些字节不可恢复。

## 持久化和后续准入

六件原输入与恢复清单已保存为私有 `R5_D21D06DD_EXACT_INPUTS_PARTIAL_6_OF_17_288d085a.private.zip`：272,767 字节、7 个成员，SHA-256 `63276e5d02f6ab0c70e38658666fa65a3838235fba6b260b25eaff34e76f1370`。ZIP CRC、每件原 SHA、保存后的文件身份及 Library 版本属性均已核验；原科学输入内容没有发布到 Git。

这是一个明确标注为 **6/17** 的部分恢复包。R5 科学执行继续受全部 17 件原 pin 的完整准入约束；不得用同形状数据、其他 checkpoint、元数据重建或新采集样本填补缺件。既有源码冻结、原科学结果和 once 运行状态均保持原样。

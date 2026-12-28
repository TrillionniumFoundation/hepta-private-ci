# 同一 episode 账户与 HIA 数值端口：38 文件续接归档

## 已完成的源码发布

生产分支为 `research/ndu-f32-encoder-joint-main-a09-282018-v1`，本批头为 [d6473aee54ef87f1ec191b66015b4e4e5a70b857](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d6473aee54ef87f1ec191b66015b4e4e5a70b857)。
原生产父为 `4f9fd71ab0332fe3efbc3e65098719ec19a8b9c6`。13 个提交实际变更 29 文件，另 9 个审核文件与父相同。
各提交实际变更少于 500 行，最大 499；29 个发布源码已按不可变提交全文回读。
图准备、counted 菜单、偏好操作和输出执行绑定到同一私有 episode 账户，保留已完成工作、错误与回调失败前缀。
HIA 数值端口保留原 checked Q48 协议及完整回包校验。源码审查不替代真实 owner、物理费用或模型质量准入。

## 原实际资格与此次续接

原固定 38 文件的 TEST 结果是 **343 passed、1 skipped fixture**，原生桥接是 **6 次 HIA 调用**。
新目录续接顺序为 PREPARE → FIX → FMT → CAPTURE；原 TEST 与 native 资格未重跑。
四个阶段全部有原 request、lossless identity、权威终态、完整 stdout/stderr 与 EOF。
FIX stderr 已全文阅读，包含原依赖 patch 提示与 dead-code 警告，无 Fixed 诊断。
完整合并 FIX/FMT 差异为 142317 B，26 文件，+1447/−616，已逐字审查。
没有 after-FIX/before-FMT 源快照，因此不把合并差异逐字归因到单一阶段。
**未执行 post-FMT TEST**；旧 ELF 或旧 native witness 没有被当作当前目录重新物理检查。

## 原始输出与源码还原

`ARCHIVE.json` 列出 23 个原始资产的准确 bytes、SHA256、原 Git blob（如有）及有序分片。
`objects/*.b64` 保存原始字节；每个文件小于 512000 B，不是改写后的实验结果。
严格解码各片并依顺序拼接；不能添加分隔符，也不能先重新序列化 JSON。
`restore_archive.py NEW_DIRECTORY` 在全部内容核验后创建全新目录，不覆盖已有目录。
该还原程序作为交付工具提供，本轮未执行；原件、分片与完整 SHA 已由 Root 直接核对。

原资产包括批准 source bundle、PREPARE 原包、FIX/FMT/CAPTURE 原包、完整 source capture、完整 tracked manifest、107 页 binary-read 原包、原索引和先前接受记录。
生产发布 receipt 和 Root 执行过的五段审查体一并保留。job fingerprint 等大整数必须无损解析。
原 PREPARE 引用的个别 Git 命令日志未全部独立回传，原路径及 pin 保留；不宣称该额外日志集合已完整复制。

## Root 独立检查

| 范围 | 检查数 | 含义 |
| --- | ---: | --- |
| 执行前 source/request | 114 | 冻结输入、调用范围、预算和父源 |
| 最终 source capture | 474 | 38 源全文、固定文件、状态、正反差异 |
| FIX/FMT/CAPTURE 原 H | 27 | request、无损身份、终态和完整流 |
| PREPARE 原 H | 28 | 原请求、6 页 stdout、终态和先后关系 |
| 完整归档 | 189 | 82 manifest 页、25 capture 页、完整 manifest 及 52 个来源接合 |

后四项合计 **718**，是来源与内容一致性检查，不能计作 718 个程序测试或模型实验。
完整 manifest 有 22103 唯一路径，22102 普通文件、1 符号链接，payload 合计 375105035 B。
host PREPARE 实际执行跟踪文件字节与 Git object 校验；Root 回传并检查完整 5334688 B manifest 和全部声明源。
Root 未重传 375 MB 全 payload；目录清单及字节审计也不等于全部仓库内容的语义审计。
原 `ROOT_ACCEPTANCE_BEFORE_ARCHIVE.json` 保留当时 manifest 尚在传输的状态，后续 28+189 项另存 `ROOT_ARCHIVE_COMPLETION.json`。

## 边界

该批已推送生产分支并全文回读；不声称 main 合并、CI 通过、自然多模态收益、全模型训练闭环或物理加速。
包含 unwind、adaptive counts、trusted shape、augmented cohort 的后继 52 文件独立绑定及验证，不从本归档继承后继测试结果。

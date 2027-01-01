# HIA finite12 serial2：保留评估失败及完整交付

原 serial2 的 context、candidate、core verification 和 native emission 成功。唯一 evaluator worker 随后超时，退出码 124；完整 stdout、stderr 均为空。本目录保留这一结果，不将其写成科学比较通过或 adoption 完成。

## 源码与执行范围

source/ 保存原 28 件已接受 serial2 源码和原执行授权。serial1 源码、客户端解析失败及更早的 prepare 窗口仍保留在原目录。本次发表没有新增 prepare、oracle、artifact registration、科学执行或重试。

实际 VM／native 入口调用数仍未知；原计划的 24 次 reference 和 24 次 native 不能转记为实测。超时运行未发行 measurement、完整 cost ledger，也未进入独立 postcheck。Core admission 和 native emission 本身不证明 native 行为正确。

## 完整的合同内原件

原公开 ZIP 为 1,914,478 B，SHA256 为 6110aa19993dc68a02741b3262ef97590361d1cc3c19c4bc307ffb480bd21f58。145 个成员共展开 6,392,776 B。它已经保存在 Library；本目录通过 actual_v1/PUBLIC_ZIP_CARRIER_V1.json 和八个有序 base64 分块保留同一 ZIP 的完整字节，未重新压缩。逐块解码并核长度／SHA256，按 offset 拼接后再核完整 ZIP SHA256。RETENTION_MANIFEST.json 是原成员清单。

public_journal/ 另保留 18 个原 NDJSON 块及最终 carrier。ROOT 已从十页原件独立重建九个合同枚举 artifact，并核对 126 个公开 frame。candidate diagnostics 间接引用的 source_map 不在冻结 collector 内，仍未收取；九个枚举角色完成不能改称全部传递引用均完成。

77 条私有原响应保存在 Library 的两个二进制分块、manifest 和最终交付 receipt 中。Git 不含私有 payload 或 launch nonce。原 delivery receipt 记录最先四项保存；FINAL_LIBRARY_IDENTITY_V1.json 与 ROOT 接受记录补足最终 receipt 以及五个已确认 Library 身份。原 pending 状态字段保持不变。

## 资源选择及限制

原 HIA 执行沿已经绑定的 x230 安装 profile，复用本任务四个 artifact 和十二份参考，保持既定 backend／源码合同。这不表示 Colab 或 Kaggle 永久不可用。后续 Active455 的一次实际 CPU 路由观察中，六个候选均不 ready：三个 Colab 记录由其他请求占用，三个 Kaggle 返回 HTTP_ERROR 并有占用记录。没有释放这些 reservation 或接管他任务 runtime。该后续观察不会倒填 HIA 当时的可用性，也不授权新 HIA 执行。

诊断说明只分析固定 Git 源快照的 deadline 结构。当前安装 worker 的逐成员来源尚未绑定，因此不能把该说明作为已安装运行超时的确定归因。

## 发表阶段的数据读取历史

第一次本地读取试图在一个 JSON 工具响应中返回整份 ZIP；数据进程退出 0，但响应被截断。原响应和两版读取源码保留在 publication_data_read/。随后改为八次有限读取，核验的是同一 ZIP；没有重跑准备、评估、native 或模型，也没有重置已关闭的原 HIA 收取窗口。

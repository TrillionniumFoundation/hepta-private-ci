# 全树结构与研发进度审计：恢复后版本

本目录原先未发布的审计文件在执行环境重连后丢失。当前报告为重新编写版本；结构清单、registry 与独立评分 / HIA 记录核对已重新实际执行，不能冒称恢复了旧文件的原始字节。来源说明见 [RECOVERY_PROVENANCE.json](RECOVERY_PROVENANCE.json)。

## 固定范围

早先完整 Git 树观察固定于 `aa7b639acd3b3708f004fc6ee0c9791af3797a39`：13,294 文件、183,107,767 blob 字节、6,896 Rust 文件、239 Cargo manifests，其中 hepta 前缀下 1,513 Rust 文件。原完整清单摘要为 `3897976e892970dfe6c4977dd57d0fcf5a683639d09eab0a586e4c15d440ddc4`。这些是保留的工具观察，不是已丢失原审计 JSON 的替代原件。

两条后续研究线已由主代理合并到 `da3f05d402d6946f52cc1aab73c442e5a0a50633`，当时树为 14,147 文件。重连后从已发布 `0e7efa3b065d373d460e8558f753dafd0a2a0b27` 重新盘点，实际为 **14,150 文件**。新的完整树摘要、根目录 / 扩展名计数、大小和实际 registry 输出均在 [REPOSITORY_AUDIT.json](REPOSITORY_AUDIT.json)。

`python3 scripts/hepta_module_registry.py --strict --pretty` 重新实际执行成功，53 个 Hepta Cargo crates 与 40 个 canonical modules 的归属仍对齐。结构一致性不等于全部模块实现正确，更不等于模型研究目标已经完成。

覆盖范围是完整文件结构清单，以及 NDU、generation completion / execution、worker、native profile、Agentd composition、online admission / scoring、两个后续研究分支与关键原件的专项阅读。没有逐行验证所有文件，没有运行全仓测试，也没有把文件数或测试数换算为科学结论。

## 当前能力与实质缺口

当前研究线已包括 completion solver、model-owned execution session、同步 worker、异步 AppServer 和独立 native generation CLI。把当前状态描述成“求解器尚未接 worker”已经过时。有限模型能在硬预算 / horizon 下比较 generation、refinement 和 completion，worker 保留实际请求、观测及成本绑定。

native profile 仍以结构字段存在、类型、非空及长度验证为主，同一字段 mask 下的不同内容质量可能合并为同一状态；这不足以承载完整的语义 continuation value。新增 opt-in 本地候选封存接口已经存在，但默认 CLI / Agentd / AppServer 未自动切换，异步 native_record 的停止接线仍独立待完成。

普通 Agentd intelligence 入口的 invocation-provider 安装与 generation 入口尚未形成统一产品闭环；不能仅移除 CLI 互斥选项就宣称完成 composition。真正四模态 encoder 初态、候选内容、跨模态一致性、预算和不确定性仍须进入同一状态 / 转移契约。

## 最新主线增量

原主线快照为 `2ac92f4bc93dca813b7954177371a08df951ebb1`，已推进实际 SequenceReader 参数 artifact、runtime、provider 及持久恢复接口。其执行仍是 CPU Q24 score-only，不包含 encoder 或 GPU decoder。

新观察主线 `e833fb60650dc4c79dd7c9b68e11ccc27fa62494` 又前进三个提交、九个路径：typed Unix 获取未消费的 V2 feature grants；精确 feature binding 与 non-consuming acquisition；已取得 Reader grants 的端到端使用和 persistent recovery 测试。相关提交和文件清单保存在 [CROSS_BRANCH_AUDIT.json](CROSS_BRANCH_AUDIT.json)。本审计没有运行这三项主线提交的测试，不能把源码含测试写成已通过。

这两类主线进展应与研究线的生成控制明确整合。尤其 feature、capture、local-candidate completion 共享 durable owner 时必须统一容量预留规则，不能用旧 helper 覆盖主线的新预留逻辑。

## 研究进度不能停留在旧结果

旧 online actor 恒 STOP 的结果已独立再现，但 adaptive 分支另有真实 96 次 constrained raw generation 和 288 次有限 guide 三臂生成及评分；有限条件生成训练、新参与者复核、递归算子理论、连续极限资格和 HIA 原生调用证据也已经存在。应从 [跨分支审计](CROSS_BRANCH_AUDIT_ZH.md) 的具体来源继续，避免重复实现或把旧失败扩展到所有后续方法。

已有 S32 微型四模态重建实训：827,123 个 F32 参数，包含 adapter / flow / policy 及 text、RGB、PCM、video 四个输出头。其已发生的训练不能被后续质量失败抹去；它尚未建立质量合格的通用联合生成或原始递归 NDU 的联合参数训练。

当前仍需解决：v4 原训练请求的历史效果 / checkpoint / 释放未知；质量合格的多模态共享状态生成与原始递归 NDU 联合参数训练；普通产品入口 composition；有内容质量意义的动态条件收益；独立新 cohort 的策略优势；旧 HIA artifact 的 unknown 读取；以及合并后最终 Rust 源的 scoped 测试门。最后一项已在原独立 Desktop checkout 启动新运行，结果应以本目录实际终态回执为准。

## 最终研究源测试的后续终态

本轮新 scoped suite 已完整通过：285 run、285 passed、1 skipped，源码与 Cargo.lock 前后身份不变，六页日志已完整收齐。此结果更新前文“运行中”的历史描述，且不覆盖后续 main e833 合并。见 [NATIVE_FINAL_SOURCE_GATE_ZH.md](NATIVE_FINAL_SOURCE_GATE_ZH.md)。

# Online Schur exact candidate V1

本目录是固定设计、23 维读出参数的在线数值实现候选。尚未执行任何新数值资格、求解或模型事件。SYNTAX_RECEIPT.json 仅记录 AST 解析及 Python compile-only，不导入或调用模块。

- source/online_schur_v1.py：不可变精确状态、成员和未正则化 moments、正权 rank-one／Woodbury、downdate、rebase、原 moments merge、四面重新选择。
- DESIGN_20261221_ZH.md：完整公式、prior 一次、坐标与生产边界。
- QUALIFICATION_PLAN_20261221_ZH.md：后续保存数据检查；没有执行入口或新 anchor 选择。
- COST_AND_SHAPES.json：维数、限额、分解／RHS 成本，不是运行计时。
- references/：两份原推导与两份独立复核，原字保存。
- SOURCE_MAP.json、SOURCE_FREEZE.json：全部来源与文件身份。

公开入口是 MomentShard.from_rows、OnlineSchur.from_shards、append、append_batch、remove、merge、rebase、audit_rebuild、faces。更新返回新对象，失败保持旧对象；候选没有发布／安装／采用权限。Problem 标签和成员 key 不能从不可信日志铸造来源授权。

严格 SPD 是本版本适用条件；不求解秩亏问题，不补 jitter。不使用已更改动态特征的旧 moments。没有 BP／吞吐／泛化或生产资格声明。

此候选与原共享 Schur V1 科学输出、V2 metadata 小修独立，不改其冻结文件或执行身份。

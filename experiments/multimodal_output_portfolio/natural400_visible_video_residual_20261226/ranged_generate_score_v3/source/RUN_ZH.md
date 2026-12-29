# V3 的单次正常执行合同

本包仍仅 source-only。root 完整审阅、真实 Git 发布并核对后，才可写实际授权和启动原模板。V2 的源、key、输出及首次 FAILED 原件不修改、不重用。

## 固定入口

- workspace：`/home/qian-qi/HeptaRuntimeTasks/ndu-natural400-range-generate-score-29c21622-20261226-v3`
- source：上述目录的 `source`
- output：上述目录的 `first_generate_score_v3`
- normal key：`ndu-natural400-range-generate-score-first-29c21622-20261226-v3`
- 外层：`/usr/bin/python3.12 -I -S -B source/execute_range_generate_score.py`
- child：已锁定实际 39 包环境的 Python，`-I -B`，不安装包或导入 foundation model。

参数仍为 `--source-manifest`、`--commit`、`--authorization`、`--inputs`、`--inputs-sha256`。发布授权 schema 是 `natural400.ranged-generate-score.authorization.v3`；source/plan/result/receipt 为显式 V3，input schema 保持 `natural400.ranged-generate-score.inputs.v2`。输入只有成功 recovered Encoder 和原 d891bc 完整 17 块 owner，不能增加目标、选择位或新参数。

## 已有来源与实际输入

实际 pure10 V2 已通过；成功 Encoder V2r4b 已独立接受。V3 仍在执行时逐项核原 source/MF、正常 status 与两流、旧 FAILED / 独立只读审计 / 新恢复成功、原 64 observed 与 64 F32 对、257 返回及最终 ACK。旧第 30 次 tower hook 缺口保持 null，不能从计划补造。

因此 root 可以按已接受的原 INPUT 字节建立 V3 输入文件；身份是否完全相同由实际文件 SHA 决定。所有 root-success flags 仍须是这次实际审阅授权，不由模板或代码作者预填。`ROOT_PUBLICATION_TEMPLATE.json` 中的 false / REQUIRED 不能通过。必须先 create-only 保存并完整读回实际 publication、input、request，移除两个非工具模板字段，才可正常启动一次。未知 START、失败或超时都不换 key 重试。

## 不变预算与目标开放边界

normal 450 s / 1 CPU / 3 GiB / nice 15；child work 与 CPU 300 s、wait 330 s、2 GiB；supervisor 启动 child 后降为 512 MiB。固定 16 rows、48 bundles、192 payload，调用 736+18r，0≤r≤16。无旧资格、模型或训练重跑。

只有 generation 全部 typed 返回及 192 bytes 的关闭、ACK、完整读回成功后才首次开放目标。scoring 只能消费这一次完整 generation。最终 child/outer/normal 和完整 ZIP 都成功之前，不采用任何部分评分。内部完整 return 与正常终态是不同证据；分组 append 不冒充旧逐调用 durable。

本版静态交接会提供单独的历史准入修复 diff、记录器接线 diff、完整 source manifest 和 AST/compile-only 记录。静态检查不替代一次真实运行，也没有重新执行 pure10。

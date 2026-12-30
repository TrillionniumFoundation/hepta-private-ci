# 同任务 critic 版本合同：52 案元数据资格

本目录发表一次实际完成的标准库资格：固定 8 个正例、44 个拒绝例共 52 条记录全部通过。结果的权限仍为 `DENY_ALL`，`external_receipt_truth_verified=false`。这证明本轮受限元数据函数在固定案例中的接纳、拒绝、版本与快照行为；没有训练 critic、重建模型输出库、调用模型或核验真实付费 owner 的事务。

唯一实际作业为 `1a2c630c1d2-49c7-1fbd5`，权威终态 succeeded / exit 0。原科学源、案例、异常门和输入均未在结果产生后改动；出版新增科学调用次数为 0。

## 原件入口

- [完整 QUALIFICATION.json](actual/results/QUALIFICATION.json)：34,572 B，SHA256 `8551e0f0cd5d5f753ff3692d4872760a025e816f431f4143496273ffc4dae32a`。
- [52 条完整 CASES.jsonl](actual/results/CASES.jsonl)：实际参数、结果或异常、前后 fixture 快照和逐条身份。
- [源码与输入前后身份](actual/results/IDENTITIES.json)、[实际资源观察](actual/results/RESOURCES.json)。
- [原只读摘要](actual/RESULT_SUMMARY_V1.json)、[安全运行回执](actual/ROG_RUN_RECEIPT_V1.json)和[根独立实际门](review/ROOT_ACTUAL_GATE_V1.json)。
- [精确调用参数](execution/ROG_INVOCATION_V1.json)、[执行前检查](execution/PREFLIGHT_V1.json)和[原源码门](review/ROOT_SOURCE_GATE_V1.json)。

全部 21 份源码/协议在 `frozen_repo/` 保持原相对目录，便于对应实际导入路径。其中 13 件原合同、文档和纯元数据依赖逐字继承，新增 7 个资格 Python 和一份预声明协议。原 [SOURCE_FREEZE_V1.json](lineage/SOURCE_FREEZE_V1.json) 与 [CORE_SOURCE_FREEZE_V1.json](lineage/dependencies/CORE_SOURCE_FREEZE_V1.json) 保留准备时的 SOURCE_ONLY 状态；本次实际运行由独立运行回执和实际报告证明，不倒改旧时间线。

## 合同的作用与限制

合同分别固定任务偏好、经验 law bank、critic 目标、critic artifact、版本 bundle、query 快照及版本转换关系。当前任务限定八槽、十个前加载计划的像素任务；profile 使用精确 binary64 字和整数费用。目标定义是 cell 经验 law 的 generation catalog 值，尚未加共同 setup 成本。

同任务比较要求精确相同的偏好和报价。改变允许的偏好参数或价格会得到另一任务身份；模型、bank、critic 的世代变化则由版本合同表达，不能悄然改变任务语义。新 objective 使用新 schema，不覆盖旧 selector 的 objective 或 BindingSet。

query 将原 PaidQuery 数据编码为规范的独立字符串快照，并绑定四个 owner 的 epoch、revision、committed state 与完整 Binding 摘要。响应校验仍要求调用者提供当前 live query 和 owner 版本。一个手工构造的元数据对象不是两票准入、原子预算或 owner 执行权限的证据；校验通过也不选择动作、不生成 Ticket。

`critic_only` 只允许保留同一模型和 bank 后更换 critic 元数据；`model_rebuild` 要求父子模型链、新 bank 与新 collector/scorer/critic receipt 身份一致。它们仅适用于新请求。实际 recollection、训练和外部回执真实性均未在这里实现或证明；active-run 重绑定被拒绝。

## 八个固定正例

| ID | 本轮检查的元数据行为 |
| --- | --- |
| P01 | 由原 catalog 构造任务；修改 descriptor 的深层副本不改变任务身份 |
| P02 | 核对原 21 行训练 bank 的原字节、规范化表示、来源、顺序与 train 标志 |
| P03 | 构造精确 critic target 与十字段版本 bundle |
| P04 | 四轴剩余预算足额时，响应完整覆盖十个计划 |
| P05 | 同任务、同模型、同 bank 的新 critic 元数据代 |
| P06 | 新模型、重建 bank 与新 critic 的合成父子版本链 |
| P07 | revision 不变而四成员 epoch 更新后，独立新 query 的合法快照 |
| P08 | 四轴预算全零时，仅 no-output 计划的响应 |

所有新 owner、weights、新 generation 和训练回执均为明确的 `METADATA_FIXTURE`。P05/P06 没有产生新模型或数据文件，P07 没有实际运行 owner 恢复。选中动作仍为空，实际 admission/训练/重建标志为 false；误差、regret、输出改善和完整 setup 净值继续为 null。

## 四十四个固定拒绝

拒绝覆盖任务域、bank 字节/来源/世代、target 与 Binding、live owner freshness、PaidQuery 内容、响应全集/顺序/值域、权限，以及模型换代的旧回执复用。每一例必须同时匹配 `ValueError` 的实际类型、原始 message 和最终 traceback 的文件与函数；一个更早的无关错误不能冒充预期拒绝。

| 案例范围 | 拒绝范围 |
| --- | --- |
| N01–N08 | NaN、精确费率/域边界、布尔价格，以及依赖链合法但任务不同的变更 |
| N09–N20 | raw/canonical bank、模型、分割、顺序、collector、critic target、Binding 与未经证明的误差界 |
| N21–N28 | owner epoch/revision/state、四成员 Binding、past SHA、future 标志、预算和 query 后可变 features |
| N29–N38 | 响应身份、漏项/重复/顺序、+Inf、值域、EXECUTE 权限与非 null 误差界 |
| N39–N44 | 新模型链复用旧 bank/collector/scorer/critic receipt、错误父模型与 active-run 重绑定 |

N28 真实修改原 PaidQuery.features，在修改时核对已经建立的 query 字符串保持不变，然后核对拒绝及 finally 恢复。根独立审阅重新核查了该过程及所有拒绝的精确抛错位置。N39–N42 的其他依赖保持合法，避免用更早的 target 错误绕过所要测试的版本链门。

全部案例严格按 P01..P08、N01..N44 的冻结顺序执行。每案先保存 active-case 和 before，再调用并保存结果/异常与 after，最后追加 journal。52 行的摘要与 QUALIFICATION 中逐案摘要完全对应；没有为失败重试、增加随机案例或更换阈值。

## 输入、统计与付费边界

本次读取原 21 行 calibration train bank：35,193 B，SHA256 `146a33b838aa7f639e7778a4d2f8e22a4e1c61116c4d8781cf15558be5db63b0`。位置表为 14,784 B，SHA256 `b8f4e2a78621226edcfa2caa7f0a8a5d95e109ed7655940a43929db5c3e2da77`；它只提供已封存 collector/scorer 的元数据身份，没有沿路径读取 Tensor、媒体、未来 raw 输入或大回执。加上两份 freeze，实际检查四个输入元信息。

bank 的训练 capture 曾参与原模型拟合；本次没有因此赋予独立同分布、条件误差或置信界。fixture query 只使用首行过去 capture、past SHA 和三个整数特征。元数据 hash 链一致不等于外部回执真实，因此 `external_receipt_truth_verified` 保持 false。

本资格没有接入真正的神经 critic。未来若加入网络读取、拟合或推断，必须另行建立真实收费 adapter、quote/hooks、失败和输入协议，不能借用原零神经费用的元数据接口免费执行网络。零模型调用也不等于宿主开销为零。

## 资源、计时和输出

实际入口是独立 `/usr/bin/python3 -I -S -B` 进程，观察到 Python 3.14.4、单 CPU affinity、AS soft/hard 均为 128 MiB、FSIZE soft/hard 均为 1 MiB，以及内部 10 秒截止。H 外层请求为单 CPU、256 MiB、20 秒；入口没有观察并证明整树 cgroup，因此这份报告不将请求值当成实测聚合限制。

入口 elapsed 为 0.24489541799994186 秒，覆盖 source 检查与全部案例，截止于 finally 前，不包含最后身份读回和输出写入。完整 H wall 未获得对应独立字段，保留 unknown，不能拿状态查询的时间差或入口 elapsed 代替。

| 四个固定结果文件 | 原字节数 |
| --- | ---: |
| CASES.jsonl | 136,726 |
| QUALIFICATION.json | 34,572 |
| IDENTITIES.json | 18,747 |
| RESOURCES.json | 478 |
| 合计 | 190,523 |

各文件均小于 1 MiB。原 21 源与 4 个输入元信息在执行前后重读一致，52 个案例、8 正例、44 拒绝全通过，retention_errors 为空。模型、native、NDU 数值根、训练更新、provider 调用均为 0；没有加载 Torch、NumPy、SciPy、ctypes 或 subprocess 来执行候选。

根实际门独立核验 journal 全行身份、44 个拒绝位置、fixture 不变、N28 恢复、源/输入前后以及四份输出。Git 只收录这些公开原件、源码、安全回执与审阅门；原含 launch nonce 的 H_STATUS 留在私有存储，只通过路径和摘要引用。

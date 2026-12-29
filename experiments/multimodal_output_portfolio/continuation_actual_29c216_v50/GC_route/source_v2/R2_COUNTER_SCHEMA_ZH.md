# R2：完整 Math.counts 返回合同修正

## 原实际失败保留

V1 MF `bd06ce9fafd8fcf38278bd1856c80abf31f1ec6d61288dfe41f2fce0352fcfcd` 保持原字。实际 job `1a2beb776ef-49c7-d712` 在 route_work.py 第 78 行对 `totals[k]` 累加时抛出 `KeyError: cubic_intervals`，producer passed=false。完整原 LOGS、START、请求和 stdout 中的完整 receipt 在 provenance/v1_failure；同处明确 stdout receipt 不冒充另行读取的外部 receipt 文件。完整失败 ZIP 的 21380811 字节、283 成员与 SHA 仅从原 receipt 引用，本包未下载或重新核整档。

这不是 exp/log 误差、非法采样律、目标评分、路径质量或随机性失败。源控制流先完成原来源、packet、action law 与 event law，再在计数汇总处失败；后三个 text-law、draw 与 selected compose 没有因此获得成功资格。这里不重新执行旧计算，也不删除旧失败。

## 唯一计算侧差分

原 vendor_q192.Math 在构造时用完整 `profile.EXPECTED` 的十二个键初始化零；prepare 返回 `dict(math.counts)` 全映射。旧 caller 仅建五个活跃字段的 totals，因此遇到合法的零字段即 KeyError。

R2 明确冻结十二字段 MATH_COUNTS。活跃目标仍为 exp_intervals=287、exp_points=574、log_intervals=4、log_points=8、ln2_series=4；cubic_intervals、cubic_endpoint_steps、endpoint_rows、endpoint_contexts、endpoint_C0、ce_cells、terminal_nodes 七项均必须为零。

每一次完整 law return 都检查 dict 精确键集，不忽略未知字段；每个值必须 `type(x) is int` 且非负，bool 不可代替整数。每次在原总上界内累加整份返回，七项非使用字段只允许零；每份 math_ops 仍不超过原 100000。四份完成后以完整字典相等检查最终十二项与累计 ops≤400000。原返回及 trace 完整保全；没有删掉零字段来迁就旧 caller。

除此之外，只使用新 v2 profile/key/namespace/output 和安装目标。原 CASES、COUNTS、所有源码函数中的参数/抽取路线、已有单词、支持、Q192 项数、原概率法则、codec 输出、费用、预算、closing 实现与 typed/sampler ACK 完整性均保持。没有增精度、调阈值、换字、增候选或延时。

## 其余调用与收尾的完整静态复核

1. 四个 log-law 的已声明返回计数为 action5 与 text94×3，共287 exp；每个原 normalizer 各1 log和1 ln2。event 只使用原正 q/p 的精确归一，未调用 exp/log，也没有 Math.counts 返回可误加入。
2. sampler journal 仍为 `574 exp + 8 normalizer + 8 log-prepare + 2 event-prepare + 16 draw = 608` 条。8次draw消费128个既定caller bytes，不新增系统 RNG。
3. packet admission 一次包含四次decode，共5个原 Recorder 调用；三个 compose 各13个，合44次、88个request/return。完整view、packet ledger、path plans 共3个额外 snapshot；三路线各force、emit、ledger共9个，故 typed 合100。最后仍逐项原字检查44/608/100，没有放宽上限。
4. 所有生成 payload 仍12个完整四模态原字；text强制整个33:127窗口并由原 codec 的同窗口 argmax 读出，不以类别标签替代实际输出。state/raw/outputs/fee和path budget仍来自同原row0，三条固定路线与原新codec调用不变。
5. Capture.close 与 SamplerJournal.close 只读全文件，未调用 work_check，因此在原绝对closing期间不会因工作期关闭被错误拒绝。route_run 中先保全primary，再完整关闭/index/source/environment/unchanged/archive；任何失败仍不得PASS。clock/CPU/AS/data/ZIP门逐字继承，前缀保证与总时限不变。

这些为源码与计数关系审阅，不是执行任何函数的测试。`metadata/R2_STATIC_SOURCE.json` 只记录原字/AST关系；未来一次实际新版本仍需根的完整normal与读回。

## 执行身份与旧资料

新 key：`ndu-sampler-retained-gc-three-routes-29c21622-v2`；新输出 `first_three_routes_v2`。只允许在该新命名空间安装和执行，V1目录及其失败原件保留。旧元数据 INHERITANCE/STATIC_SOURCE 是随父包保留的历史材料；本次差分身份以 R2_INHERITANCE、R2_STATIC_SOURCE 和新 MF 为准。FIXED_COUNTS/RESOURCES 原字不改；完整 Math 返回 schema 另列 MATH_COUNTS_SCHEMA.json，不改原科学调用矩阵。

# Dense G18 总体试验：独立静态源码审阅

**结论：下列最终源码未发现阻止冻结的具体错误。** 本结论来自完整源码、固定依赖与推导的静态审阅，并包含三个已修复问题的复核；不是模型执行结果，不授予总体风险通过结论。

## 审阅身份

| 文件 | SHA256 |
|---|---|
| run.py（458 行） | `fe1d16b5d138ceb880c48fba2482303246ad100b7429328db09a47b1d12da935` |
| PROTOCOL.json | `5c8326719c88cbab3bb0853bd579cf77bc3d2e2a8aca7e3990223adc4130a47a` |
| DESIGN_ZH.md | `fb53ff44277e5ed7408d77136c795132f8989f0c1b2cf0ec04e2f5570ad3f2f5` |

最终 MANIFEST.json 尚由主任务绑定和发布；本审阅不虚构其 SHA，也不与清单产生循环哈希依赖。主任务须完成最终 Git 发布/readback、该单次条件 α=1/20 的登记以及执行回执准备，才能启动已授权的唯一抽样过程。

审阅者只读取源码、协议与先前证据，进行了 AST 语法检查和精确整数设计核验；没有导入执行 runner、没有调用 secrets.randbelow、没有读取新语料或分词、没有模型调用。

## 5391 次前瞻抽样与冻结链

执行器先核对外部传入的 manifest 摘要、实际执行源码、固定输入、模型六文件、Python/package 版本、dense G18 证明清单及结果、固定 FIELD 与 full-vocabulary dense_mixed 系数。候选 key、完整系数 SHA、G18 与旧主要输出失败状态均保留。载入 field 不触发模型；冻结数组采用只读标记，执行后重新核对 field 和输入身份。

完整语料按严格 UTF-8 字节解码，用冻结 tokenizer 一次分词，add_special_tokens=False。5391 次调用均为 `128 + secrets.randbelow(N−128)`，覆盖恰好所有合法标签位置 128,…,N−1，独立均匀采样是明确假设。有放回重复位置保留，没有旧面板排除、支撑筛选或标签筛选。全部位置写入并 fsync 后才 load_model；POSITIONS_LABELS 与 SAMPLES 在 finalization 中再与内存原始序列逐项读回对照。

每条样本都是 batch 1 的 128-token 原始父模型观测；输入为 T[t−128:t]、真实标签为 T[t]。完整运行必须对应 5391 次 model/head、5391 次 field 和 690048 个输入 token，started 与 completed 均核对。源码只循环一个固定位置表，命中后不删样本、补抽、提前通过或改变候选。任何命中令预注册零命中门失败；操作上仍继续固定计划。

## 原生支撑、输出与 G18 的适用条件

审阅已读取固定 Git `5a2bee2f68a8856541198d034a680ea313cf9aad` 的 dense_field.py、dense G18 PROOF/check_bound、scalar population_risk_v2 PROOF、旧 population_iid_v1 协议/runner/独立审阅，以及实际使用的 fresh64/runtime.py 与 actual_v1/observations.py。FieldTiming 与路由快照 API 的字段名、计数及失败数组用法一致。

原生 active 为严格 `distance2 < radii2`；代码数的是该事件，而不是 gain 非零或输出发生变化。无命中时要求父 logits 原对象 alias 和全部 F32 字相同。命中时先保留完整父/候选 logits、hidden、context、标签及路由，再检查完整词表有效振幅不超过 18；描述性 NLL 不参与替换全局包络。

G18 仍是下列条件下的逐点算术界，未被样本观测偷换为所有后端已验证的保证：

- 有限 F32 hidden/center 与有限父 logits，原声明的最近偶数 F64 距离、门、点积、除法、向量乘法和加法计算图。
- 固定扩大支撑几何及运行时分母误差包围；不得把保存 qbar 与运行时归约 qhat 无条件等同。
- 绑定的无偏置完整 F32 head，每行范数 <2；活跃 hidden 的范数 <256；头归约误差满足声明的 F32 γ256 合同，得到活跃父 logits 的幅度 <513。
- 全词表多坐标修正使用振幅 osc(d)，计入 F64 加法再 F32 存储的两端误差；不能直接沿用旧 scalar 的单坐标 G=17 或只看最大绝对坐标。

实际 CPU、线程数和 deterministic_algorithms 已检查，但这些配置检查不构成所有 NumPy/BLAS/硬件遵守浮点证明合同的普遍证明。5391 个样本的有限性也不能证明未抽中总体位置全部输出有限。PROTOCOL/DESIGN 与最终 inference 都保留条件陈述；TF32、量化、fast-math 改写、另一模型或分布不自动落入结论。

## 精确统计门与解释

已独立用整数核验：

    20 * 1799**5391 <= 1800**5391
    20 * 1799**5390 > 1800**5390

在全总体逐点包络 |ΔNLL|≤18S 与本轮固定 IID 假设下，R=E|ΔNLL|>1/100 蕴含 p=Pr(S)>1/1800；新完整样本零命中的错误通过概率至多 (1799/1800)^5391≤1/20。这是固定有限语料分布、条件于全部冻结前历史的单次频率学陈述，不是后验概率，也不是全项目同时 95% 保证。

旧 scalar 5092 行及已观察 dense future64 未拼入新样本。即便有同支撑的旧 p≤1/1700 结论，乘上 18 也只是 18/1700≈0.01058824，不满足 0.01。本轮代码和协议没有沿用该数值。原生支撑外完全保留与风险小也不等价于学习收益、广域任务泛化或编辑后自由生成风险受控。

## 已发现并闭合的具体问题

1. 旧草稿在 SAMPLES 写入/flush/fsync 异常后，仅凭文件存在就跳过抽样前缀备份。最终版本只在完整 write_new/fsync 返回后设置 samples_durable；否则保存 PARTIAL_SAMPLES，保留实际 started/completed 次数和列表完整性，不重抽。
2. 旧草稿的 results_hash 失败发生在 receipt 已取通过标志之后，可能将 true 写进 COMPLETION。最终版本在 completion_save 之前按所有 finalization_errors 重算该标志，写回执失败后 stdout 也明确失败。RESULTS 明示为候选判定，必须配套完整 COMPLETION、匹配结果哈希和外部权威退出码 0 才能接受。
3. 旧草稿的产物目录扫描可能直接抛出异常而跳过余下 finally。最终版本将目录枚举、is_file、size 与摘要放入 audit；失败保留已收集前缀并使门无效。routing_summary、timer.record、状态读取及结果摘要也分别记录失败。

最终版本还增加了 SAMPLES 与 POSITIONS_LABELS 的重新读回、ROWS payload 哈希、每行 hidden/active/gain/distance2 数组哈希检查；数组 NaN/255 初始哨兵及完整行数使未观察的尾部不能伪装成零命中。

## 失败、留痕与交付边界

模型/field 调用已返回给 caller 的数组在 pending 中保留，出错写入 FAILED_ATTEMPT；未由失败 API 返回的内部数组明确不可取得。所有 HIDDEN/ACTIVE/DISTANCES2/GAIN/GATES 保留为固定大小 npy，ROWS 逐行 flush、周期 fsync、finally 再完整同步。每个命中保留全词表 HIT 文件；预留 2 MiB 给失败数组，输出总预算 512 MiB。遇到预算、540 秒观察期限或完整性错误，不发风险通过结论，也不产生新随机列表。

硬杀或文件系统不可用可能阻止 finally 完成；协议已明确残留数据仅为 partial。不能从单个 RESULTS 中的候选 pass 标志宣布成功。root 仍需独立取得 600 秒外部 timeout、200% CPU、2 GiB、nice 15 的执行回执与权威终态。

后续完整保存 hidden 的独立复算方法见 [INDEPENDENT_SAVED_HIDDEN_METHOD_ZH.md](INDEPENDENT_SAVED_HIDDEN_METHOD_ZH.md)，覆盖全部 177903 个样本/单元对，并提供同算术合同下的精确有理非命中舍入余量检查。该方法也没有执行模型或新增样本。

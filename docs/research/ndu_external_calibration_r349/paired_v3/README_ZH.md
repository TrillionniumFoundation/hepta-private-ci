# 归一化权重 V3：源码、证明与实际结果

本目录保留原 R349 冻结数据上的 V3 确定性后处理。数学主文是 NORMALIZED_PROJECTION_ZH.md；完整实际解释与边界在 ROOT_RESULT_REVIEW_ZH.md；逐根对比在 ROOT_COMPARISON.csv。

source/ 下三个模块均为实际执行版本。SOURCE_BUNDLE.original.json 保留 27 个完整成员及冻结时元数据，包括原 CONFIG、旧版本、输入协议和静态检查。ACTUAL_BUNDLE.original.json 保留 9 个完整原始输出与真实执行记录；actual/ 提供相同成员的直接入口。

restore_bundle.py 按固定大小和 SHA256 核验完整包，逐文件核验后写入一个此前不存在的目录。它只恢复文件，不执行候选算法。原 LOCAL_INVOCATION 中绝对路径记录的是实际历史运行环境；修改路径后的新运行必须有新配置身份，不得覆盖本次输出。

V2 的读取/关闭修复、reanalyze.py、saved_inputs.py 与六个数学父输入保持字节一致。V3 仅替换传播权重域；源码冻结元数据中的未执行状态保留原貌，最终执行事实见 actual/RESULT.json。

发布曾有一个 525 行候选提交被本地 <500 行门槛阻止，普通分支未更新。随后拆成原内容分组提交；该候选记录保留在 PUBLICATION_GATE_FAILURE_001.json。所有科学负结果与失败记录保留。

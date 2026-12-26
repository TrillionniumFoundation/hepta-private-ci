# B49 matched v2：首次独立审查

协议 SHA：7be4396c3efe2cfa41aa712d7394dda5b4185534df9e7ce8d4108d78cfa1fc60。

结论：数学目标、共同输入与参数域通过；两个控制链问题修正后再做最终准入。审查者未运行科学 worker、loss、head、solver、梯度或候选生成。

## 已通过

13 源、20 原输入、30 准备证据、9 共用数组、8 关键依赖及 16,425 个实际依赖文件全部匹配，依赖总字节 892,835,251。独立哈希 CPU 4.496785 秒，见 INITIAL_PIN_AUDIT.json。

独立标准库实现复核 2,271 条原选定行、4,542 个定向 F64 端点、完整 H49 字节、全部 ROW_JOIN、BP4 start/独立 R center 与盒端点 F64 lift。50 与 2,267 行并集、46 交集、17 个已曝光余集及 7,515 保护比较一致。CPU 0.169182 秒，没有求损失、head 或新标签，见 INDEPENDENT_COMMON_INPUT_REVIEW.json。

共同目标为 Σ(relu(lower−Hb)^2+relu(Hb−upper)^2)/(2N)。锥约束符号、slack 非负与 SOC [r,b−R_B] 正确；两个单位 P 块令 raw objective 恰为 N×J，无额外正则。Adam 使用真实 F64 autograd、固定 1,000 次更新、唯一末点；不读直接臂输出，不按中间质量选择结果。

neuron_code_audit 已独立从 BP4/R 原字复算：原盒 full196 最大平方距离约 12.7122985267 < 16；向内盒仍在新球内，rho 与最大安全 F64 r 正确，因此本例余量没有进一步缩小已有共同连续域。其辅助结果 SHA 为 9f25a6f7cba4ebdb06541d38ad3e50196153af1cb59ce5d401f77df1b7de5ee6，目录 neuron_audit/b49_math_aux_review。辅助审查没有读取 H/目标或调用 loss/head/solver。

通用量化三角界依赖精确连续成员资格，不能由 Solved 字符串推出；本例整个盒蕴含 R4，最终盒内存储与独立 R4 门仍能验证实际存储端点。最近盒内 F32 helper 原字复用，parent 编辑范数与独立 R 的完整 196 维范数区分正确，没有声称盒球联合最近解。

真实评价在两臂终态后进行，保留实际 4×48 head、标量 sigmoid、first-legal argmax 和全部保护比较；旧平台差异另报，不授予 NDU/OOS/live 资格。

## 阻塞 1：解析异常可能仍被标成 complete

run_once.py 的 run_stage 保存 parse_error，但 complete 布尔式没有排除它。若外层 JSON 有成功字段而 counts 类型不是 mapping，计数循环抛错后 observed 仍是成功字典、unmatched 为空，因而可能 complete=true。这与“解析或计数不完整保持 unknown”不一致。

请验证 RESULT 是对象、counts 是对象、计数键和值是合法类型（非负整数、不将 bool 当计数）；任何解析或 schema 错误都使 complete=false。完整布尔式明确要求 parse_error is None，并保证错误不妨碍 PARENT_STAGE 持久化。

保留已通过七场景原件，仅补一个新的合成失败场景覆盖此缺口；不重跑数值资格或真实科学数据。

## 阻塞 2：消费端需完成阶段 claim 与回收状态绑定

verify_worker.py 的 arm_endpoint 核对 parent key/protocol/stage，并以父 artifacts 绑定 RESULT 与 candidate，但主要信任 parent.complete，没有读取并核对本臂 STAGE_CLAIM，也没有明确复核 child_reaped、exit、timeout、failure、cleanup、parse_error、unmatched 等终态字段。

正常执行器会写出一致记录；消费端仍应完成方法已声明的“候选绑定本臂 CLAIM、已 reap 父收据、完整结果”。请按父 artifacts 的 bytes/SHA 读取 STAGE_CLAIM，并核 key/protocol/stage；候选消费须要求父终态一致及 work_accounting 完整。可以在同一检查中核 direct 唯一构建/求解及 BP 固定末点必要计数。未完成臂保持 unavailable/unknown；不一致的 complete 记录须拒绝。

补纯合成的错 stage/protocol claim、complete=true 但未回收或解析失败的拒绝检查即可。无需真实候选、head、梯度或 solver。

## 非阻塞口径

numerical_arm_CPU_seconds 的采样区间还包含直接臂终态向量持久化或 BP_TRACE 写盘，不能称纯优化器内部 CPU。分别报告 solver.solve_time、该区间、完整 worker 与父开销。273 秒只是子进程硬 CPU 限之和。

修正应限于控制链、对应合成检查与文稿。共同数学目标、原输入、数组、半径、存储规则、Adam 步数、solver 设置及科学 key 保持冻结。最终协议翻转时给出精确 SHA 以便 delta 准入。

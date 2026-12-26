# PEN trace 与三个 Rust 测试独立源码审阅

## 结论与范围

本次已逐字审阅原 PEN 标量前向、追加的 trace 前向、两处精确 patch、三个新 Rust 测试，以及最终 cde669c0 包的证明、affine 系数核、原有理算术核和固定计划。限定范围内尚未发现确定的新源码阻断。没有运行、编译、导入或解析候选；固定八行的编译后逐位结果仍待真实资格执行。该结论不表示可中断执行或 continuation 已接通：当前新接口仍从零完成整条八点序列，不能据此宣称省去后续计算。

## 源操作图保持

原 hcsn_pen_phase.rs 的 7,863 B 前缀完全不变。两处 patch 共 2 hunks、+255/−0，均独立正反逐字重构。新私有方法删去 19 段 TRACE-BEGIN/END 观察块并恢复签名后，与原 predict 完整方法逐字相同。旧 predict 不创建 trace、不调用新方法，也没有新分支或计数。新方法只走一次复制的计算体，没有为了记录重跑神经网络。

这是源码表达式及求值顺序的证据。观察写入可能改变优化，因此源码恒等不能替代同一构建下八行 logits 的逐位比较，更不能扩为所有模型、编译器、平台或 ATen 的逐位定理。

## 真实测试及失败边界

三个实际测试入口分别是 real_eight_rows_preserve_native_words_and_complete_state、invalid_input_preserves_original_error_and_zero_model_work、failed_decoder_keeps_completed_cells_and_attempted_logits。第一个使用固定模型与八行原始 fixture，ID 为 0、1、24、512、1313、1790、2048、3497；逐行付费运行旧 predict 与新 traced forward，比较十个 logits words、class 和 spike_count，并核 192 cell 的状态链。八行不是八个 Rust 测试。

输入负例分别是长度 15、空输入和坐标 101，原/新方法均在模型算术之前拒绝。decoder 负例只改变首个 readout 行的 48 个 F32 参数为最大有限数，单列新模型 digest；它保留原 Arithmetic 失败，trace 保存 192 个完成 cell、尝试的十个 logits words 和 Readout 阶段。失败浮点值由 to_bits 转为整数后输出，不用 JSON 非有限值掩盖失败。

Projection 与 Signal 的新记录在源码上保留已完成前缀、当前 active_cell 和预付算子计数，但这两个 Arithmetic 分支没有本组三测试中的专属案例。内存分配失败、panic 或进程终止不受该 Result 包装的返回保证覆盖，仍需既有 Owner 收尾。没有将这些未执行范围记为通过。

## 有限费用

本组三测试共有旧 predict 12 次、新 traced 12 次；各有 9 次完整前向和 3 次输入拒绝。完整前向共 18 次，所选源码算子合计 projection FMA 3,456、table FMA 6,912、readout FMA 8,640，共 19,008；F64 decay exp 表达式 18 次、sigmoid exp 6,912 次、shape exp 3,456 次。每种 hit ln/expm1/exp 各至多 3,456 次，真实 hit 数待执行。三次 load 的 144 次 softplus 另计，实际 exp/ln1p 分支不预填。

新 trace 共保存至多 1,728 条完成 cell、72 组归一化坐标，有 18 次 Vec reserve 与 1,800 次 push。测试状态链另做 1,728 次 F32 加法和 216 次除法，输出九条完整 JSON trace。身份哈希、分配、内存复制、计数、格式化、stdout 和物理 wall/memory/CPU 都是额外费用；上述源码表达式计数不是完整物理成本，也不是实际汇编调用计数。

## 后续接口边界

trace 观察类型不是 owner 许可、持久 checkpoint 或恢复入口。真正的 point-state/continuation 接口还需给出当前点边界、四组 cell 状态、累计 spike 数、输入及模型身份、剩余点和受同一 owner 管理的单次继续权限，保持原 head 只在所声明终止点执行。当前包未实现该接口，因此本报告不认证中途停止节约、任意状态恢复、理想连续 hit-time 或金融价格解释。

## 最终证明和 affine 消费接口

作者最终 core 与三测试 pin 均未变。固定模型和八行二进制已独立完整读取并核 SHA；仅解码八行 ID 和 16 个输入字节，没有执行模型或浮点推理。JS 核中的八个 RAW 数组逐字与原 fixture 相同。最终 PLAN 的 18 个完整前向、3 次 load、选择性算子数与独立费用核对相同；23,228 个输出 F32 word 上界包含九次 model_duration_word，不漏 trace 本身的新增观察量。

证明的式 (A) 在它明确声明的固定 affine schedule 下符号正确：无跳 driver r−Y，起点值为 r + exp(−T)(V−r)；每次效用扣项贡献 −k exp(−tau)。它没有把 PEN 价格表、logits 或 spike_count 自动解释成 r、k、G。相邻段复合要求同一过滤、同一状态和 reset 定义；默认仅给系数，value 为 null。理想 held-drive 的式 (B)、(C) 及两组同末态反例已纯符号核对，差值 −5kE/126 的符号成立。这不认证机器 libm 正确舍入、真实时钟等价或任意输入的 hit 对应。

后处理读取成功 native trace，核固定原始输入、192 cell 次序/状态词链、hit 分支及工作量，再以原 F32 remainder 定义事件时刻。S25/S24 包围及 2^64 外向时钟网格的方向正确；至多 193 个时刻、每个最多两端各 25 项，对应每次 386 brackets / 9,650 Taylor terms，八次上限 77,200。完整输入形状下 word 访问至多 2,581，word 等值至多 1,010，均在 4,096 / 1,200 帽内。旧有理核的 4,096-bit 前置门保留，超帽拒绝并保留工作计数。未执行任何系数 fold，也没有把输入 JSON 的自洽性作为它来自真实 Rust 的身份凭据。

新包只要求通过同一完整源码、模型、输入、编译 epoch 与实际 stdout 绑定后，才能消费八份成功 trace。失败的第九份仍保存，不转成成功条件 law。作者列出的十八份历史文献/源码绑定没有在本轮全部重新语义审阅；本轮只审上述具体新接点与原 PEN/精确算术依赖，未扩大为整篇论文或全仓认证。

## 待真实验收

准确单位是三个 Rust integration tests、八条真实输入、九份 trace，以及之后独立的八次 affine 系数 fold。当前编译器、隔离目录/target、Owner 预算、实际结果和物理价格仍未绑定。不能把旧停止四例通过替代本次测试，也不能用这份静态审阅填任何实际成功槽。

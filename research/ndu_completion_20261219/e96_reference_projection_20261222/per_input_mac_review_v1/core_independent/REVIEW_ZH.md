# E96 零 AD 逐输入 MAC 核心独立静审

## 结论与范围

对 core_review_v1 清单 297506049c45c56c3445be1403c6d175ba1e2410ba503967a362429176756da5 所列全部 10 payload、6 个固定依赖和原 E96 的 fit/driver/output 三源进行全文只读审阅；这 20 件（含核心清单）首末完整字节与 SHA 相等。未发现该核心范围内的确定阻断。
没有 import、AST、NPZ/gzip 解码、Fraction 算法运行、AD、模型、LP、H 进程或 Git 动作。本报告不把尚未交付的薄入口、运行时加载和新输出 profile 记为已审或可执行。

## 具体核对

1. **链式导数与尺度。** 原 e96_cost.py 97–112 行以 Q²=2^104 的上游计数权重形成 t=w·π(1−π)·y(1−y)，cross 再乘 (1−h²)。per_input_mac.py 24–39 行在原 add 前后对不可变 dyadic 累计量取差，旧块为 3200·A_j·Σ_i t，新块为 3200·Σ_j A_j W_jk·Σ_i[t(1−h_k²)]。单输入不除 512；47–53 行对 512 行均值再核原完整 old_cost_gradient+new_cost_gradient，未丢失或重复 1/512。
2. **隐藏 32 维顺序。** 新数组严格为 hidden[512,10,32]，坐标顺序先 image_refiner__2__bias[64] 后 image_refiner__0__bias[32]；矩阵按 W[j][k]、hidden[i][k] 收缩。saved_mac_inputs.py 63–83 行核 ID、所有旧 64 梯度字/三个 moment 字/四套叶数组，原 e96_arrays.py 127–130 行把先前实际 hidden[10,32] 绑定到原第 8 个 Linear 的 [1,10,32] 输入 SHA。本次通过原已闭合 producer/owner 和固定 NPZ 身份继承该隐藏来源；不冒称重新验证旧 15 次前向。
3. **真实 W 身份。** saved_mac_inputs.py 86–112 行同时核 STEP600、[64,32]、<f8、完整 model role 和 16,384 B weight SHA。每个保存有理数只在可精确表示为有限 F64 且整字节重建一致时接受；负零信息若不能恢复会拒绝，不以旧均值相等替代 W 身份。
4. **旧 64 门保留。** mac_vertex_study.py 31–41 行仍调用原 admit_old。e96_projection.py 22–60 行完整核原三个梯度、成本向量、bias、半径、原 primal/dual 可行性与等值；83–104 行再核旧 moment/梯度和旧成本切片。新 study 70–76 行重建并比较完整 cost proof、projection 及每 seed 的原累计运算账本，不只比较最终均值。
5. **root 与硬约束符号。** study 62–65、77 行传入原 moment 导数，硬行是 −quality、+pixel_error、+MAC。vertex_rows.py 68–98 行 root 目标为 −mean(dM)/(5·mean(M))，即输入揭示前的同 eta 根效用梯度；没有替换为平均条件 CE。各污染顶点使用 (511·mean+row)/512，三个硬条件为 <=0，根条件为 >0。study 83–87 行把均匀目标完整 96 坐标回比原 projection 根行。无额外 /16000² 缩放，也未将期望路径 MAC 与枚举评估成本混为一项。
6. **参考与实际区分。** 输出明确 reference_only、integer_qplus_gradient_claimed=false，未求 LP、未形成候选、未评估端点。上述顶点是一阶参考约束，不能据此声称有限步、整数 q+ 或新输入域已经非劣。
7. **注册运算预算。** 手核循环计数与 RESOURCE_PLAN 一致：每 seed 新 Fraction 请求为 4096+2048+3260416+49152+192+197120+887874+96=4400994；三 seed 加唯一 zero 构造为 13202983，小于 15000000。新增 dyadic 差为 1536·(64+64·32)=3244032，小于 4000000。vertex 的 887874 包括所有 2049 记录，额外均匀目标比较 96 次明确登记。固定小 Fraction 字面构造每 seed 395010 和 import 2 次单列；不伪称 GCD/JSON/压缩内部也计入标量操作。
8. **原账本不受新算术污染。** 新 RowArithmetic 对差值、逐输入均值、W 恢复及顶点独立计数；原 CostExpansion/Aggregate/admit_old 使用 base。对照原 e96_driver.py 69–86 与 e96_fit.py 44–45、79–80、103–107，原每 seed 调用次序及原账本范围相同。RowArithmetic.call 在新 Fraction 操作前预留次数，并核返回值 16384 位；未知的实际位数或运行时间不会被视为通过。
9. **IO 与异常范围。** 33 个固定输入首末 66 次、66585064 B 低于 64 MiB，单文件均在 4 MiB 内；6 个原 NPZ 继续使用目录/形状/pickle/展开界，6 个 gzip 原额度为 72 MiB+6 个独立 EOF 字节。study 的 source/anchor 关闭错误保留原异常；原 Output.close_stream 和 Sink.close 将清理错误锁存，故 study finally 的直接调用不覆盖主错。reader.recheck 在外层 finally，实际 wall/CPU 在内层 finally 更新。

## 后续入口必须实现的既定合同

本核心执行接口仍是 execute(plan, reader, output, checkpoint, final_checkpoint, state)。RESOURCE_PLAN 已把 raw stream 帽从旧 32 MiB 明确改为 128 MiB，原 184 MiB 数据与 8 MiB 元数据共 192 MiB 总帽不变；该新输出 profile 需由后续已冻结薄入口实际消费。H 900 s、研究 840 s、收尾 880 s 是预定失败界，未被本次静审证明一定足够。任何缺件、cap、位界、输出关闭或最终身份失败仍为 incomplete，不是不可行、零最优或成功。

原 E96 完成证据及历史资格保持原状态；此处没有新增资格结果，也不需要为了本报告重跑原科学。

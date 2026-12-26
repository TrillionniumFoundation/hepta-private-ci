# PEN 原生轨迹接点：首批源码范围

本批只追加可观测轨迹，不更换原 PEN 模型、价格表、默认 predict 或 NDU 定义。尚未编译、未运行模型、未执行任何测试。

## 精确父源与当前分支

- 固定发现源 ref 918ad4a2ba1077d6bc90c16304ecc83d4fee0ef9。
- Root 已告知研究出版 ref 5831f971882a1abd851f056bb004de94cd2ea25a。
- 本次只读取得 main 精确 HEAD e97eadd75d6da5222614c97b18b021cb025544c8，并按该 commit 再取文件。
- 上述三处 hcsn_pen_phase.rs 均为 74946f3a54486a8d9f191001baa418d0e1bd1ea7，7863 B，SHA256 3cefcb09577644c478134de35900db6a9030b2da1b0513a17fa40a4674d14c69。只声明这三个固定观察，不代表未来 HEAD 不变。
- main 与上述研究 ref 的 lib.rs 均为 833bb5df9806311b591454f68d9612ceff8d728d，17114 B，SHA256 9cc3074d613046f785ef90eebf45692c89fa6592a4de5b34fb22ca5135ce1247。
- 原 scalar reader 固定 bba0205d677fb42bbecf570df7d08dc55883b30b 的 lib.rs 为 a54fad805116045c111e47638d70961465d47123；原解析常 drive 测试本已存在，未声称重新发现。

TRACE_CORE.patch 仅两处增量：原 hcsn_pen_phase.rs 末尾追加 250 行；lib.rs 加五个公开类型导出。共 2 hunks、+255/−0。应按精确 hunk 合入，不以完整 lib.rs 覆盖并发改动。

## 无观察路径保持

原文件前 7863 B 一字不变，包括 load、predict、class、全部原校验与所有 F32/F64 表达式。旧 predict 不调用新方法、不建 trace、不做新计数或新前向。新增 predict_with_trace_v1 调用一次复制的私有计算体。删除 19 个 TRACE-BEGIN/END 块并恢复方法签名后，私有计算体与原 predict 方法逐字相等；静态正反 patch 与该删除投影已经核同。此为源操作图事实；优化后跨入口逐位等价仍必须用固定真实模型/输入实际检查，尚未预填通过。

## 可观测内容和失败

每个成功 cell 记录原 point/cell、before/after 四元组 [voltage, filtered, sum, latest_output]、实际 drive/free、原 remainder F32 word（无 hit 为 None）、phase/shape。另保存验证后的原 16 字节输入、8 组归一化坐标、原 decay、原 48 features 和尝试的 10 logits。每个成功前向恰 192 条 cell，未改各 cell 更新次序。

result 保留原 Result；失败时仍返回已完成 cell、当前 stage/active_cell、已开始算子计数。InputLength/Coordinate 仍在任何模型算子前拒绝。最后 logits 非有限时，192 个 cell 与尝试的 logits 仍保留；失败不转换成成功条件 law。内存分配/进程中止不是此 Result 能保证收尾的异常，需沿既有 Owner 管理。

当前接口不授予 reset 中途决策、checkpoint 提交或推理执行权。原 predict 从零启动整条八点序列；本批仅观察，未新增“从任意状态恢复”的生产 API。

## 计量边界

正常每条实际前向：16 个归一化坐标；192 projection FMA、384 table FMA、480 readout FMA；1 次 F64 decay exp、384 次 sigmoid exp、192 次 phase exp；另实际 H 个 hit 各 1 ln、1 expm1、1 exp，其中 0≤H≤192。两个 sigmoid、phase、reset 非线性均明确保留。模型 load 的 48 个 gain softplus、普通标量算术、内存、采样、I/O、decoder/dispatch 及物理价格不在这些选择性计数里，不得当作零。

trace 的两 Vec 长度分别至多 192 和 8；其他字段固定。原数据算子没有为记录而重算。新内存写/分配和计数成本另有实际开销，不能用旧无 trace 时间或 MAC 证明它免费。后续 Rust 资格将分别收费旧 predict 和新 traced forward。

## 时间、状态与 stopped B 的未闭项

生产代码 decay 使用 exp(-0.2_f64) 再转 F32；remainder 使用 F32 字面量 0.2、F32 log；复位使用 F32 expm1/exp。记录的 remainder 不是已经证明的连续首次到达时刻。不得令这些机器值与实数 Δ=1/5、解析 log/expm1 的误差为零。

连续 ideal 单 cell 为 dv=(d−v)dt、df=−f dt、v=1/2 时 v→0/f→f+1。held-drive 下解析 first-passage/reset 已在原实现和 README 中。新增工作的目标是接完整 state、事件时序、有限 deadline、Emit/failure、物理支出与 continuation；并严格区别 ideal 流、此次机器轨迹和价格通道本身。原 He–Xiong 价格公式只产生驱动中的表值，不包含这个神经元 reset 控制问题。

当前模型的全部 cell 在一个点区间内独立推进，Rust 循环顺序不是物理 hit 时间排序。若 affine driver 与加性 reset 扣费，事件项可求和；一般非线性 driver、依赖先后顺序的 reset 或中途控制需要真实时序和更完整的 filtered-segment 接口。

下一批将给明确 affine profile 的 B 公式/证明与有界接口，以及真实已存在 8 行模型 fixture 的逐位对照测试源；不会重跑旧四个纯有理 cases，不据本批声称金融解释、全网最优、未知物理价或理想/机器等价已经闭合。

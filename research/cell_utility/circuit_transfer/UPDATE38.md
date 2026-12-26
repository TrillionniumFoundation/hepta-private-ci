# 直接求解能缩短头部拟合，仍未带来可采用的升级

截至 2026-12-26 15:01 UTC，继[上次复核](UPDATE35.md)后新增三次主线提交，均在 research。增量重建的 Git 根与 [36](main36.json)、[37](main37.json)、[38](main38.json) 一致，最新 20,494 个路径。[0bb479ee](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0bb479ee24bbcd40d855c1e25dd8524295d9e553)补充 Belief 余量和配对效用的静态审查。下面两次更新直接影响替代反传的判断。

## 147 个词的同目标比较

[08bbf878 的 v6 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/08bbf8788118ecef59c942977fd783c94f8ea2a2/research/wsp_continuation_20261226_e044/safe_action_margin_v6/execution_result/V6_RESULTS.zh.md)记录 ROG 上 27 个阶段和 20 个候选。只改原模型中三行及偏置，保护其余 4,177 个网络词。使用 32 个训练世界、16 个选择世界，所有判定通过才采用。五个 REPAIR 均无合格锚点，改动为零。以下计时从训练收据逐项相加，每行只计三个非零方案，不含编译、评估或无锚点的阶段。

| 方案 | 训练安全且严格改进 | 选择通过 | 求解 CPU 秒 | 拟合阶段 CPU 秒 |
|---|---:|---:|---:|---:|
| Direct | 3/3 | 0/3 | 0.2541 | 4.6041 |
| Head-Adam | 2/3 | 0/3 | 3.2262 | 7.5321 |
| APG | 2/3 | 0/3 | 3.3408 | 7.9265 |

Direct 相比 Head-Adam 的比值从求解部分 12.70 倍缩至拟合阶段 1.64 倍，相比 APG 从 13.15 倍缩至 1.72 倍。原报告的完整实验墙钟 78.62 秒覆盖所有臂，不能据此估计整轮替换的耗时比。Direct 使用解析导数，Head-Adam 的训练支持也只在头部。即便这次求解更快，也没有与完整网络反传在同等迁移质量下比赛。

| Direct 目标 | 训练 ΔJ | 选择 ΔJ | 选择不安全状态数 | 其中实际可达 |
|---|---:|---:|---:|---:|
| READ | +0.0056625 | 0 | 1 | 0 |
| WAIT | +0.0211509 | 0 | 1 | 0 |
| TERMINAL | +0.0502573 | −0.019406 | 12 | 1 |

即使只看可达状态，前两项仍没有严格收益，第三项同时退步且有可达的违规状态。取消全部安全行、只看旧占用的两个消融各有三个非零结果，训练验收均为零。无一方案选中。五个最终别名映射回同一份 172,222 字节 E6，未生成测试熵，新测试世界为零。

[复核程序](wsp38_review.py)从固定摘要的总记录追溯到封存、编译、训练、逐候选拟合、最终物化和终止记录。对所有 20 个候选在两套世界上，从公布的 mean、CVaR 和调用数用有理数重算基线、候选和差值，检查门槛、保护区摘要、半径与目标间隙。三项 Direct 的间隙上限与上游另一路 5,742 约束的对偶记录一致，最大约 2.25×10⁻²⁴。复核对象为已发布的数值和文件身份。未取得全部原始权重和矩阵字节，也没有重演 Actor、重生世界或重新训练。[复核输出](wsp38_review.json)中每个阶段的三项依次为 ΔJ、全部不安全数和可达不安全数。

## 新保护方向的小矩阵功能检查

[8d24b825](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8d24b8251f8479faa90508191fabe05ff6869b4f)冻结 Protected FisherGate 实现和固定小例。同次审查还确认旧代码的 4,287 个词含 4,128 个共享编码器词、147 个动作词和 12 个新增风险系数。旧实验确实用过反传，但不等于训练原 E6 的全部 4,324 个词。

[本分支检查计划](PFG_PLAN.md) · [计划提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/443e1c800c8b20e5c55f9f6857c3ed7f7200e77c) · [隔离启动器](pfg38_run.py) · [首次资格结果](pfg38_result.json) · [回归测试](test_wsp38.py)

启动器初版误将含协议在内的三个静审条目与两份程序直接比较，在创建工作目录与启动子进程之前拒绝。修正为三项全部核验。原资格程序和内核未改。唯一一次正式启动按原预算通过 14/14 项，NumPy 2.3.5，CPU 0.453 秒，墙钟 0.562 秒，最大驻留内存 23,936 KiB。三个方向与小矩阵有理数解的最大绝对差 1.11×10⁻¹⁶，三项正确放弃、五项正确拒绝。三次请求半径只验证申请增量，无法证明浮点加到旧权重后的实际位移。零模型前向、零新训练、零原生调用。保护投影能否留下有用方向，仍要看真实表示和保护子空间。

## 并行研究的成本边界

Chain 主线仍为 [660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e)。并行线[分段结果](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/f704c43d979e7a893ac8f34ab9960c1d62a77593)报告 32 次推进只保留 52,296 字节，同长度全拷贝为 776,952 字节。但冷读仍需 33 次原生装载、呈交 771,408 字节日志。[后续代码](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/ef0c8d478e6586cf6db5737383d6d42e4462d3a4)分批传递。Hepta 并行的[合并回执协议](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4a85d615c525947600217c51aa862a6985842576)分别计算逻辑消息与实际写调用，复用通道限定在同一会话。未独立运行这两项并行研究。

R37 指向 08bbf878 中的 research/wsp_continuation_20261226_e044/safe_action_margin_v6/execution_result。只需程序所列公开数值文件。回归核对已存算术结果，不触发第二次资格执行。

~~~sh
python3 -B wsp38_review.py "$R37" | cmp - wsp38_review.json
python3 -B -m unittest test_wsp38
~~~

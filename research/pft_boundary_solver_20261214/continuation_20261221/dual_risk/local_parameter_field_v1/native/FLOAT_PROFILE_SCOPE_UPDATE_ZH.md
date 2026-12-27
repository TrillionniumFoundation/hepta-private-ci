# HIA 浮点能力的范围补充

旧 `performance_next_v1` 的直接源码核查限定于本研究实际使用的编译器 pin `5d680b82367d77337b17fabf0f61dec6d2edb057`：该通用 direct Core 白名单不含 f32/f64/向量类型。这份旧记录和哈希保持不变，其结论不覆盖其他研究 profile 或后续提交。

新增公开证据来自 hepta-runtime 固定提交 `f3b7c04cc1471d53b688aa3bfeaecffad89eff44` 的 [HIA binary64 资格记录](https://github.com/TrillionniumFoundation/hepta-runtime/blob/f3b7c04cc1471d53b688aa3bfeaecffad89eff44/experiments/weight/hia_newlp_f64_native_20261221_0b80/README_ZH.md)。该记录使用独立 `hepta.hia.program.fp64_words_research.v1`，以 u64 承载 IEEE 位型，经 `f64.bits.mul.rne`、`f64.bits.add.rne` 发出 SSE2 标量双精度运算，并规定舍入和浮点环境恢复。

该固定记录报告原177个缓存世界的候选Q、动作和逐步binary64轨迹一致，完成240次资格/分块native调用。同时明确候选质量决定仍为 `REJECT_FRESH64_REGRESSION`，没有部署。因而现有证据已覆盖一个真实原生浮点研究子核；它没有完成本局部场的F64门距/除法/严格边界接入，也不能据此推出一般向量/GEMM、自动微分、训练或整体加速。

本补充独立读取上述固定README（Git blob `6560f32113fceeab062c0ef8b61ed30ab0f29fff`），未重新执行其native、模型或审计全部原始输出包。编译器研究profile的具体源码来源由主代理继续定位。本任务仍只推进旧轨迹计时包装，保持科学候选和冻结源码不变，不以新能力名称替代单独实现资格或模型质量门。

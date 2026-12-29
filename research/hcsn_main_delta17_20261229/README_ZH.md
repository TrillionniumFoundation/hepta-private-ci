# 编码损失和矩风险标量函数

主仓截止 1475073bd1d1262860d016f28a4cbc3aeee1d30d。复核 11 个提交的 42 条净变更，516,223 字节。另沿 Git 树读取 17bc5b8 的 V1 目录并逐项核对 9 个对象。compat.py 只替换兼容性脚本的 Git 字节读取函数，使用这些已核字节。计算公式和比较均按原脚本执行。

- 12 个 V2 单测和按 V1 生成规则恢复的 128 个标量值比较全部通过。逐项输入和前次兼容性归档一致。最大独立 Brent 差 6.22e−15 以内。仅验证标量矩到数值的映射，未据此认证 V1 梯度、聚合器和门控。
- 64 项耦合、16 项运输和 36 个有限编码模型通过，有限模型的最大逐阶段策略损失为 0.004045 以内。另在单步反例里，编码丢掉决定动作的一位后产生约 0.450909 的值损失。对真实干细胞的启示是要验证接口是否保留决策信息。这个合成例子无法给出真实模型缺失信息的量，也不能抵消已观察的跨任务失败。

M17 为上述新版本的独立检出，OUT 为新的绝对目录。运行前核对源码来源。以下从研究分支根运行。

```bash
set -e
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p "$OUT"
(
 cd "$M17"
 python -B -m experiments.multimodal_output_portfolio.encoder_abstraction_20261229.qualify --output-dir "$OUT/encoder_a"
 python -B -m unittest -v experiments.multimodal_output_portfolio.moment_ndu_risk_20261229.moment_risk_v2_tests > "$OUT/test_a.log" 2>&1
)
python -B -m tools.hcsn.main_delta17_20261229.compat "$M17" "$OUT/compat_a"
python -B -m tools.hcsn.main_delta17_20261229.check "$M17" "$OUT"
```

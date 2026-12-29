# 正谱权重在三个 CPU 环境中相同

从前次盘点到 47bb63e2d91d9511447086115368cbf6d1381b4c 有 10 次提交，按两个端点的净差逐一核验了 69 个 Git blob，共 1,397,005 字节。SOURCES.json 另列本次运行所取 40 个文件。CPU_a.json 是本次离线 CPU 作业的精简记录，原始启动器和 18 个源文件指纹一致，六组都通过。VERIFIED.json 列出本机独立复算与上游及归档 Colab 记录的比较。后者只作历史证据。

- R2 的 41 项检查通过。151 个正权重在三个记录间逐位相同，前缀取整后也等于此前冻结的 Q42 写入值。相同的算法在不同数值环境得到一致结果，不能据此判断任务优劣。
- 重新执行的随机更新过程资格检查通过 1,195 项。界依赖具体随机对象。例如 T 为 0.2、速率为 1 时，至少发生一次的概率为 0.18127，计数不能用时间逐路径约束。该检查没有采样共享 Brownian 驱动下的多模态联合创新。
- 另复核 128 个矩风险用例。在无范围限制的反例中，改善稀有高结果却使值下降约 1.53e-7。对后继读出仍须检查取值范围。HIA 预算守卫的 283 项来自已归档记录，原结论保留现状。

用该版本的独立检出目录作为 M13，OUT 指向新的绝对路径。以下命令从本研究分支根目录执行。完整上游 CPU 启动器另见 M13 下 tools/hcsn/qualification_20261229/run_cpu.py。

```bash
mkdir -p "$OUT"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$M13/tools/hcsn/analytic_target_20261229/qualify.py" --output "$OUT/analytic_a.json"
python -B "$M13/tools/hcsn/stochastic_renewal_20261229/qualify.py" "$OUT/stochastic_a.json"
(cd "$M13" && python -B -m experiments.multimodal_output_portfolio.moment_ndu_risk_20261229.qualify --output-dir "$OUT/moment_a")
python -B -m tools.hcsn.main_delta13_20261229.check "$M13" "$M13" "$OUT"
```

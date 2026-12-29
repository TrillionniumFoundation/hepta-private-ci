# 主仓第二十次增量核查

e43746e4 至 1f512e1b 共 16 个提交，净 57 条路径，679,572 字节。工作流指定的 15 个子目录有 238 个文件，共 10,091,695 字节。按 Git 树和本地 Git 对象逐件核对。先以隔离目录中的临时提交测试稀疏检出。它包含固定的路径集，并不冒充上游 commit。工作流列出的源字节相同。

1. 8 项输入回归通过。完整集合 39 项，省去随机更新子目录后只剩 37 项，受检入口在数值运算前拒绝缺件。保留 3 个合法零字节文件。第二次以完整输入运行单独 renewal，1,550 项通过，三次输入摘要一致。
2. 独立 CPU 主机使用 [79 个完整文件](SOURCES_79.json)，传入前后与本地清单逐件核对。原始运行器和各子进程代码均未修改。实际执行 8 个模块，含 4 个 PyTorch 长时程测试、42 个时间记忆、41 个解析编译、1,550 个续更新风险和 195 个正权重检查。全部模块通过。完整数值运行器内部耗时 8.84 秒，未含工作区准备。保留[进程摘要与输出摘要](REMOTE.json)，未保留所有原始子输出。
3. 另在本机独立运行 opt-in moment risk V3 的 9 项有界测试，含 900 位参考。未将 V2 的 128 例计入 V3。新增检查只能支持该输入范围和任务。
4. 本次是 CPU 源码核验，使用 NumPy 2.3.5、SciPy 1.17.0、PyTorch 2.9.1+cpu 和 mpmath 1.3.0。上游 workflow 指定前三项为 2.2.6、1.15.3 和 2.7.1，不能替代相同依赖版本的 GitHub Actions 收据。没有 GPU 训练、模型质量或端到端 RSI 收益结论。

在主仓 1f512e1b 的独立 Git 工作副本运行以下命令，OUT 为全新输出目录的绝对路径。最后一条在本研究分支的工作副本根执行，SRC 指前一工作副本绝对路径。check 检查已存远端收据，同时复算本地数值输出。需单独对照 FULL 下的 SUMMARY.json 以验证新全量执行。

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
mkdir "$OUT"
Q=tools/hcsn/qualification_20261229
python -B -m unittest discover -s "$Q" -p '*_tests.py' -v > "$OUT/input.log" 2>&1
python -B "$Q/run_cpu.py" --output "$OUT/renewal" --renewal-risk-only
python -B "$Q/run_cpu.py" --output "$OUT/FULL"
python -B experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/moment_risk_v3_tests.py > "$OUT/v3.json"
cd "$RESEARCH"
python -B -m tools.hcsn.main_delta20_20261229.check "$SRC" "$OUT"
~~~

# 继承验证损失的实际费用

[事前规则](REG50_DESIGN.md) · [锁定样本](REG50_LOCK.md) · [预测结果](REG50_RESULTS.md) · [逐项复核](reg50_cost.py) · [读数汇总](reg50_cost.json)

**与 GEPA 0.1.4 比，访问数、冷进程和常驻计算三项费用门均通过。** 同样的比较放到重置方法上，两台主机都至少有一项冷进程中位数超过 1。此前继承失败的结论不变。费用限于这批任务的计算与标签访问，不包括开发、下载、编译或生产服务。

## 运行和配对

N 继承验证统计量，R 只使用当代验证统计量，两者均可选择任一获准端点和整数步长。E 实际运行 GEPA，按它提出的每个请求单独调用同一库的块计量函数。24 个站代上 N 与 R 都为 1440 块、72576 次标签读取，E 为 1696 块、82944 次。逐站代均不超额。各臂独立拟合，使用相同的输入与版本读回路径。每台机器在同一逻辑 CPU，三臂六种顺序各执行一次再逆序重复。每种模式 2 台 × 12 组 × 3 臂，共 72 次。下表按每组先做比值再取中位数。

|机器与比值|冷 CPU|冷墙钟|冷峰值 RSS|常驻 CPU|常驻墙钟|
|---|---:|---:|---:|---:|---:|
|ROG N/E|0.87850|0.86586|0.88015|0.67889|0.67859|
|Pocket4 N/E|0.83809|0.80379|0.86653|0.61552|0.61559|
|ROG N/R|1.01422|0.99539|0.99924|1.00682|1.00661|
|Pocket4 N/R|0.98411|0.98397|1.00065|0.98987|0.98729|

[冷进程](reg50_timer.py)按 wait4 计用户和系统 CPU、峰值 RSS，墙钟含子进程启动、输入和校验。保留 [ROG](reg50_timer_r.json) 与 [Pocket4](reg50_timer_p.json) 全部数据。ROG 的 N/E 冷 CPU 和墙钟分别只在 9、10 组严格小于 1，最大值 1.477、1.455。并发负载未隔离。中位数通过不能推出每次都更快。

[常驻](reg50_warm.py)共用已解析输入，逐次重建拟合、查询、状态和输出，计这四段的 CPU 与墙钟。排除初始化、读文件和事后评分。[ROG](reg50_warm_r.json) 与 [Pocket4](reg50_warm_p.json) 的常驻 CPU 及墙钟 N/E 在各自 12 组都低于 1，任删一组后的两个比值中位数均低于 0.68。相对 R 的常驻差异很小，ROG 上 12 组中 N 只赢 2 组。这里没有同工作量下稳定的继承加速证据。

## 保持计费和输出不变

[批处理扩展](reg50_host.rs)复用[上一轮](reg49_batch.rs)及[筛选内核](nyc_grid.rs)。[调用层](reg50_bridge.py)每站代仅传入当代头表、B 的 504 个带标签位置和至多三组各 21 个整数。Rust 使用 i128 计算合并二次式并调用 HIA 的损失、步长与取整函数。[计时实现](reg50_worker.py)逐代强制重建全部已保存输出表。校验器逐一比对请求摘要、费用、选择、状态、版本、C 输出和平方误差。两机两种模式的三臂输出摘要均为 `8f0693fa5ac30e50b009c21673d043a9f7407d89d50ccda7af4f33b868611a01`。

[差分测试](reg50_native_test.py)的[两机结果](reg50_native_test.json)逐字节相同。60 组覆盖 3600 项块查询、1260 项统计量、11520 项位置，另拒绝 26 项非法输入。扩展文件 SHA-256 为 `36d77f3e90b0960db53ff1ef5f2974e5ac8b46b93294c85bf14995f9fd695539`，本次 ROG 与 Pocket4 共享库摘要分别为 `c47cdcef6ad68848ed9df0a0713079cddd111c11b5bc2a94b8db954aca021987` 和 `4a353c60524bdf2457aaa817aae345a4b482b74a22c8c4d1a52f1d05cb38891d`。

在本目录执行。AB、C、WHEEL、NATIVE、STEPS 沿用[原始记录](REG50_LOCK.md)及[评分](REG50_RESULTS.md)，LIB 指向各机新文件，HOST 取 r 或 p。汇齐两机四份原始计时后执行末行。保留仓库里的原始计时即可精确复核已报数值，重新计时会产生新的读数。

~~~bash
set -eo pipefail
export MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
cat reg49_batch.rs reg50_host.rs > combined.rs
rustc --edition 2021 --crate-type cdylib -C panic=abort -C overflow-checks=yes -O -Dwarnings combined.rs -o "$LIB"
SIG=$(sha256sum "$LIB" | cut -d ' ' -f1)
python3 -B reg50_native_test.py "$NATIVE" "$STEPS" "$LIB" "$SIG" | cmp - reg50_native_test.json
for v in reg50_timer reg50_warm; do
  python3 -B "$v.py" "$AB" "$C" "$WHEEL" "$NATIVE" "$STEPS" "$LIB" "$SIG" > "${v}_${HOST}.json"
done
python3 -B reg50_cost.py . reg50_timer_r.json reg50_timer_p.json | cmp - reg50_cost.json
~~~

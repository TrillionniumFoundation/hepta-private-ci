# 常驻计算的实测与批处理

[预先约定的冷进程结果](REG47_COST.md) · [精度与继承](REG47_RESULTS.md) · [统计复核](reg49_stats.json) · [摘要核对程序](reg49_stats.py)

**复用原始数据和一次初始化后，原来的历史混合比正式 GEPA 更耗 CPU。只缓存比率仍然较贵。以相同整数预测表和同一批原始行给双方提供编译版接口后，两机 24 个三元组中主方法的核心 CPU 和墙钟均低于外部方法。** 相对等权重置约多耗 3%。这是看到前轮开销后做的工程实验，不能替换预先注册的冷进程数据。单独比较执行速度也不能补足继承证据。

## 控制了什么

每种实现每机在同一进程里一次读取原始记录和依赖。对于三臂 E、N、R，用六种排列及其反序，每臂独立重做 24 个站代的拟合、查询、更新和输出，各重复 12 次。E 是未改动的 GEPA 0.1.4，N 为历史混合，R 为等权重置。表格中单位为毫秒，分臂为四段 CPU 之和的中位数。比值逐组计算再取中位数，不能用单列中位数直接相除。

|主机|实现|E|N|R|N/E CPU|N/E 墙钟|N/R CPU|N/E CPU 胜出|
|---|---|---:|---:|---:|---:|---:|---:|---:|
|ROG|[原常驻](reg48_warm_r.json)|42.881|55.927|54.354|1.3054|1.3035|1.0252|0/12|
|ROG|[局部缓存](reg49_memo_r.json)|67.255|79.496|75.954|1.1515|1.1514|1.0570|1/12|
|ROG|[批处理](reg49_warm_r.json)|67.126|50.465|49.747|0.7311|0.7295|1.0323|12/12|
|Pocket4|[原常驻](reg48_warm_p.json)|54.401|64.737|63.874|1.2724|1.2724|1.0281|1/12|
|Pocket4|[局部缓存](reg49_memo_p.json)|61.686|56.533|55.779|1.0693|0.9981|0.9946|5/12|
|Pocket4|[批处理](reg49_warm_p.json)|62.693|39.067|38.412|0.6672|0.6670|1.0293|12/12|

[原常驻执行](reg48_warm.py)保留跨宿主边界逐个调用比率、中心质量和取整的路径。[缓存](reg49_memo.py)利用冻结模型的计数、分母和先验完全决定比率这一性质。每站代最多 24+1+4+48+96+32=205 个不同键，缓存上限为 256，站代间清空，三臂同样使用。

[批处理调用层](reg49_native.py)把有序的 192 × 6 整数表与 504 个观测打包给[独立 Rust 宿主](reg49_batch.rs)。E 每次按指定的头和块读取原始观测并计分，重复调用也重新计分，不能看未购买的其他块损失。N 和 R 在每块为六头各评分一次，复用无标签距离、[原中心筛选](nyc_grid.rs)和 HIA 的 linloss、regmass、regquant。linratio 仍用于外层拟合。R 每轮将先验清零，批处理仍返回可供检查的下一状态。主要收益是合并了逐项调用和循环。批处理将部分更新挪到查询调用内部，应比较四段之和。

[最终常驻版本](reg49_warm.py)只适用于每批 21 天各 24 条的完整 B。尺寸、顺序、周末位、整数范围或状态不符合时拒收。这里没有替换普通 Agentd 的读写路径。程序间的时钟、主机后台负载、Python 和 Rust 版本差异仍在。未度量常驻峰值内存。早期开发版也核对过输出，正式比较只采用完成额外输入约束的批处理版。

## 正确性与复现

三版共 216 次执行。输入和所有运行结果统一核验，站代映射、查询、状态、恢复与 C 的输出摘要必须和先前独立核对的冷进程记录相同。两机各两次的[独立合成检查](reg49_test.py)和[记录](reg49_test.json)逐字节一致。36 组中含全平分和历史边界，核对 2160 个查询分数、16632 个状态和 6912 个取整位置，拒收 24 种异常，不得在失败时改写输出缓冲区。

Rust 源文件两机构建前经 rustfmt 核对，SHA-256 为 `026660f921d523afa9e113c5db3260b1d302e5aea6c16f9baf6b48b5abea7bc4`。编译产物只用于研究运行。ROG 的动态库摘要为 `199ce4b5104c59d2c6e5c61ec5c718ef09913d1936a83d561caf3b3178a31d4b`，Pocket4 为 `7a9617bf7224573bcdbc1396544c14a61cdca645f47ae04cc7d6ef91a2678cee`。每台机器分别运行以下命令，在两机结果集齐后执行末行。变量沿用[原成本配置](REG47_COST.md)，OLD 和 OLD_SIG 为原筛选库及摘要，HOST 取 r 或 p。

~~~bash
set -eo pipefail
export MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
rustc --edition 2021 --crate-type cdylib -C panic=abort -C overflow-checks=yes -O -Dwarnings reg49_batch.rs -o "$LIB"
SIG=$(sha256sum "$LIB" | cut -d ' ' -f1)
python3 -B reg49_test.py "$NATIVE" "$EXTRA" "$LIB" "$SIG" | cmp - reg49_test.json
for v in reg48_warm reg49_memo; do
  python3 -B "$v.py" "$AB" "$C" "$WHEEL" "$NATIVE" "$EXTRA" "$OLD" "$OLD_SIG" > "${v}_${HOST}.json"
done
python3 -B reg49_warm.py "$AB" "$C" "$WHEEL" "$NATIVE" "$EXTRA" "$LIB" "$SIG" > "reg49_warm_${HOST}.json"
python3 -B reg49_stats.py .
~~~

# 低分差追加同伴的开发结果

[协议](REQUEST_PLAN.md) · [实现](request_gate.py) · [校准锁](request_lock.json) · [结果](request_result.json) · [计时](request_timing.json)

不启用这条新路由。保持[原学生](README.md)，从全局头生成，取其各步前两名分差的最小值。在选择集上，增加询问成本后选出最小分差低于 0.05 才再询问全局加入口平均头，备选的最小分差必须严格更大才换。没有合并原始分数之前的跨模型置信度校准，分差可比较性本身就是本轮检验的一部分。

[锁定版本](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4fc74ed59a3a2edac2dd6e00929e3d10acb7ea18)的选择分数为 48.125%，相同组的全局头为 45.917%。在已暴露的 142 条评分请求上，39 条触发，17 条改变，纠正 2 条且失去 5 条。组均值 38.083%，全局 39.50%。触发多计算 180 个头，按每请求额外头读出 0.005 扣减后为 37.4495% 左右。八轮交替顺序的解码墙钟中位数为 13.82 ms 和 5.67 ms，均不含文本特征。没有并行网络测量。0.005 是开发实验计价参数。

相似度次高的同伴始终与入口合作得到 30.333%，同度固定随机备选为 27.125%。每次都用全局加入入口为 36.292%。本次 457/1200 与[上轮入口上界](FRONTIER.md)数值相同仅为巧合，策略类不同。原读出未变。后续应利用独立结果或纠错训练选路，评估代价包含所有替换错误和触发成本。

按[初次环境](README.md)运行以下命令。

~~~bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
out=$(mktemp -d)
python3 -B request_gate.py "$BFCL_DATA" "$out/lock.json"
cmp request_lock.json "$out/lock.json"
python3 -B request_gate.py "$BFCL_DATA" "$out/result.json" request_lock.json "$out/time.json"
cmp request_result.json "$out/result.json"
~~~

# CJ06 延迟信用接入 HIA

[来源及构建](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e4522dc575ebddcadbc98e17f74ce202b5aa1e90) · [Rust 端口](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/cc0502060516f976ca73a1e1383656e057af362e) · [双构建](forecast_hia_lock.json) · [独立有理数核对](forecast_hia_check.json) · [宿主联测](forecast_hia_live.json)

[前一轮](FORECAST.md)已经能从实际请求和消费历史重建两组资格与调制量。本轮把同一份数据送入上游已有的 [HIA 时间信用模块](../../hia/neuron_temporal_credit.hepta)。在两个独立的调用场景中，59 次反馈和 12 次投影的状态字、计数、衰减、累计值、裁剪和最终增量都一致。三项 Rust 包共 969 项通过，8 项跳过。算术一致性只解决一个实现问题，未改变模型，没有证明反馈源独立、增益、吞吐或 RSI。

## 一条轨迹如何核对

[可选入口](../../codex-rs/hepta-neuron/src/cell_temporal_forecast.rs)先重建同一份合法提案。[校验函数](../../codex-rs/hepta-neuron/src/plasticity/forecast_native.rs)按操作 ID 排序，只为已配对且未超时的项发送反馈。另一端永远看不到完整日志、用户原始请求、模型名或写权限。最后一次预测保留为未观测。即使零条反馈也执行最终投影。每次反馈传 216 字节，每次投影 144 字节，响应均为一个 64 位状态字与 80 字节。状态字须精确等于 80。

记 \(M(x,y)=\mathrm{round}_{\rm even}(xy/2^{24})\)。在两个单位投影、一个公共调制量的受限场景，令 \(d\) 为按平方倍增逐步舍入得到的衰减。轨迹资格为 \(x_j\)，学习率 \(\eta\)，调制量 \(m\)，每组计入 \(M(M(M(x_j,d),\eta),m)\)。关闭资格时该项为零。对每个分量先夹到组上限，所得一范数 \(N\) 超过总上限 \(B\) 时，向零截断 \(v_j B/N\)。故导出的绝对值和至多为 \(B\)。逐步比较投影前的和能发现最终会被夹到同一端点的错误。该结论只对应已检查的算术域与舍入顺序，任意重排定点乘法可能改变结果。

[两轮构建脚本](forecast_hia_build.py)读取上游提交 `8c1456bad6b6169c68591fece26f2da111d82b06` 的模块、ABI 及目录，校验本地两份源文件。分别按 [旧编译器](https://github.com/TrillionniumFoundation/Hepta/commit/ef784f65c50bcc3c72ffffbb715caadcf0f96b44) 与 [候选编译器](https://github.com/TrillionniumFoundation/Hepta/commit/62649f3b05e84ef1309837de52958ca6df8fb923) 的 Git 树核对 241 和 309 个程序包文件以及五份资源。两者实现摘要不同，生成同样的核心程序、目标文件、60,576 字节动态库和 48,135 字节代码。构建必须显式申请容量 1,048,576 的 `f0` 缓冲区入口，仅导出标量函数无法完成调用。两次从空目录生成的清单和映像相同。

[数值复核](forecast_hia_check.py)使用 Python 有理数和独立整数缩放。两个映像各测同一组 21,991 条反馈、2,791 次投影、160 个短输出，其中 128 条多步链最长 1,024 次累加，覆盖 808 个组裁剪和 605 个全局缩放。短输出覆盖两种请求的 0 至 79 字节，要求状态为 4,294,967,294，原输出保持不变。长链只测底层算术，CJ06 接口仍限制为 64 条观测。

## 联测边界

- [常规测试](../../codex-rs/hepta-neuron/src/cell_forecast_native_tests.rs)逐字节改变两次 80 字节返回，另改高位状态、调用后映像身份并模拟断开。拒绝的调用不能改变日志头。冻结评估用途在传输前被拒绝。
- [数值进程](forecast_hia_peer.py)由宿主校验动态库、封存副本并复读实际加载代码。四进程原始样例产生 3 次累加和 4 次投影，含复查、空反馈或对照。另一条 8 观测样例包含正负值、四种衰减及两种资格处理，产生 56 次累加和 8 次投影。原 [21 库候选](CANDIDATE.md) 仍独立加载，三种协议的预测、订单、调用计数、传输量和四阶段交互摘要均保持一致。明细摘要包含时长，会变动。
- 额外一库由另一个端口按独立清单加载。这一实现是 Rust 与 HIA 同算并核对，返回 Rust 提案。不能从端口自报的身份推出远程可信执行。未经核验的默认安装没有取得采用权。两次套件各为 Neuron 439、Agentd 340、学习产物 190 通过，不叠加。随后执行 `just fix -p codex-hepta-neuron` 与 `just fmt`，前者未改变九份输入，后者改变七份。记录分别保留格式化前后的摘要。

## 复现

沿用[候选复现](CANDIDATE.md)的 `repo`、`lab`、`work`、公开输入和 21 库构建。`repo` 须有上游提交，`work/Hepta` 须含两个编译器版本。分别把两次 `git archive` 的 `hepta`、`pyproject.toml` 和构建脚本列明的四份 docs 资源解到 `old` 和 `new`，保持目录名。输出目录需为空且尚未创建。宿主使用 Linux x86-64 及仓库的 Rust 测试环境。

```sh
set -eu
python3 -B "$lab/forecast_hia_build.py" "$repo" "$work/Hepta" "$old" "$new" "$work/credit"
cmp "$work/credit/manifest.json" "$lab/forecast_hia_lock.json"
python3 -B "$lab/forecast_hia_check.py" "$work/credit" > "$work/numeric.json"
cmp "$work/numeric.json" "$lab/forecast_hia_check.json"
python3 -B "$lab/forecast_hia_peer.py" "$repo/codex-rs" "$work/image21" \
  "$work/orders/visible.json" "$work/orders/store.json" "$work/credit/candidate/neuron_temporal_credit.so"
```

# 两个 JS 运行时、Python 与三份不可行证书

[最小步长推导](pf_minimum_zh.md)在真实 CPU 上分开做三件事。旧核与上游原版 linear_feasibility.py 分别按原摘要和[上游提交](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/65685577b4087f50ecc77751ec98e31990988451/tools/parameter_field/linear_feasibility.py)核对。

1. [CPU 实物回放](pf_minimum_cpu.json)重建 66 组读出，回输 396 步全部按指定序列完成，最小有符号差为 0.25000000000388534。预算 12 仍只覆盖 24 组。有限旧查询变化峰值 1.99999206×10⁻⁶，只比界限小约 7.94×10⁻¹²。保守目标的网格最优性不能当作任意原生核的通用保证。
2. F32 差值减回在第 9 号正行的 7 组出现不等。恢复预存的六行原字节后，66 组都恢复整表、旧轨迹与模型身份。此为本机重放，保留了直接减法的失败对照。
3. 快核以 510 个更短序列核查前缀分类。九步障碍由归档轨迹和本机 Python 轨迹各得到一套有理证书，均由上游核验器通过。慢核同串最小实际间隔 0.25000086。该任务给出已知串的写入能力边界。

[跨运行时复验](pf_minimum_compare.json)保留 Node 22.24.0 和 V8 原文不同的事实。Node 重建的 JSON 比原件多 3 字节，90 个标量不同。66 组实存行及网格代价完全相同，间隔最大差 2.274×10⁻¹³，没有跨过任何 0.25 判定。反例轨迹有 21 个浮点值不同，引起 8 个余子式乘子与 8 个扰动上界变化。重新从 Node 结果取矩阵和乘子提交同一个上游核验器也通过。三次均另将首乘子加一验证拒绝。不能跨运行时随意混用矩阵与乘子。

```sh
sha256sum -c pf_minimum_cpu.sha256
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -IB pf_minimum_physical.py "$CPU"
python3 -IB pf_minimum_compare.py "$CPU/tools/parameter_field/linear_feasibility.py"
```

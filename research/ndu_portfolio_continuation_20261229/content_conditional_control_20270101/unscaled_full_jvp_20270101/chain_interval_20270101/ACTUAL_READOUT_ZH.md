# 固定策略链的区间输入：实际资格

## 结果

冻结 `62ddb7402d116187cde92337af206cb7d0dd120bf45b39b86fc86a0ff5f63d50` 完成唯一一次执行，exit 0、passed=true。9 源 59642 B；4 个新增 Python 模块 570 行；3 件 basis 保持 c767 原字节。旧 c767 15 根和 v1 180 根没有重跑。

本轮实际 8 次 node enclosure：原三期两状态链 6 节点、零-rate 边界 1 节点通过；合法宽输入 1 节点按预声明值门拒绝。另 2 次纯矩检查通过。没有新 point inverse 提议搜索、参考逆根、模型、native、owner 或 HIA 调用；8 次 H 残差外包围和 7 次 JVP 外包围仍是实际计算。

| 原件 | bytes | SHA256 |
|---|---:|---|
| actual_62ddb740/RESULT.json | 129365 | 72c117c800d1f5bd298f0de03f51ca8665eae98c8c44a72bbb0b5e627433d67c |
| actual_62ddb740/EXECUTION_RECEIPT.json | 4383 | 7ac16eae0d6276f7af69dfd706028a8138a4527ce84714986deefff1898637ed |
| actual_62ddb740/stdout.log | 913 | 0f13ebfbee8f10fabecc159c0b16bc14b3978ba4d0057cd1a799f20abb5610cd |
| actual_62ddb740/READBACK.json | 3622 | dcbe08f34d3c3101741dd1d4c54b76d0a6d39c9e17e871047aaf7967b921d7c8 |

stderr 为空，源码与两封存输入前后身份相同，子进程已回收。内部 elapsed 0.08338195500255097 秒、外层墙钟 0.22254081199935172 秒，低于原 60/70 秒上限。外层配置单 CPU affinity、2 GiB address-space 限额；这里不将其描述成 cgroup 内存隔离。

## 从单节点到整条链

c767 认证单节点给定 F64 输入的方程。本次实际沿每一层传递 U/Z 区间，父节点 mean、variance 与方向导数使用区间，不把 child midpoint 当成精确值。独立读回逐字核验了层间连接。

原三期固定策略的 h=(1/4,1/4,1/2)、dh=(1/32,-1/64,-1/64)，sum(h)=1、sum(dh)=0。其余 profile/rate/fee/叶输入和方向取自原封存夹具。Fraction 检查了两侧 |t|<=1/16 的可行邻域。

最终提议仍是原 F64 words：value=-0.34262214509997224，JVP=0.034779932267991996。新整链区间相对这些提议的误差上界为：

- value 不超过 2.248413416124615e-16；
- JVP 不超过 1.793327351553953e-17。

以上显示界向上舍入，完整有理数与区间端点在 RESULT。两者通过事先固定的 2^-45*(1+abs(value)) 与 2^-42*(1+abs(JVP)) 门。旧 Decimal80 forward/中央差分仅作有限诊断，没有替代外包围证明，也没有新求解。

## 边界与保留的拒绝

零-rate 例 p_event=0、dp_event=1/4，方差为 0 而方向方差约 0.04；实际保留该 mark 的方向贡献，value 包含原 F64 -0.7、JVP 包含精确闭式约 0.09。只证明右侧 t∈[0,1/16] 可行。

跨零平方例得到方差 [0,1/16]，平方下界保持 0。同 child 的随机 fee 例消共享 U/Z，但保留不同收费 marks，区间包含 p*(1-p)*fee² 及其 Fraction 方向导数，没有把费先平均。

宽输入 U=[-0.9,-0.1]、提议 -0.5 时，实际父根区间仍为 [-0.9,-0.1]，误差 0.4，超过固定门约 4.2633e-14，记录 parent_value_error_gate 拒绝。该次 H guard=1、JVP guard=0；没有调门、缩窄输入或重试。

## 实际账

| 项 | 实际 |
|---|---:|
| law attempts / completed | 10 / 10 |
| node enclosure / accepted / rejected | 8 / 7 / 1 |
| pair terms / square enclosures | 22 / 22 |
| same-child cancellations / zero-p pairs | 8 / 2 |
| F64 word conversions / child checks | 188 / 36 |
| H / JVP guards | 8 / 7 |
| 实际 exp / ln / sqrt 端点调用 | 30 / 46 / 12 |
| 新 point / reference inverse solves | 0 / 0 |
| 新模型、native、owner、HIA 调用 | 全为 0 |

law_seconds=0.004440873977728188，node_seconds=0.013129242972354405，node_call_seconds=0.01729622700077016；node_call 包含相应 law/node，时间有重叠，不相加当墙钟。

## 独立复核与复现

readback_chain.py 不导入候选，不调用 exp/ln/sqrt 或逆求解。它固定原 RESULT SHA，以 Fraction 重核成对矩、同 child 消元、残差球与全局界的交集包含、N/D 区间除法、门、层间 U/Z 及费用。超越函数包含仍依赖已审阅的 directed_decimal 源和舍入合同。另一审阅者独立完成 76 项只读核查，未运行新 H/JVP/逆根。

Git 无需重复 3 件 basis。设 C 为本目录、V 为原 c767 v2 源目录、NEW 为不存在且父目录已存在的新目录：

```sh
python -I -B C/assemble_chain.py --candidate-root C --basis-root V \
  --freeze-sha256 62ddb7402d116187cde92337af206cb7d0dd120bf45b39b86fc86a0ff5f63d50 \
  --output-dir NEW
```

装配只核 hash/AST。数值入口为 NEW/qualify_chain.py，必填 --freeze-sha256、--sealed-candidate（c767 原 RESULT）、--historical-reference（原 JVP_QUALIFICATION）、--output（新路径）；外层另实施 70 秒和单 CPU。再次执行会产生新的 8 次包围，不能称为本次原始记录。只读入口 readback_chain.py 使用 --candidate-root NEW --output 新路径，要求保存原 actual_62ddb740/RESULT.json 和 EXECUTION_RECEIPT 布局。

本资格认证固定有限 topology、固定策略、声明叶包围和同一方向下的递归包含。它不证明条件律校准、控制 argmax 可微或 Bellman 最优性，不保证任意合法极端输入在固定精度中成功。数值区间宽度没有被当成新增随机性加入 v。模型质量和 owner 的其他接线 blocker 不因本资格而自动闭合。


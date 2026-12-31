# 把五字纠错读入第六代查询链

[编码证明及穷举](packet_distance_zh.md)与 [HIA V9 执行](packet_vm.py)分开核验。调用者提供准确的分帧位置。低五位、高五位及三个冗余字作为连续输入，以一个额外时刻冲刷，仅保护被延迟读回的五字。以整帧 30 个 Q20 数为 HIA 参数，所以并未实现最小 15 位的流式状态。先检查范围、就绪和位幅度，再以布尔比较和整数选择实现符号异或，输出地址与是否进行了纠错。

[HIA 人工输入](packet_vm.json)取八个地址，完好输入 8 个，单错 1,240 个，双错 1,240 个，边界无效 720 个，全部符合预期。[实际模型输入](packet_physical.json)用完整 0.1B 权重 24 层前向，CPU 执行。1,017 个不同地址分别送入完好、单错和双错各一次。单错覆盖全部 155 个位置与异或差值组合，双错覆盖全部 10 种位置对。完好全过、单错全纠、双错全拒。另有 30 个未就绪前缀被拒。该物理试验按地址选一种扰动，不等于在全模型上重跑 JS 的近千万双错组合。

再把 26 个城市地址串成连续 130 字，每包扰动一字，最后统一冲刷一次。HIA 从主干连续读回 130 个符号，逐包修复，再以同一权重从独立冷态查两跳。26 行内容与 [已执行的清单](meta_routes_zh.md)一致，未触发设备操作。最低对齐幅度 28,041 个 Q20 单位，超过 10,486 的验收线。

三字变更会越过保证范围。原地址 1，收到 [2,0,2,2,1]，真实前向和 HIA 均将其恢复为 2。收据中的总修复次数 1,044 包含这一次错误修复，不能用修复标记代替正确性。篡改、错位和插删仍需独立约束。另见[七字版本](packet_distance_sync_zh.md)，其证明尚未自动延伸到本次运行。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -IB packet_vm.py | cmp - packet_vm.json
node meta_routes.cjs | python3 -IB packet_physical.py "$WEIGHTS" "$OUT/final6.bin" "$TYPED_READ" | cmp - packet_physical.json
node packet_physical_check.cjs
```

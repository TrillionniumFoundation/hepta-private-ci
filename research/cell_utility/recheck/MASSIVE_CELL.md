# 四个原生 Cell 保持了三种策略的决定

[预案](MASSIVE_CELL_PLAN.md) · [源码版本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fa24ba17912cf340026b16662e2a3682af198858/codex-rs/hepta-neuron) · [隔离构建](mass_workspace.py) · [原生示例](mass_cell.rs) · [独立验算](mass_cell.py) · [结果摘要](mass_cell.json)

**14,912 次共享表示回放，59,648 次 Cell 求值，894,720 个动作分数逐列相同。** 独立整数验算只用有符号 64 位矩阵乘。每次先以绝对最大值检查 64 项和不会溢出，除法按向零截断。原生库用受检 128 位累加。三组中均拒绝了不同代次、不同编码器、未入批的 Cell 和摘要对应权重的一位变化。所有模型复跑的完整 JSON 摘要均为 `cfeaf4fd1223bdaddb6091565c30d3c72b940b0028136ffa2d8893e2da694f2d`。保存输入输出摘要，完整数值流在本地重建，未上传表示矩阵。

|头部策略|输入行|可证明首选不变|最大分数差|第一批新六语|第二批新六语|
|---|---:|---:|---:|---:|---:|
|[M 单位化](MASSIVE_DIRECT.md)|3504|3504|1.300×10⁻⁷|365/1392|未测|
|[E5 名称偏移](MASSIVE_MENU.md)|5704|5704|2.967×10⁻⁷|610/1392|657/1320|
|E5 加正确领域|5704|5704|2.615×10⁻⁷|634/1392|657/1320|

### 保证的范围

令 Q=2²⁴。对原浮点数按最近偶数取整后，每个数的误差至多 1/(2Q)。展开两项乘积再加上截断，单列绝对误差至多

$$
E_i=\frac{\lVert x_i\rVert_1+\max_j\lVert w_j\rVert_1}{2Q}
+\frac{64}{4Q^2}+\frac1Q+10^{-9}.
$$

最后一项留给 binary64 算术。以坐标绝对值不超过 8、128 次正常舍入计，内积误差上界 4096 × 128 × 2⁻⁵³/(1−128 × 2⁻⁵³) 小于 6×10⁻¹¹，另留足范数求和与比较的舍入余量。实测所有行原始前两名差严格大于 2(Eᵢ + 59×10⁻¹⁰)，其中额外项覆盖旧浮点平局规则。全部整数决定唯一。按分数优先、编号小者优先组成全序，每组最大值的最大值等于并集最大值。证明只针对已锁定的输入与权重，未覆盖任何新表示或训练变化。

每个 Cell 返回 15 个 8 字节分数时总计 480 字节。固定分组且使用 8 字节分数与 1 字节编号，每组只回第一名共 36 字节。实际试验保留全量分数以核对，未测网络。单次转发 64 个 8 字节特征给四端另需 2048 字节，四个 32 字节动作摘要又需 128 字节，另有请求身份、版本声明、授权与同步开销。原生 owner 在本地每行恰调一次回放驱动，驱动只原样转交已归档表示。编码器标记标识回放族，无从证明第三方执行了某个检查点。价值与不确定性行均为零，不能当作置信度。M 的第 64 坐标在单位化前为 1，之后随行变化。

### 复跑

用能读取固定提交树与对应文件对象的 Git 仓。可将同一个完整仓库传入两次。MASS 目录按前两份报告固定。命令从本研究目录运行，输出目录需为新建。

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B -m recheck.mass_workspace "$TREES" "$BLOBS" n53b
mkdir -p n53b/hepta-neuron/examples
cp recheck/mass_cell.rs n53b/hepta-neuron/examples/
(
  cd n53b
  cargo test --offline -j 3 -q --workspace
  cargo test --locked --offline -p codex-hepta-infer-core --lib bounded_single_writer_history -- --ignored
  cargo build --locked --offline -j 3 --release -p codex-hepta-neuron --example mass_cell
)
python -B -m recheck.mass_cell "$MASS" n53b/target/release/examples/mass_cell | cmp - recheck/mass_cell.json
```

ai395 上 rustc 1.95.0。选三包与原 Cargo.lock 共 219 个文件，清单摘要 8f8411138c91d31df8f43419257735996c65b0338c5ebc336e40b4c582eb90df。裁剪工作区后的锁文件摘要 34ab09926ec9727da0d5f93da3ede6e151abe9168c48497d140c34ef4515330d。依赖须已缓存。首次隔离清单误设了额外的 unsafe_code 禁止规则，分配探针编译报九处错误。重新按上游 resolver 2 与空的 Rust lint 表生成，未改三包原文件，527 项通过。另单跑默认忽略的有界磁盘测试一项通过，1024 条时全部恢复，单写入者、无压缩。没有运行全仓 CI 或验证生产晋升。

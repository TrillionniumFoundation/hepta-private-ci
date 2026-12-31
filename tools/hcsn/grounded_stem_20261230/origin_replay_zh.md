# 只用固定源和已有计数重建 520ed306

当首次工作区不可用时，已在两个 Linux x86_64 工作站上独立执行恢复。两台机器都从代码直接填充 208 个初始张量，共 100,824,092 个 F32，初始版本都为 e9f36dae。三次实验的 1,017×1,017 逻辑矩阵和加入载波及地理关系后的实体版本 5949ffd8 也相同。未调用反向传播、教师模型、GPU 或原始用户记录。完整恢复只在第二台复现。

|计算环境|新前置层尚未填数位|填完后的实际 SHA256 前缀|与已发布动作摘要一致|
|---|---|---|---|
|工作站一，Python 3.12.3，NumPy 1.26.4，系统 BLAS|c84cdb18|ea9fb7e4|否|
|工作站一，Python 3.12.3，NumPy 2.3.5，OpenBLAS Haswell|d3a7eaef|43a8d276|否|
|工作站二，Python 3.14.4，NumPy 2.3.5，CPU 支持 AVX-512|8f51193c|520ed306|是|

三行均逐项比较了旧表和新的 1,216 个数位，129 个动作的整数输出都正确。动作摘要还包含浮点原始值，前两行未过。差异在构造前置层后已能观察到。两台主机软硬件都有差异，不把原因唯一归为某条指令。没有把不同版本伪装成可直接通过原装载器的文件。[原始结果](origin_replay.json)给出完整值。

## 按发布记录恢复

先按[文件固定清单](star_stage_zh.md)准备两个仓库的精确版本。需要 91 个原件、HIA 清单、完整本目录和 origin_replay.sha256 所列文件。请保留原始训练计数及原始检查记录，不能使用剥离资料的 --serve 子集进行重建。底层 direct_stem 程序为前次固定的 3561face 版本。命令从本目录执行，OUT 须为新建私有临时目录。需要 Python 3.12 或更高、NumPy 和 Node。推荐 NumPy 2.3.5 单线程。导出时拒绝覆盖现有文件。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum --quiet -c origin_replay.sha256
python3 -IB origin_generate.py "$OUT/arrays"
node -e 'process.stdout.write(Buffer.from(require("./meta_routes.cjs").out))' | python3 -IB origin_replay.py "$OUT/arrays" "$OUT/replica.bin"
sha256sum "$OUT/replica.bin"
python3 -IB star_load_check.py "$OUT/replica.bin" | cmp - star_load.json
```

[初始赋权](origin_generate.py)按原分块顺序生成并恢复附带的 ACT0 投影校验行。该行由装载器检查，角色权重另由物理写入程序生成。[恢复器](origin_replay.py)直接拼装各角色、光学、先验及领域计数。地理关系 78,309 字节，1,500 个非空字段。五路训练的最后一块只用于反馈检查，未再写成第七轮新计数。日语三路仅更新四轮。按历史票数重新算每一步偏好并核对实际选择，保留已发布的布置和最终数位。

实际跨机传输只使用 scale_results.json 的 0.1B 条目，progress_first.json 只取各 outcomes 的 actual 数组。相当于以以下命令生成可选的第三个输入。重建时检查其余原始记录的数值关系。首次尝试把末次只供计分的窗口也列成更新，轮数断言拒绝，未产生有效候选。另一台机器第一次包路径错误，在导入 NumPy 时即中止。均已修正。

```sh
node -e 'const src=require("./progress_first.json");process.stdout.write(JSON.stringify(Object.fromEntries(Object.entries(src).map(([k,d])=>[k,d.outcomes.map(t=>t.actual)]))))' > "$OUT/recovery_outcomes.json"
```

恢复权重时仍然执行全层冷读，未重跑所有历史设备任务。严格使用须检查结果中的 anchor_match、blank_match、pin_match 和 act 均为 true，且导出文件 SHA256 为 `520ed3068273ea9d70392969199fe0015876d1535403191bfaf293be7ac3768f`。程序保留失败的实验文件用于定位差异。未通过者禁止当作同一模型。

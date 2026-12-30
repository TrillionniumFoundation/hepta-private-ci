# 共同列平移：固定特征上的一个解析候选

本包实现已冻结的 `ACTIVATION_COLUMN_SHIFT_PROTOCOL.json`。这是对六个已暴露历史组的私有 shadow 构造；源码资格不表示真实候选已经生成，也不表示未见样本质量或 BP 成本已经验证。正式构造须在源码独立审阅和执行授权后进行。

## 固定数学对象

所有原物理头系数非零、索引不小于 4 的行同时参与一个候选。目标概率固定为目标槽 `901/1000`、其余六槽各 `99/6000`，激活下界为 6。程序使用完整原图的未选行 GELU 贡献，薄 SVD 的所有奇异方向，以及按组共享的 gauge；随后共同列平移、正分支 GELU 反演 64 步、导出一个完整 F32 body 矩阵。

`K` 通过薄 SVD 计算为 Moore–Penrose 伪逆。合成资格包括同为右逆但不满足最小范数的 `H=[1,0]` 反例。只检查 `HK=I` 不足以证明最小范数。另有实际交叉项非零的反例，以及两阶段构造不等于联合全局最优的反例。程序没有全局 QP 最优、联合 gauge/shift 最优或半径约束声明。

## 两阶段与身份

`run_column_shift.py --stage construct` 验证冻结协议、输入 manifest、输入 NPZ、每个数组，以及实际加载的 runner、core 和原图 helper 的来源。它生成一个候选并封存全部构造产物；任何异常、非有限存储或 rank guard 失败均保留，不重试或调整目标。

`run_column_shift.py --stage native` 先核对构造 seal 和每个文件/数组，再在原 CPU Torch `2.13.0+cpu` 上逐组执行 `[1,7,768]` 图。原始 H1、preactivation、H3 和 logits 必须分别 bitwise 相等，否则不执行候选。只修改封存的完整 base body 矩阵；所有其他参数与未选行逐字节核对。原始和实际最终 scorer 参数分别完整保存，范围不包含 encoder，encoder forward 为零。

两阶段均返回科学结构资格，只有资格通过才 exit 0；已捕获并保存的科学失败仍 exit 1。native 即便已算出有限值和身份标志，后续异常导致 `status=native_failed` 时也必须拒绝资格。对应正负控制用纯合成 Tensor/forward stub 检查失败控制流，不作为实际 Torch 图验证。

浮点 softmax 指标只作诊断。是否满足精确实数概率 `>=9/10`，须由后续独立区间审计判断。代码不会把浮点概率打印值当作严格概率下界。

## 文件契约

构造阶段输出：

- `COLUMN_SHIFT_CONSTRUCTION_RESULTS.json`：所有成功/失败与残差、物理范数、版本和成本。
- `COLUMN_SHIFT_CANDIDATE.private.npz`：完整 `(768,768)` F32 `base_w1_f32`、选中行、固定 targets。
- `COLUMN_SHIFT_ANALYTIC.private.npz`：`K`、奇异值、`Z0`、`Y0`、`Y`、`Z_star`、gauge、shift、64 步反演的括区残差与完整 F64 logits。
- `COLUMN_SHIFT_CANDIDATE_MANIFEST.json`：每个数组的 shape、dtype、SHA256 和两个 archive 的身份。
- `COLUMN_SHIFT_CONSTRUCTION_SEAL.json`：四个产物的完整字节身份。

native 阶段输出：

- `COLUMN_SHIFT_NATIVE_RESULTS.json`、`COLUMN_SHIFT_NATIVE_ARRAYS.private.npz`。
- `COLUMN_SHIFT_ORIGINAL_PARAMETERS.private.npz`、`COLUMN_SHIFT_FINAL_PARAMETERS.private.npz`。
- `COLUMN_SHIFT_PARAMETER_MANIFEST.json`：十个实际 scorer 参数字段及其完整身份与不变性检查。

每个 archive 各自低于 4 MiB。完整 F64 delta/new W 只存在于进程内，不重复保存；可由固定输入及独立的解析 trace 重建。完整 F32 候选和原始/最终参数是三个不同语义快照，分别保存。真实尺寸合成测试覆盖 6×7×768 特征、764 个选中行及这些文件，而不是只估算小矩阵大小。

## 硬时间与资源控制

外层 `run_column_stage.py` 从 stdin 接收 JSON，只执行一个阶段；科学子进程的 wall 上限固定为 120 秒，超时杀死该子进程并保存失败、stdout/stderr 和成本回执。无续跑或科学重试。

构造与合成资格在科学库导入前设置 `RLIMIT_AS=512 MiB` 和单文件 `RLIMIT_FSIZE=4 MiB`。这明确约束子进程地址空间，不冒充 provider 的整个任务 cgroup 内存限制。Colab 的既有 private CPU600 profile 保持其原配置，内层只收紧限制。

native 阶段使用原 ai395 授权 supervisor 的 512 MiB 任务内存限制；wrapper 不把 Torch 的虚拟地址空间误当 RSS，仍记录实际地址空间和文件限制。科学导入前和退出时读取本进程 cgroup 各层的 `memory.max`、`cpu.max`、`memory.peak`，保存有效上限、nice、CPU affinity 数量及进程 peak RSS。native 必须先实际观察到有效内存上限不超过 512 MiB、CPU 配额不超过一个核，否则在科学导入前失败。环境变量 `OPENBLAS_NUM_THREADS`、`OMP_NUM_THREADS`、`MKL_NUM_THREADS` 必须都为 `1`。native 另将 Torch intra/inter-op 线程设为 1。

## 调用

在全新、任务自有输出目录运行；不覆盖旧结果。对构造和 native 传递下列公共参数，所有哈希从已封存来源取得：

```text
--stage construct
--inputs /task/private/LAYA_GELU_INPUTS.private.npz
--input-manifest /task/source/GELU_INPUT_MANIFEST.json
--protocol /task/source/ACTIVATION_COLUMN_SHIFT_PROTOCOL.json
--protocol-sha256 9709eabd44f3a86ce0c33b37dc62281e6294b917f2fdeb9a8cf5e28dc73029a0
--source-manifest /task/source/COLUMN_SHIFT_SOURCE_MANIFEST.json
--source-manifest-sha256 <sealed manifest SHA256>
--source-root /task/source
--out /task/construction
```

native 改为 `--stage native --out /task/native`，并追加实际封存的 `--construction-seal` 路径与 `--construction-seal-sha256`。这两个值必须来自该次构造，不可预填推断结果。

operator 的 JSON 字段为 `stage`、`source_root`、`entry_sha256`、`argv`、`out_dir`，可选 `dependency_dir` 指向任务独立的现有依赖目录。`entry_sha256` 是 `run_column_shift.py` 的实际冻结哈希；合成阶段入口是 `test_column_shift.py`，`stage=synthetic` 且 `argv=[]`。operator 输出必须在 source root 外。

本包中的资格结果只执行合成数据，未读取私有 Laya 输入、未执行真实构造或 native forward。任何正式云任务和原 native 任务都须另外保存准入、输入/输出哈希、完整成本、超时或失败及资源释放回执。

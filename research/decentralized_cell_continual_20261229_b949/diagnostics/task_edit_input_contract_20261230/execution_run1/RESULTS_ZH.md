# 八项输入合同控制：唯一实际执行回执

## 固定对象与结论

目标源码：`16bcf1e31a33f30b5ae42bd45c2b38d06881561e`，源码树：`645d5c3fa35083b78e83230d3419886ffe61ed68`。执行器及全部输入清单先冻结为 `3ecc43dd48801c3058a78bac7e32f7950dcd3347`，五件原文已逐件远端读回。执行没有修改目标源。

本次按已经批准的固定命令仅执行一次八项零拟合控制：**8/8 通过，无跳过，实际退出码 0，未超时**。unittest 自报 0.016 秒；实际测试子进程 1.3192753439998341 秒，外层记录 1.3442901190001066 秒。60 秒上限针对测试子进程；恢复依赖、Git 发布及后续证据归档不计入该测试时间。

开始：2026-12-31T06:05:10.445835+00:00；结束：2026-12-31T06:05:11.790093+00:00。不重跑旧 PRE_RUN、旧 test_protocol 或注册任务面板。

## 原命令与环境

```
python3 -B -m unittest tools.hcsn.task_edit_20261230_r2.test_input_contract -v
```

执行目录：`/home/agent/hepta-task-edit-zero-fit-16bc-b949/repo`。解释器：`/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3`；实际解析的 python3 为同一路径。Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0；元数据和实际包路径见 RESULT.json。没有安装或替换依赖。

固定输入是最小可审查源码/导入闭包，**不是完整 Git checkout**：全部 17 项原 SOURCE_DEPENDENCIES、三个实际 package 初始化文件、task_edit 目录全部十件，合计 30 件、229612 字节。每件的字节数、SHA256、Git blob 均实际验证；前后 30/30 完全一致。完整前后 pins 在 RESULT.json；恢复时的独立逐文件回执和原目录存在/不存在证据在 pre_run。

## 实际控制名

- `test_f32_overflow_refused_before_return_or_archive`
- `test_field_hash_rejects_complex_before_materialization`
- `test_finite_f32_boundary_keeps_exact_immutable_roundtrip`
- `test_fit_rejects_complex_design_or_labels_before_fitting`
- `test_protection_geometry_rejects_complex_before_svd`
- `test_rank_witness_rejects_complex_before_reduction`
- `test_real_score_and_rank_preserve_exact_results`
- `test_score_rejects_complex_field_and_design_before_cast`

## 测试边界

生产 frozen_field、score、field_hash、fit_candidates、exact_stored_rank_witness、retention_geometry 均直接调用固定实现。mock 只把禁止的模型、拟合、SVD 原语换成抛 AssertionError 的禁止调用哨兵，并在 tearDown 检查零调用；它们不提供结果、不替换受检算法。错误输入断言只接受实际 ValueError，不能把哨兵错误当作通过。

正例实际进行了不可变 F32 转换、内存 np.savez/np.load 往返、评分及模整数秩计算。完整 stderr 保留八个原成功行和 unittest 汇总；stdout 原件为空文件，仍完整记录其长度与摘要。没有调用被监测的 load_cells、Stem.step、ObservationBank、leaf、merge、transport、ridge_recover、objective、numpy.linalg.svd。没有新模型前向、拟合、HIA 执行、Rust 或 CI 激活。

这是六个输入检查位置及有限正例的回归证据，不是所有公共数值 API 已验证，也不证明泛化、任务收益、BP 替代、PoUW 成本或性能优势。原科学结果未改写；原始面板和后来主线失败结果须按各自固定源独立分析。

## 原件

- RESULT.json：实际退出、时间、环境、八个完整限定测试名、全部前后来源 pins。
- stdout.log / stderr.log：未编辑的原字节。
- EXEC_TOOL_RECEIPT.json：实际 exec 工具回执。
- ARTIFACT_INDEX.json：本目录其余五件的字节数、SHA256、Git blob；索引不自引用。
- pre_run：执行前冻结的原命令、输入恢复、环境元数据和静态复核。

本记录不执行或批准后续任务面板。最新主线 task_edit/margin 的已归档失败将只读审查，避免重复旧任务。

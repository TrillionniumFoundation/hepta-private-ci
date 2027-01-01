# 保存行的非负残差阻断：独立纯记录分析

## 与原 Colab 请求分开

原请求 hcsn-nonnegative-posterior-a0f26b0d-20261231-colab-v1 的运行结果尚未知，实际 LP 次数维持 null。这个新增分析只读取两份此前已发布的 ZIP 内的 TRAIN、原 parent、原 354 行计划和已保存 q，不调用原科学主程序，不导入 NumPy/SciPy/模型，不重放观测或过滤，不生成/编辑字段。

主脚本 stored_row_obstruction.py 使用 Python 标准库和 Fraction；NPY 仅由 ast.literal_eval/struct 解码有限的 C-order binary32/binary64 数组。两输入完整 ZIP 及所有实际使用的关键成员 SHA 固定于脚本，与 a0f26b 的输入一致。不会打开 R4 新验证 ZIP，也不解码 R2 calibration/heldout 成员。

## 预先固定的检查

每表示按原顺序扫描全部 354 条未缓冲弱 margin，保留首个完整见证并报告所有满足条件的行；总 708 次保存约束行算术检查。原 indices/signs/margins/roles、旧 24 维 features、原 parent 的两输出 F32 字节、48 个 RMS 均不改。两表示共用相同 q 和 posterior 尺度；不重算 RMS。

写 A_ij=s_i(q_i,j,+−q_i,j,−)，r_i=μ_i−s_i s0_i。若存在一行 r_i>0 且对全部 j 有 A_ij≤0，则对于任意 a≥0，A_i a≤0<r_i，故 Aa≥r 不可行。对偶形式是 λ=e_i≥0、Aᵀλ≤0、rᵀλ>0。所有数值由原 F32/F64 字节转成精确 Fraction，包含原 parent 两输出分别转有理数之后的差。

这是一条可独立检查的 Farkas 见证，不依赖 LP、最优性、条件数或预算。若存在，它证明锁旧 parent、12 个非负反对称 q residual、原存储 q、原弱 margin 的模型即使取消预算也不可行，因此也不能通过预算 4 的原 F32 存储资格。因为原缓冲 1.1 更强，弱问题不可行也排除了缓冲问题。不调整门或增加候选。

若不存在单行见证，只报告未发现此类见证，不能称模型可行或证明整组不可行。多个行共享/镜像不当作独立统计证据。

## 可复核性与限制

首条见证携带 constraint/train/row/seed/mirror/role 身份、全部 12 个精确 projection、正 rhs、parent score，以及原 q/H/两输出 parent/margin 的 float.hex 表示。脚本从这些序列化值再构造一次不等式；这叫自包含见证重构，不冒称另一实现的独立资格。独立审阅者可对照原 ZIP 再计算，而无需跑 LP/核心/过滤。

q 是已保存 F64 posterior。这次不重跑先前的整数参考，不以 q 的误差小为由把存储行不可行自动推广到理想 q；也不对未知轨迹、旧验证集或总体泛化下结论。此证明若成立，只否定这个新增受限模型，不推翻先前允许负系数和旧权重变化的 48 维 TRAIN 可达结果。

运行身份全新且单独归档：最多 30 秒受控 CPU、1 核、256 MiB、0 LP、0 optimizer、0 core、0 filter、0 新 seed、0 留出数据、0 候选字段。源码与本协议先发布，再运行一次。超时或读取失败保留原样，不换目标、公式或数据重试。此次 pure-record 任务与原未知 Colab 请求的调用计数绝不合并。

```sh
python -B stored_row_obstruction.py \
  --training-archive TASK_EDIT_RESULTS.zip \
  --fit-archive POSTERIOR_REACHABILITY_V1.zip \
  --output-file STORED_ROW_OBSTRUCTION.json \
  --source-commit FROZEN_RECORD_ANALYSIS_COMMIT
```

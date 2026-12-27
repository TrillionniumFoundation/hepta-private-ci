# 两个实际参数 owner 的 stdlib 工程协议

本目录为独立新协议 `pft-physical-target-gram-stdlib-case03-20261220-v1`。固定已报告的 case_03：33 个目标位置、16 个保持位置、128 个隐藏特征、28 个可写输出 token。选择这个已知样本是工程验证，不会增加独立模型质量样本数。旧 ROG/Colab physical v7 的状态不由本协议替代。

`owner_0` 在 ai395 负责特征列 `[0,64)`，`owner_1` 在 pocket4 负责 `[64,128)`。两端统一使用 `/usr/bin/python3` 和 `owner_worker.py`，仅导入 Python 标准库。每个内积采用普通 binary64 乘法与 `math.fsum`；它不等同于 BLAS 的累加次序。无需修复 ai395 共享环境中的 NumPy，也不加载模型。每个进程限制为一个 CPU、256 MiB 地址空间、内部 55 秒 wall alarm，控制器另设 60 秒外部截止。

## 数学与数值门槛

使用相邻 `target_gram_margin/THEORY_ZH.md` 的标准凸约化。三阶段中 owner 分别提交原始 PP/HP 统计、投影后目标 Gram/P-cross 统计、回拉更新及原坐标 HU/PU/能量。协调器只使用收到的统计构造 B 与 C；最终才用原始 H/P 独立复核组装的 U。中央重算不能代替缺失的 owner 收据。

本版本明确要求 P Gram 保留满秩 16，目标 Gram 保留满秩 33。因此没有被舍弃的方向，不需要省略或假装执行原坐标零空间 witness。谱门槛不通过即拒绝，不加 jitter，不降秩重试。Gram 会平方条件数；这里的谱与残差检查是浮点诊断，并非严格区间误差保证。

本地求解器仍是冻结的 `../output_margin/margin_qp.py`，一次 OSQP 联合求解全部 28 列，变量数为 33×28=924；原保护零空间坐标为 112×28=3136。各列目标约束相互耦合，不会逐输出列跨 owner 重做独立求解。

## 冻结与运输

先由 root 发布源码冻结；准备输入后，再发布独立 run manifest，绑定原始 case_03 NPZ、固定 checkpoint、已注册离线参考提案、两份 owner 输入及初始请求的字节 SHA。`coordinator.prepare_owner_files(...)` 仅制作包，不派发任务。它返回待绑定的本地路径和摘要。只有独立审阅、源码/输入发布、主机资源准入全部完成后，root 才执行实际运输。

每个 owner 独占新任务目录，输入名为 `INPUT.json`，请求名为 `phase_N_request.json`。执行形式为：

```bash
/usr/bin/python3 owner_worker.py --input INPUT.json --request phase_1_request.json --state . --phase 1
```

后续阶段仅把数字 1 换为 2 或 3。命令没有安装依赖、环境修改或网络行为。`--state` 中保留前一阶段的结果和第二阶段 residual；控制器把原始结果字节取回本地同名文件。不可为了重试而删除 `phase_N_started.json`。启动结果未知时保留任务 ID，先核查原任务状态，不再次派发同一阶段。

root 使用固定协调器 API 按顺序处理：

1. 两个 `read_bound_result(owner_dir, 1)` 的结果送入 `projection_from_phase1`，得到 B 与 phase1 信息。
2. `write_request(owner_dir, 2, B)` 生成绑定前一收据摘要的第二阶段请求。收到两个第二阶段结果后，`pullback_from_phase2(results, phase1, Z, targets, writable)` 求一次联合 QP，返回 C 与 solution 信息。
3. `write_request(owner_dir, 3, C)` 生成第三阶段请求。`verify_phase3(results, solution, H, P, Z, targets, writable, parent_rows, offline_update)` 检查原坐标、所有 50304 个词表竞争项、能量与离线提案差异。

这些 API 本身不负责 SSH/H 运输，也不把 hostname 字段当成两个实际主机执行的充分证据。root 必须另存源/输入上传后读回、两个主机的作业 ID、进程退出状态、时间及传输收据，并在终态复核所有源码和输入摘要。`test_physical_target_gram.py` 只运行本地合成子进程，不能形成实际两机成功结论。

## 明确的成本范围

三阶段核心 F64 数值载荷为 83,632 字节；收集完整 U 另需 28,672 字节；初始 H/P 分发为 50,176 字节。协调器已持有的完整父 logits 为 13,280,256 字节。上述为数组元素数推导，不是实际网络字节测量；JSON/base64、源码、收据与运输开销必须另外报告。两端各有 3 个进程，共 6 个有界 owner phase 作业，中央仍有一次联合 QP。

组装得到的是新提案。F64 的 PU 与能量通过不代表 F32 安装后的保持阈值通过；与离线参考存在任何 F32 字值差异都必须逐项计数。若要声明真实 greedy 或模型保持结果，必须另外执行已冻结的完整模型验证，不能继承旧候选结果。本工程协议不支持新的模型质量、规模训练速度或原始全权重可辨识性结论。

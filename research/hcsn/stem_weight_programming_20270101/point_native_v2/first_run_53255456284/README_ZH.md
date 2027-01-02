# Point 原生资格：首次实际运行

## 固定身份与结论

- PR #8951；workflow run 53255456284，attempt 1；job 164922179399。
- source HEAD：cce60240979b8101f9aafe4dff83be95592b15c2。
- 实际 compiler checkout：dc7c2d68440cc030426054e19665b6f20a85290a；tree 4d61e95c141b8bfe27dc668a64954e0be8e26a41。
- 首次单次 build、独立 admission、另一个进程中的 qualification 均 exit 0；RUN_RESULT 与 RESULT 均为 passed。
- 没有 rerun、权重/阈值修改、应用调用或生产采纳。此后仅下载、解包、哈希与已记录值的一致性核对。

## 原始结果

| 项目 | 实际计数 |
|---|---:|
| 连续 point 案例 | 4716 |
| 适配器 FFI | 9432 |
| 几何域拒绝 | 90 |
| Python 类型拒绝 | 27 |
| Model 错配拒绝 | 18 |
| 冷加载/篡改拒绝 | 6 |
| 通用 raw ABI 案例 | 13 |

9 个 head 各 524 个 bounds；TRACE 保存 4716 条 point 与 13 条 raw ABI 记录。
逐条已保存的 native/旧 Model/Fraction 预期 binary64 字节相等，floor 记录一致；这是首轮资格结果的离线核对，没有重新执行求解器或 reference。
负向拒绝计数来自原 RESULT 和冻结 qualifier；没有声称 TRACE 为每个拒绝另存一行。
原 build 子进程 1.166823153 秒，qualification 子进程 1.768949358 秒；wrapper 总计 4.805313833 秒，不能解释为吞吐基准或长时稳定性证据。

## 身份与完整性

18 项 INPUTS 在前、构建后、资格后三份原件逐字相同；6 个 build 文件前后相同。
ARTIFACTS 中 45 项原件逐项核对完整；ZIP 共 47 个文件，另含 ARTIFACTS 本身与 pip 依赖报告。
原 ZIP 大小 628124 B，SHA256 0a12fcba74981358198566966c60295f77857e49d668c7ecb4bb68ec2679d6ab，与 GitHub artifact 18449060590 digest 相同。
原 job.log UTF-8 SHA256 9053cc4aaf0067db6e98b1c276eaa8a309434bb47d2d7aff2d95ec5b9ac43411。
实际 ELF SHA256 196130bc02985c9e0a95122c3e5ec5c5a010d216ef4e96ef2c477e35bbe78b12。
原 build.json SHA256 e6f0ef6ea2b6cd4d6773437cf0be73fae1496267f5e70ac33f165f63c6c9ad39。
ADMISSION 原件在资格前冻结，因此其中 native_qualification_completed=false 保持不变；后续执行结论在 RUN_RESULT/RESULT 中。

## 适用范围

此结果补上实际 F32 权重几何 head 的 HIA 原生连续坐标计算证据，使用原 binary64_affine 核；没有改成固定中心点。
9 个模型冷绑定共享一个资格 OS 进程内的 sealed library 缓存，不是 9 个独立 OS 进程。
通用核不检查几何 bounds；几何/类型合同由适配 API 检查。floor 仍在调用端，未声称原生实现 floor。
13 个 raw 案例核完整 u64，但没有刻意触发非零高 32 位 ABI 状态。
新的 Session.point_backend 不在此次源与矩阵中，实际 Session/应用采纳仍需各自证据；此处不借用旧 Program 或 xcalc 的成功。

## 保存方式

完整原 ZIP 为 point-native-qualification-53255456284-1.zip；selected/ 保留便于审阅的原始 JSON/流，未重新排版原内容。
GITHUB_RUN.json、GITHUB_ATTEMPT1_JOBS.json、GITHUB_ARTIFACTS.json、job.log 是接口取得的运行记录。
COLLECTION_REVIEW.json 与 ZIP_CONTENTS.json 是只读收件核对的派生记录，不能当作另一次模型资格运行。

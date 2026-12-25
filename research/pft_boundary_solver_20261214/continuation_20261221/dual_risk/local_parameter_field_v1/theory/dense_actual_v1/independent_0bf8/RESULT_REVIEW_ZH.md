# Dense actual：完整保存数组的独立复算

## 结论与范围

**本次新增的只读全数组复算已完成，1,352 项结构、哈希、数值、路由及记录一致性检查通过，其中 18 项冻结科学门全部通过。** 它验证了原 `dense_actual_v1/run_v1` 保存证据的内部数值与数据流一致性；没有重新加载模型、拟合系数、抽样或重跑原实验。

原模型实验 `RESULTS.json` 的 SHA256 为 `008b1ff2a22e5e0258771057c9e234bbe4f6bd2fffbf59766a95a47180732835`。本次复算由独立的 412 行 NumPy 校验器 `../verify_saved_0bf8.py` 执行，不导入原指标函数或模型运行模块。校验器 SHA256 为 `02aecb6bbf1c916f94b9aa49a4ccaf78b6b10562682b4be58e8d95078580c88a`。

原运行的模型调用和测得输出是原证据；本次增加的是全数组复算证据。不能把两者计成两次新的模型实验。

## 完整覆盖

| 项目 | 本次实际检查 |
|---|---:|
| PUBLIC_ARTIFACTS 清单文件 | 16 个，合计 167,927,305 字节 |
| 公开 NPZ | 12 个，全部读取 |
| 完整数组哈希 | 101 个：95 个公开数组 + 6 个固定候选系数文件数组 |
| 原始文件前后 SHA256 一致性 | 38 个不同文件 |
| dense 观测行 | 434 行 |
| baseline greedy 行 | 33 行 |
| 完整词表宽度 | 50,304 |
| parent/candidate 保存 logit 字总数 | 45,323,904 |
| 完整重建并逐位对照 candidate F32 字 | 21,831,936 |
| 几何路由数组逐位重建 | 9 组 × 4 个数组 |
| 最大独立诊断数值差 | 2.6645352591003757e-15 |

公开证据文件、NPZ 键集合、数组形状、类型和完整字节哈希均核验。固定 `dense_mixed` 的全部 33 × 50,304 个 F64 系数均读取；固定 centers/radii 与保存 hidden 独立重建距离、支持激活、gate、gain，再按 F64 加法后一次 F32 舍入重建输出。未采用抽样列、截断词表或沿用原指标函数。

NLL 与 forward KL 使用 NumPy 独立实现的完整词表稳定 log-softmax。`atol=rtol=2e-12` 仅用于与原 JSON 的诊断数值对照；所有验收门使用原冻结阈值，阈值放宽量为零。

## 复算结果

| 冻结目标 | 独立复算值 | 判定 |
|---|---:|---|
| 教师路径概率 | 0.95100002884852 | 严格通过原 0.95 下限 |
| 教师路径 log 概率 | -0.05024118610181562 | 与概率判定一致 |
| parent 在同教师路径上的概率 | 6.477002314498024e-58 | 原基线对照 |
| 教师 33 行完整词表 top1 | 33/33 与目标相符 | 通过 |
| field greedy | 33 步，末步 EOS，完整序列相符 | 通过保存轨迹验证 |
| baseline greedy | 33 步达上限，无 EOS，序列不符 | 原基线对照 |
| protection16 最大 logit 漂移 | 0 | 通过 1e-5 门 |
| protection16 最大绝对 NLL 变化 | 0 | 通过 2e-5 门 |
| protection16 top1 变化 | 0 | 通过 |
| 旧 calibration64 + transfer32 的原 28 列风险 | 0 | 通过 2.5e-5 门 |
| 同 96 行的完整词表风险 | 0 | 通过 2.5e-5 门 |
| 观测到的最大有效振幅 | 17.30512809753418 | 不超过冻结 G=18 |

七个评估 panel 共 368 行全部位于非激活区，candidate 与 parent 逐位相同；七组平均 NLL 变化均为零。教师和 field greedy 的 66 个观测行激活。这个结果支持“已检查样本上的局部编辑不干扰”，不能升格为广泛迁移改进、总体风险保证或全模型训练成功。新增 future IID64 在这次采样中同样全部未激活；64 行零变化不会自动提供所需总体 0.01 保证。

三个序列的全部 99 个保存前缀逐一检查：教师前缀对应 prompt + 之前目标；baseline 和 field greedy 前缀对应 prompt + 之前实际生成 token。两个 greedy 序列的每一步 token 均与完整 50,304 列 argmax 相符，检查了提前 EOS 禁止、真实停止条件、记录序列及记录长度。

保存计数与独立重算公式一致：182 次 backbone/head 调用、467 个 prompt、61,360 个输入 token、41 次 field 调用、434 个 field 行。这里验证的是计数记录的一致性，未重新观察这些历史模型调用。

## 新复算的执行回执

已确认成功的管理任务是 `1a29b41db35-d253-6d7c`，键为 `pft-0bf8-dense-independent-readback-recovered-v1`。运行时返回 `state=succeeded`、`exit_code=0`、`output_complete=true`、`output_durable=true`、`terminal_publication_confirmed=true`，stderr 为空。资源请求为 2 CPU、2 GiB、nice 15、180 秒；运行时采用 systemd 后端。校验器记录内部 wall 为 1.485435351 秒，CPU 为 1.32400279 秒，峰值 RSS 为 285,864 KiB。这些数字不含工具通信和启动恢复开销，不是训练吞吐指标。

第一次管理启动 `1a29b3df2f5-d253-6d32` 因 SSH 故障处于 `launch_unknown`。在原 job 目录和独立输出目录均缺失的读回后，使用运行时官方 `process_retire_unobserved` 封存原启动；返回 `future_original_launch_fenced=true`、`retirement_publication_confirmed=true`，原历史执行结果仍为 `unknown`。随后才使用新管理键恢复只读复算。独立输出目录要求 create-only，原实验目录未写入。

`EXECUTION_RECEIPT.json` 保留最初未知状态；`COMPLETED_EXECUTION_RECEIPT.json` 保留封存及恢复后的终态链。不能把未知历史改写成“第一次确定没有执行”。

## 产物与没有覆盖的部分

本次 `RESULTS.json` 的 19,355 字节从远端原样回收，SHA256 为 `3eaa4809ce3dd69b106a1736e8c1eb0af010a2d9c14816e859ff7352288f95e2`。完整大型 NPZ 留在原执行主机，本次没有下载或提交二进制数组。

保存前缀和 logits 不能独立证明原进程没有读取目标；原进程的实时模型内存、梯度/路由元数据、熵源、语料重新分词和采样时序也没有在本次重新观察。原记录中的相关检查被明确留在 `reported_live_checks_not_reexecuted`。本次仅检查观测振幅不超过 G=18，没有再次证明全局振幅界。

这一结果关闭“已执行 dense actual 的完整保存数组缺少独立复算”这一具体缺口。它不关闭历史大模型权重可识别性、一般 FBSDE 边界逆解、真实多主机训练效率、广域学习效果或生产集成的缺口。

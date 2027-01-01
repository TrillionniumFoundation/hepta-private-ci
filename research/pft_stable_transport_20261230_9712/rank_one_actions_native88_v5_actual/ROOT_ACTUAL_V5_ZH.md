# Native88 V5：实际完整执行，五项科学门失败

本轮固定源码提交为 `679bf66f98afc4201b6b7090b564e41a021923b9`，GitHub Actions run 为 `53131664879`、job 为 `164529352643`。工作流成功表示供应、执行和原件上传完成。实际科学回执是 `completed_with_failed_scientific_gates`，七项门中两项通过、五项失败。这个结果必须保留为当前候选的负结果。

## 已观察到的模型行为

模型实际完成 88 次前向、1136 个输入 token 位置。没有反向传播、求解器、新权重构造、重新量化或半径调整。12 个目标 cell 各使用两次；64 个保留输入全部路由到父模型。88 次路由均符合预先冻结的目标。

四条递归生成均在三个步骤内精确产生目标 token 序列并到达 EOS。12 个 teacher 目标的 argmax 全部正确，但只有 9 个达到原定 margin ≥ 1。以下三项在 teacher 与递归生成中都低于阈值：

| 目标 | teacher call | 实测精确 margin | 与 1 的差 |
|---|---:|---:|---:|
| target_01_step_0 | 1 | 131069 / 131072 | −3 / 131072 |
| target_03_step_1 | 8 | 523615 / 524288 | −673 / 524288 |
| target_04_step_0 | 10 | 1048341 / 1048576 | −235 / 1048576 |

Root 从原始 NPZ 的完整 50304 维 logits 独立读取这 24 次目标前向，按 binary32 原始值转成精确有理数重新核验 argmax、竞争 token 和 margin；全部与原回执一致。teacher 与 free 的整块 hidden/logits payload 逐字相同。因而 margin 不足是这次实际计算中的稳定观测，不能用历史环境的比较问题解释掉。

## 保留门为什么失败

所有 88 次实际 hidden 和未编辑输出坐标，都与历史环境保存的对应 gold 字节不同。64 个保留输入的 argmax 全部与历史父模型相同，但其严格联合门均先在 `full_unedited_coordinate_identity_failed` 退出。

这 64 项的 `max_abs_difference_exact` 全部为 null，三坐标误差界均未应用。因此目前没有测得“64 项数值误差全部超过 1/5000”。准确结论是：原协议要求的跨环境逐位一致性没有成立，严格门没有完成后续数值判定。近似 KL 最大值 7.986304133250061e−8、均值 1.1705005590431543e−8 只作测量，既不是严格区间，也不替代验收门。

环境漂移、内核或硬件差异只是可能解释；当前实验没有同一进程中配对的父模型输出，不能据此确定因果。下一协议须保留本次历史比较结果，并增加同一进程、同一设备、同一 prefix 的父模型与候选配对。若覆盖原全部 88 项，预算必须明确增加到 176 次前向、2272 个 token 位置，不能继续沿用旧 88 次额度。

## 权重状态与环境供应

六次完整状态观察各覆盖 76 个参数字段，每次散列 56270848 字节。各阶段除指定输出头外的字段与父模型一致，指定头与冻结的 cell 状态一致；最后完整父模型恢复逐字通过。15 个被 source-freeze 绑定的科学源码文件，以及单独绑定的 freeze 文件，共 16 件，保持原身份；外层 24 件供应输入也保持前后完全一致。

52 个固定供应对象共 335617260 B，39 个 wheel 完整验证通过。12 项 requirements、12 项 tag、8 项 metadata roster 控制均通过。setuptools 的实际结构为一个根层 metadata 加 16 个 vendored metadata，确认了 V4 的供应失败原因；bundled pip 实际只有一个根层 metadata。Python 3.13.18、五个直接包及三个模型类源码身份均通过。供应完成本身不消除上面的科学失败。

## 成本与原件完整性

| 范围 | CPU 秒 | wall 秒 | peak RSS KiB |
|---|---:|---:|---:|
| 实际科学内层 child，完整 wait4 | 12.660027 | 16.216325038 | 690500 |
| Actions science 阶段，已包含上述 child | 12.841415 | 16.412939844 | 690500 |
| 七个 Actions 阶段合计 | 30.619201 | 不将分段 wall 当总 wall | 分进程记录 |
| Actions owner，最终编码前 | 5.711118 | 41.726097545 | 24996 |

内层 CPU 已包含在外层 science 阶段中，不能再次相加。setup-python、checkout、upload 的完整 CPU/RSS、服务端网络重试和货币成本没有被这些计数器覆盖。

Root 完成 492 项保存记录核对：18 件主封存成员、33 件内层 manifest 成员的完整身份、三份 ZIP 的 CRC 与唯一成员、所有 88 行 hidden/logits 原始字节与回执身份、24 个完整词表 margin、阶段状态与恢复、日志和源码前后身份。该复核未加载模型、未调用产品源码，也没有新构造候选。第一次复核在错误预期“source_before 字典有 16 项”处停止；实际是 15 个绑定项加独立 freeze。纠正记录口径后完成上述检查，原科学数据没有修改或重跑。

主原件 ZIP 为 19363435 B，SHA256 `24a06900c414b1f67a6da7049625e9d1e3ca241ab9cee02a5359189ed87e3560`；delivery ZIP 为 44982 B，SHA256 `f7a59c28218ca6a29b7846f3d4807f61357211dad7fd9e1629e5b3cf066010c4`。内层 `NATIVE_RESULTS_ARCHIVE.zip` 为 19051683 B，SHA256 `db18ee53cbe7e61753b060b561806f7f845830a0dd34ead2608595402808ab4f`。完整原始 NPZ、事件、回执和源码均在其中。

## 接下来要闭合的实际阻断

1. 同进程父模型／候选配对验证，用配对结果区分编辑效应与历史环境差异；保留历史负结果和原保护阈值。
2. 在构造时加入储存量化、点积计算和 hidden 差异的误差余量，重新构造有严格 margin 余量的候选，再做原生前向；不降低 margin ≥ 1。
3. Runtime Provider 的真实接入必须用实际配对模型数据验收。八组合成接口控制只能闭合其接口与生命周期范围。
4. NDU 的风险约束射线构造已经产出新头部候选，尚需真实头部动作和 pooled J 验证；这个结论与本次有限语言模型实验分别计量。

本轮没有 HIA 模型前向，不能把 HIA 的已有编码器／路由控制通过等同于此模型执行通过；也没有获得四主机去中心化训练或一般知识保留的证据。

来源：[固定源码提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/679bf66f98afc4201b6b7090b564e41a021923b9)、[实际 Actions run](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53131664879)、本包完整 `GATED_NATIVE_RESULTS.json`、`ROOT_SAVED_RECORD_REVIEW_V5.json` 和两个原始 artifact ZIP。

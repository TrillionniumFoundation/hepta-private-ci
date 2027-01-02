# 实际语音解析读出：功能完成，选中静音

科学冻结 `9915839bf3ce1bb8ac491863471ef4de5962fa853928d27b72334f088e941474` 已真实运行一次；实际本地包装冻结 `2c5a7769ac9c3eb0f477f00ddf8e71f8edba2283d2e59fe002e6fb7585ee3db8`。退出 0，完整进程树回收，36 源、14 输入及包装前后相同。

**selected=silence，功能验收通过、没有 rollback；语音内容能力尚未优于静音。** 四个 ridge 均通过 train 保留门、均未通过 validation 静音门。感知/语义质量未评估，生产采用为 false。完整指标表、时序及工作量见 [独立实际读回](independent_review/ACTUAL_INDEPENDENT_READOUT_ZH.md)。

实际为 72 个 B8 前向批次、512 缓存 head 行、180 个 65 维线性解、0 BP、518 条事件。科学计时约 16.003 秒，监督子进程阶段约 19.028 秒，包装约 19.065 秒；口径分别保留。观测 RSS 最高合计 368,762,880 字节不是 cgroup 硬限或连续峰值。

`actual/results/` 保存 RESULT、SELECTION、EVENTS 原字节；`PUBLIC_FILE_MANIFEST.json` 区分原件和明确标记的资源投影；ACTUAL_SUMMARY 是提取摘要。selection 提交事件 436 早于首个 test forward 437。此 test 已被观察，不是后继候选的新 holdout。

`wrapper_v3/` 保存实际代码、冻结与 RECORD 定位修复。原 fb777 仅预检失败，尚未启动科学；一行修复排除 setuptools 嵌套 vendor RECORD，保留原版本及摘要门。新预检通过后只执行上述一次科学。原 Colab/H 请求未重放。

私人 PLAN、原始输入、权重和 tensor 在授权 Library 完整工作包中保管；公开目录不含这些材料，单独检出不能发起另一运行。原科学与 ROG 包装来源见[原提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/29044386012f4269314b982af58231820f7e1f04)。

后继研究继续诊断条件信息、隐藏状态与读出泛化，分别冻结新候选并保存失败证据。NDU 选择器在现有菜单中选出静音，尚不能替代生成内容能力。

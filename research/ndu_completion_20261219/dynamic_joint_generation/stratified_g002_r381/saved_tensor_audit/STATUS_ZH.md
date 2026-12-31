# g002 保存态字节核验：实际完成

固定原训练归档 79,697,438 B / 9172d160d15923f352f13eac9b206eccd0c0cef11f76859b4b9ae3ce6a3fee8e 已由单次只读核验完整绑定。正常 H 作业 1a2cd3e45bc-13a23-5399 实际退出 0；worker 3,161 项检查通过，完整输出及根节点 7,290 项保存记录接合均已保留。

- 全 134 个归档成员 CRC/bytes/SHA 核对；30 个 PT 全部解析完成。
- 1,012 个 registry 张量和 6 个辅助张量，包含 9,443,746 个有限 binary64 元素。
- 509 次两臂完整 shape/raw 字节比较全同；528 次候选与初态比较完成。每个候选 36 个 active 张量变化、8 个 inactive 张量不变。
- g002 继续绑定原 g001.trial.1；五个保存 QP 乘子为零。没有重新选择候选或重新求解 QP。
- Python 标准库受限 pickle 读取；0 Torch/NumPy 导入，0 模型、反传、风险/H/平方根、训练或 provider 调用。

worker 实际墙时约 6.06 秒；child 约 1.46 秒 user CPU、0.21 秒 system CPU，最大 RSS 107,028 KiB。上限沿原合同 CPU120/150秒、AS512MiB、单CPU、单文件4MiB；完整原 ZIP 和源文件前后身份不变。

初次外部请求因解释器不是绝对路径而在派发前被 H 拒绝；保留该拒绝，随后同一 key 使用现有 SDK 绝对解释器，实际仅一个作业。一次过高并发的日志读取触及 SSH session 上限；完整数据随后以每批最多两个只读分块取回，原版本和全文件 SHA 一致。

这闭合了两臂相等是否只是 registry 声明的问题：它们在本轮保存的全部候选、方向和梯度上实际字节相等。因此本轮不能宣称 QP 提升了效果。此前更强 mean-speech 基线仍优于模型的发现保持不变；没有新增 heldout 评价，也未把 image/speech 各半的任务混合变成同事件联合分布。

原 SOURCE_ONLY 包作为执行前原件保留；实际状态由本页、ROOT_ACTUAL_REVIEW.json 和 FULL_ACTUAL_OUTPUTS.json 给出。未将本核验扩大为梯度数学、候选更新算术、未舍入波形误差或一般泛化证明。

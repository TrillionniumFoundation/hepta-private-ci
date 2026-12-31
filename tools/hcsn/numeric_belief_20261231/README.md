# 数值信念细胞：直接赋权与完整状态

默认模型有 12 个双状态假设、168 个 F32 参数（672 字节），由明确的概率规则构造，不做数据拟合或梯度训练。输入是已经编码好的正负观察。

compile_bank 编译 prior、transition、emission 和 readout；replace_component 只改明确请求的对称概率块；flat_weights/from_flat 让原生位补丁消费真实参数字节。checkpoint/restore 保存模型、运行时身份、观察计数与完整 log joint。

参数约定：transition[k,next,previous]；emission[k,observation,latent]。观察索引负/正，隐状态索引正/负。首个观察前不做 transition，终端 belief 判断不额外推进时钟。h 是每观察步概率，不能直接解释为每秒风险率。

DividedBelief 把计算分成完整、互不重叠的假设组，保留组质量和同一个全局归一化。这是单 owner 分组计算，不是跨设备或独立持久 child owner。参数编辑改变对历史的解释，须从初始状态重放；旧 checkpoint 不可改标签复用。

## 已执行验证

运行：python3 -B -m unittest tools.hcsn.numeric_belief_20261231.test_belief -v

七项检查包括独立 Fraction 递推、真实新进程冷恢复、下溢后的恢复、分组逐字同值、局部编辑隔离、精确 NPZ dtype、非法状态拒绝，以及恢复前后 F32 载荷一致。

原新种子面板为 768 个独立镜像 seed pair、1536 episodes。基座和 hazard 编辑版均正确 1362，原 HCSN fast 为 1252，原 unknown-Bayes bank 也是 1362；基座与该 bank 逐例判断相同。两候选均未通过按任务族冻结的保持门，没有生产采用。

执行环境重建清空临时目录后，代码和参数被恢复并重新核验。F32 载荷相同，运行时身份重新生成。qualify.py 使用相同种子做恢复验证，新增独立样本为零；原丢失文件不会被伪装成仍然存在。

运行：python3 -B -m tools.hcsn.numeric_belief_20261231.qualify --baseline-root /path/to/historical/source --output /path/to/new/results

历史源码与 NPZ 必须来自 589c5815f21d8612d0dcc931cd27a98addd58649；结果目录必须不存在。当前历史 manifest 的 102 个文件（98 个 Python、2 个 NPZ、2 个 HIA）已逐字与该提交核对。另有 tools/__init__.py 与 tools/hcsn/__init__.py 两个本地生成的空 import marker，不能把它们称为 Git 原件；见 BASELINE_PROVENANCE.json。脚本核对原输入摘要并比对已显示的原计数，不能把它当新 holdout。

## HIA 与兼容性

相邻 numeric_belief_native 模块执行实际 F32 位补丁和完整 Q30 更新。Q30 会丢弃微小质量，与这里的 F64/log-domain 有不同精度边界。

本轮 Stem.edit 的实际 F32 范数修复按原设计改变旧 Stem runtime identity。历史 NPZ 需配原源码；没有覆盖旧 NPZ、放宽身份门或修改旧状态标签。

通用语言、原始图像/语音理解与生成、设备操作和完整 RSI，仍需要各自的实际模型与任务证据。

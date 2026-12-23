# R6 依赖预检：27例实际回归结果

固定源码发布 `434de42c590092439881b25943cf6370f59c5c9d` 后，唯一回归实际通过。原H任务 `1a2a18e12e0-d253-10930` 退出0，172B stdout与0B stderr完整到EOF、输出持久；独立Owner的子进程实际wait0、最终ECHILD、无意外adopted child。

## 实际范围

- 共27例，10个预声明接受、17个预声明拒绝，全部判定与预声明相符。
- 其中22例是合成依赖metadata图，另外5例检验固定parser wheel、base/private版本冲突和保存表身份。
- 覆盖递归缺项/版本冲突、marker不活跃、extras声明与传递、基础extra=''不能遗漏、非selected FunASR项目要求仅观测、完整保存多个错误及精确拒绝原因。
- 实际解释器为ROG Python3.14.4；合成marker环境固定Python3.13.18/Linux。二者用途不同，没有把现场Colab环境当作合成fixture。
- 只解出并导入来源完整核对的packaging26.4及被测纯metadata函数。没有pip安装、网络、Torch/RapidFuzz import、原生距离计算、Tensor、权重、模型或GPU执行。

child记录区间0.17430603015236557秒，外层收集区间0.4770526981446892秒；这些是该有限回归与监督器时间，不能作为模型、native kernel或依赖安装性能。

## 原件与边界

原目录64个payload加1份完整manifest持续保存；本公开小投影给出全部27例、原记录身份和完整原manifest。ORIGINAL_MANIFEST.json逐字复制；私有路径、控制nonce及原工具完整回包留在私有证据，不置入公开表。

该回归仅支持新依赖计划及来源门的有限行为。它不证明真实Colab所有依赖已满足，也不证明原native ABI、完整checkpoint装载、READY或真实生成成功。正式R6仍须先保存现场完整递归metadata表，再经原wheel/RECORD/ABI/4-shard完整性门。R1–R5实际失败及正常/失败release记录均保留。

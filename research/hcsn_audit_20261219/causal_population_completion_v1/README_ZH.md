# 两 cell 原资格的无重复续算

本目录继续完成 ../causal_population_v1 的固定科学面板。首次原运行已保存在提交 a71e569750b7187dbed48ccd430413554cdc5939，退出码1：记录层把矩阵方向名W放入只允许小写的artifact路径，未执行该方向的forward。

这里保留原数学核心、物理参数、八个方向、两个差分步长、所有容差及控制。记录名改为 block.lower()，参数矩阵的键名W/Z/H保持不变。原失败及两份漏掉命名契约的静态审阅不覆盖。

## 恢复而非再次求值

只恢复七个已成功的原调用：base、full_adjoint、omitted_feedback_adjoint、fd_channels_0_plus/minus、fd_channels_1_plus/minus。恢复器核对原文件的完整bytes/SHA256、NPZ键/形状/dtype，再严格比较当前构造的全部实际调用输入；数组逐字节相同才返回原输出。每个名字最多恢复一次。它不调用原forward或reverse。

ORIGINAL_PREFIX_MEMBERS.json 固定原归档、源commit、结果commit及所需28个原JSON/NPZ。recovered_prefix保存这些原字节，前后再次核对；新结果归档包含全部恢复输入，旧完整归档仍独立保留。源码清单绑定恢复器及原输入清单，后者递归绑定原数据。

固定面板的逻辑调用数为forward41、reverse6、JVP1、独立core forward2/reverse2。其中复用forward5、reverse2；本次新科学调用必须恰为forward36、reverse4、JVP1、独立core forward2/reverse2。所有计数分别保存。已完成的通道FD比较只根据原数组重新做算术，不重跑生产函数。

## 完成条件

完整梯度的八个固定方向、独立JVP/VJP、错误反馈负控、逐cell质量、同步顺序、因果延迟、split=7持续状态与反向衔接、退化极限及三项非法输入控制都沿用原协议。此前未执行的部分在新源码冻结并发布后执行一次。新目录同样create-only，无自动重试。

恢复耗时、前后身份核对、实际科学调用、I/O分别记录。恢复旧输出的新科学时间为0，原7次调用的实际成本仍在原receipt，不能从总研究成本中删除。首次controller wall0.467611229秒；新controller另记。它们是顺序的独立执行，原内部phase与各自controller重叠，不再重复加总。

初始化/收尾失败由controller保留退出及原日志，summary可能不存在。任何恢复输入不一致都失败，不把它当作继续计算的许可。

## 模型和解释

联合状态仍是完整格点概率/queue x 与边界filter b。各层传递连续值，事件由吸收流给出；新实现包含完整因果反馈BP。过滤器|eta|≤1，固定L/B/alpha、grid/reset/扩散与特征尺度。

b是设计的过滤状态，C/P是设计特征；未证明它们为新时变过程的最优自由边界/价值。资格只涉及有限图、固定域和完整状态链式。连续极限、连续梯度、标签训练、泛化、同质量成本以及HIA/GPU部署不由本面板自动推出。

详见[原模型说明](../causal_population_v1/README_ZH.md)、[实际首次失败](../causal_population_v1/CAUSAL_ORIGINAL_INCOMPLETE_ZH.md)、[联合数学模型](../CAUSAL_POPULATION_BOUNDARY_COMPOSITION_ZH.md)。

## 从 Git 检出恢复输入

先在本目录运行下列纯数据复制步骤，它核对归档与逐文件身份，已有相同文件保持不动、不同文件明确失败：

```bash
python restore_prefix.py --archive ../causal_population_v1/causal_population_original_incomplete_v1.tar.gz
```

再按 EXECUTION_FREEZE.json 的身份调用 run_once.py。恢复工具不导入模型，也不调用科学函数；完整输入数据已存在于发布的原归档中。

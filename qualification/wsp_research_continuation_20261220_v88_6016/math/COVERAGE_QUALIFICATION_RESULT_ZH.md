# 完成率约束与全局尾部：有限精确资格结果

冻结源码`qualify_coverage_ndu.py`一次执行完成，原工具chunk `970c68`、exit 0、工具wall 0.337071194秒。源码SHA为`7158fa17dd1dc20da87b92cd8f5cd6a40ac27574056eee209726000b012d4d10`；协议、原请求与工具回执分别保存于[COVERAGE_PROTOCOL_FROZEN.json](COVERAGE_PROTOCOL_FROZEN.json)和[COVERAGE_EXECUTION.json](COVERAGE_EXECUTION.json)。

三个显式合成动作族、两档α、三档κ、两档调用价格、三档完成率、三档调用预算构成324个预声明组合。所有概率、奖励、混合比例、Gaussian消元和尾部积分均使用Python Fraction。108个组合因预算小于所有动作最低调用量而不可行；216个可行组合逐一报告全部最优顶点，不选择最好看的配置。

672个顶点分别用排序截取完整尾部和hinge结点公式计算CVaR，两者严格相等；有限结点上的线性目标最大值也与直接CVaR目标最大值一致。另以253个可行有理网格点核对其效用不超过顶点最优值。资格覆盖这些单步策略混合多面体，未声称穷举任意MDP或验证共享神经权重的可实现性。

三个关键例子均核对：要求半数任务完成时半STOP半SAFE的J为−1/16；两个等权世界的pooled CVaR为1，而平均条件CVaR为0；错误交换预算对偶与η优化时，松弛值为1，原可行问题最优仅1/2。最后一个反例由两段仿射函数在ν=2的交点直接证明，脚本只核验其精确算术。

[RESULT.json](coverage_qualification_v1/RESULT.json)为95,032 B，SHA256 `22e0da637dfa56d3a269b33922bf658c279edaaf1b614a9d879920ee4c2fc3f7`。进程计算快照CPU 0.297825388秒、wall 0.306559804秒，在最终结果序列化及落盘前取值，不能替代工具端总wall。资源上限CPU软5/硬6秒、地址空间128 MiB、单文件2 MiB、独立wall alarm 8秒。

没有导入模型、外部求解器，没有训练或参数修改。该结果验证新增数学方法的有限实例，不修改E3、N85或1024世界确认的质量结论，也不构成新的模型能力提升证据。

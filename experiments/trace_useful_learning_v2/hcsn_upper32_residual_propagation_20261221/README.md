# 192 候选保存残差的完整传播诊断

冻结协议后实际完成1,966,080条残差与5,898,240个递推更新。三种全域界均没有给出一个有效的CE改善充分条件；实际96候选CE下降、93过原完整门。完整失败与全部候选保留。

- [完整结果与真实成本](package/RESULTS_20261221_ZH.md)
- [冻结协议](package/PROTOCOL.md) · [冻结身份](package/FREEZE.json)
- [机器结果](package/execution-v1/REPORT.json)
- [全部192候选](package/execution-v1/CANDIDATES.json)
- [全部6144逐例记录](package/execution-v1/EXAMPLES.jsonl.gz)
- [全部24份轨迹](package/execution-v1/trajectories/)
- [全部50成员manifest](package/PACKAGE_MANIFEST.json)
- [Root 独立检查](root/ROOT_UPPER32_PACKAGE_CHECK.json)
- [Root 适用范围审查](root/UPPER32_ROOT_REVIEW_20261221_ZH.md)

这是保存数据上的新增数值诊断；body/law/模型梯度/回归求解/新训练均为0，新增固定head、残差和递推工作量如实计入。binary64检查不等于interval证明。Git保留全部成员而不重复加入相同94MB压缩归档，原归档身份完整记录。

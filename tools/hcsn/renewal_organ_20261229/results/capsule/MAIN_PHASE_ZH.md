# 主线增量与本支选型

继[上次核查](MAIN_FOLLOWUP_ZH.md)后，从 [9c6ff5e4](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9c6ff5e4d9309b2a12d48e0080b6c88f2a140f33) 到 [5a98361c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5a98361c9cfc66d26143ece1a7e07e9f56775d89) 比较 Git 子树。50 件新增，3 件修改，未见删除。逐个取回 53 个改后文件字节，核对 Git 返回的标识、长度，另记 SHA256。[完整差异](main_phase_delta.json)只列变动文件，不与历史不同对象并表。以下为阅读主线数学说明、核验证据摘要后的判断，未将上游的执行次数算作本支新跑次数。

|问题|主线证据|对当前直接编辑的影响|
|---|---|---|
|核改动能否保持输出|[显式上界的独立审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a98361c9cfc66d26143ece1a7e07e9f56775d89/tools/hcsn/leased_stem_20261230/CORE_EDIT_BOUNDS_REVIEW_ZH.md)中末级 out.bias 改变后，连续状态差为 0，隐藏差约 0.08839，读出差约 0.01451。大改动上界被单位盒截断|必须测最后一级和实际决策，不能把单位盒上界当作小漂移证书|
|补偿是否成功|[共同历史回退](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a98361c9cfc66d26143ece1a7e07e9f56775d89/tools/hcsn/replayed_feature_edit_20261230/GUARD_ZH.md)原候选 102 行最大漂移约 0.057624，预算 0.001 时 102 次全部回退|回退能保护释放值，但没有部署新行为的增益。要同时记录接受数、实效和拒绝成本|
|哪些参数代表不同功能|[八坐标](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a98361c9cfc66d26143ece1a7e07e9f56775d89/tools/hcsn/parameter_gauge_20261230/README.md)去掉时间单位，[七坐标](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a98361c9cfc66d26143ece1a7e07e9f56775d89/tools/hcsn/feature_gauge_20261230/README_ZH.md)额外去掉固定观察族的票息平移。保留内生边界导数|同一观察下等价的权重变化不能计作新功能。该等价不能推到其他读出或物理时钟|
|是否用相位网络取代续生核|[自主反馈](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a98361c9cfc66d26143ece1a7e07e9f56775d89/tools/hcsn/phase_feedback_20261230/README_ZH.md)给出局部超临界 Hopf 和有限数值周期，[受迫网络](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5a98361c9cfc66d26143ece1a7e07e9f56775d89/tools/hcsn/phase_network_20261230/README_ZH.md)给出两层有限轨迹损失、参数梯度与八步下降。冻结边界对照可有相同前向和约 0.631 的梯度相对误差|对振荡和适应任务值得单独评测。没有从既有证据得到无梯度的整句迁移优势，也不能继承原续生核的状态盒、时钟与回滚证明|

本支保留有物理时间谱、可逐拍重放且分离读出的续生核作为当前操作底座。[新语音筛选](../six/PILOT_ZH.md)说明其默认隐藏量并未压过通常的前后文。拟在独立子核内改写动力学，父本不切换。原母核 [HIA 逐拍核验](../lombard/NATIVE_REPLAY_ZH.md)不自动认证新权重。实际效果要按共同解码器和说话者检验另算。主线另一个自由边界审计的 265 个按名称查得分支与本支早期 258 条引用快照属于不同统计口径。

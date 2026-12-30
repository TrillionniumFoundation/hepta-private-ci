# 两处分化改善平均表现，却放大另一种冲突

[冻结规则和键](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5381be3aac013fccb486e2b09bbd6326c38c7029) 后运行开发集筛选。[选择结果与第三组评分代码](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/dcaf29fc5eb8a9f7770ee1cda1558d0e1ffb5adf) 随后提交，再提取第三组音频。模型已接触同一来源的其他记录，分组原则见 [试验约定](PROTOCOL_ZH.md)。此处只检验一个事先选定的子代。

|组|对齐正确|六种排列总误接|仅语音错移误接|结论|
|---|---:|---:|---:|---|
|开发 500|142 → 150|39 → 24|2 → 2|通过|
|开发 480|132 → 139|40 → 30|5 → 5|通过|
|复验 480|129 → 134|47 → 44|5 → 7|失败|

24 个组合含父版。两个非父候选通过两组开发筛选。选定的笔迹和图像使用扩充笔画，语音保持不变，三张键行数从 1,710 到 2,520，列数均为 384。第三组笔迹正确增加 12，图像增加 20，语音不变。六种排列每种 480 条，相互依赖。即使原始输入类别对齐，父子也各有一次误接。没有自动晋级或开放操作。

## 参数变换

平移候选用双线性插值生成每个模板的九个栅格。语音时间变换保持首尾固定，每一步在 0、1、2 中取值，偏离原位置不超过一格，共 239 种。令 P 指按给定路径从已生成的状态轨迹抽取行，w 为单位化的键。新键 Pw/‖Pw‖ 与原查询做归一化内积。它移动编码后的状态，不等于让神经元重跑另一输入时钟。方差臂只用 90 个原始手写合成模板中心化并逐坐标除以 sqrt(var+2⁻¹²)。这些方法各有失败。主选择不使用时间变换、方差标准化、空间位移或新增声学拟合。

## 重放与撤回

按 [前一面板](../knowledge_stem/README_ZH.md) 准备文件，再将 [verify.groups](verify.py) 的 480 段 FSDD 录音放在 DATA/thirdraw。文件名排序拼接 SHA-256 为 ed080e2b1da8fb0b09dd6a4877cb6bfa279052c9b279dd6c39e8aeb53fd4488e。所有语音和书写输入均按各自来源核对。三个面板每一模态 1,460 个行号或文件名不重叠。新样本只用于选定后的比较。

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B orbit_field/edit.py EDITS
python -B orbit_field/select_child.py DATA EDITS
python -B orbit_field/verify.py DATA EDITS
~~~

开发用离散等价判据，父版每个秩与原记录摘要一致。第三组按父子父顺序重新打开磁盘权重，三次完整推理执行 432,000 次 HIA 门，撤回后逐项比对 14,400 个秩值并复核六种排列。仅为离线重载，没有持久服务的并发撤回或外部效果撤销。

# Temporal fitting v2：完整数值修复复现

本研究从原始四个初始模型完整重做24个训练端点、40个24-update chunks。它针对原v1 chunk027中合法极小hit概率导致survival舍入为1的拒绝，接入最小log-complement数值修复；原v1的39个成功和1个失败仍保留，不能导入v2人口。

## 发布时状态

源码、完整封包、14,400 TRAIN / 480 unique TEST / 90 qualification cases的数据流及接线已由独立checker复核。数值核父版本已经在实际Colab通过89 API attempts、114次autograd、684个梯度数组，并对原始tensor独立复算。**当前v2自己的六块同源/同runtime资格、24 runs TRAIN与完整TEST尚未执行，发布不是资格通过。**

v2 source manifest SHA256 `7a3f80f80309f01cf0475188c4c54be52034e179777f904a14a8b16c84830f9d`；协议canonical `e2cd992b34940585de1a57319e596e3f93d85db561bb0ff6cc14b42fa85a40bd`。源码总81文件，父版本64成员原字节保留，两处显式core/snapshot接线fork及原字节均在包内。没有夹断概率、换seed、删除失败、优化器目标变更或旧端点补位。

## 固定执行

六块为数值核、52组件测试、四个祖先的H1/H3完整资格。只有完整source/protocol、18字段runtime和全部原始档案通过，才进入24runs / 960updates / 57,600粒子路径 / 80,640core transitions。TEST固定28模型 × H1/H3 × 16来源 × 15掩码 × K4，共53,760真实四模态bundles。

所有入口用`python -B`及完整source-manifest pin。详细CLI、正常云运行接口与原祖先固定下载身份见study/RUNTIME_INTERFACE_V1.json和study/PROTOCOL_AND_WIRING_REVIEW.zh-CN.md。优先Colab/Kaggle，正常明确归属的same-runtime continuation按原checkpoint路径和SHA串行推进，每块立即归档。失败/超时/unknown不授权重抽或成功筛选。

科学源是可运行的封闭snapshot。reviews目录的独立审查脚本记录原工作区路径；重跑审计时需要保留相应父版本证据和归档，不能把复制脚本等同于重跑了实验。输入包含原病例和高精度参考，不包含模型权重或隐藏资格结果。

## 研究边界

本试验考察公开合成机制上的联合条件分布拟合和Hepta多步时序可学习性，未证明delivery-NDU收益、自然语义全模态能力、连续时间边界、general FBSDE或非凸神经网络全局最优。两个训练seed和来源bootstrap的解释限制保留在协议里。

主线不变。本分支以原temporal-v1研究commit `7047a01fba128d9ce5b5b3002ea5a397629217e5`为父，增加一个新目录。版本历史和原科学结果不改写。

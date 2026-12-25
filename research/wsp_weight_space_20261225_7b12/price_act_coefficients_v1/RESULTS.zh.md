# 真实 checkpoint 的 PRICE→ACT 参数传播界

## 已完成的核算

对 Pocket4 current adapter `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` 的原 ACT 尾部，使用 F32 原字的精确有理含义，得到三个置信特征的传播系数：

| PRICE 统计 | 系数的十进制显示 |
| --- | ---: |
| 最大概率 | 0.20556530504610401 |
| 最大与次大概率之差 | 0.20593285792724225 |
| 归一化 clamped entropy | 0.20265467753610336 |

所有精确分子和分母保存在 RESULT.json；表中十进制只供阅读。核算使用原 ACT0 的 768..770 列、ACT2 base 两行与当前 rank-one A/B，不使用舍入过的合并矩阵。1346 个 F32 字全部有限，三个原输入文件合计 802564 字节，身份、长度、header、因子 offset 与切片 SHA 均通过。

## 对编辑规划的含义

固定原七个合法选项以及 pooled、ACT0、ACT2、bias，令 PRICE logit 改变量的振幅为 `omega=max(delta)-min(delta)`。实数动作间隔改变量的已证上界为

\[
D(\omega)={5\over4}[c_0\min(1,\omega/4)+c_1\min(1,\omega/2)+c_2\min(1,21\omega/2)].
\]

在 `0<=omega<=2/21` 内，`D(omega)=S*omega`，精确斜率 S 的十进制显示为 **2.8527898366927902**。对任意 PRICE logits 的实数改变，界不超过 **0.76769105063681198**。这提供一个与共同 logit 平移无关的、由真实固定参数决定的保守界，可以与目标修复约束共同用于规划。

上界不等于实际变化。若要从已保存机器 ACT 间隔判断实际后端严格胜者保持，还必须加入独立合理的原、候选两侧机器误差界。本轮没有计算这些误差，也未读取任何一行 ACT 间隔。原 ROCm 完整头验收仍不可省略。

## 执行与范围

唯一请求 `wsp25-7b12-price-act-coefficients-v1`；source freeze SHA `4832267bf26ed1c1069b21631f3f50f25e1ced47ca2372b7b382f8ac7a0cacf8`，结果 SHA `45114c18cdc01543d4f254f1e7262c062323a6cacdb68858447de8ac78974f26`。独立数学审阅和源码包保存均在执行前完成；一次排他 INTENT 后完成，未重跑。

完整子进程 CPU **0.092729 秒**、墙钟 **0.097408 秒**，最高 RSS **12544 KiB**；计入 Python 导入、参数读取、SHA 和 Fraction 核算。主函数到结果记录前为 CPU 0.013295 秒 / wall 0.017846 秒，两种边界分列。源码准备、Library 传输、报告与归档不在该执行墙钟内。

0 Torch 导入、0 模型前向、0 梯度、0 拟合、0 DP、0 native、0 solver、0 新样本。没有创建或修改候选，不改变 matched soft LS 比较协议。无机器误差合同，不宣称机器稳定性、质量增益或生产资格。

## 来源

数学论证和 Fraction 函数位于同批 `price_act_stability_v1/`。独立审阅覆盖 softmax 总变差锐界、排序统计、clamp entropy、GELU 界、原父中心的保护子空间以及机器误差条件。

原 head 资格、标签与参数来源：[heptatrader e49c32d](https://github.com/TrillionniumFoundation/heptatrader/tree/e49c32daf8da66307463eb596eca45c16a5d9201/research/wsp_laya_head72_noop_20261225_7b12)。原 72 次完整头前向与 432 项原始量逐字一致；本轮参数算术不是额外 72 次前向。

完整私有输入仍在原授权存储。公开包只含代码、数学、输入身份与聚合结果。参数存在与源码匹配不证明在线服务已经加载该注册 candidate；本轮没有生产部署。

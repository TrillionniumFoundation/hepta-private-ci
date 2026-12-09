# 固定三时钟的数值失败吸收输出律

这是一个独立新profile：正常路径交付原完整四模态输出；已审查数值拒绝返回有类型失败记录 \(\bot\)。它定义完整的概率律，使递归NDU和完整输出风险在数值失败世界也有明确值。它没有修改 numerical-v5、旧实验、旧gradient或已封真实RR资格。

## 已完成的内容

`failure_law.py` 提供有类型primitive拒绝、有限算法fuel、固定三时钟执行、正常/失败两类持久化callback、正交失败核、full-Q终值逆效用、tagged四输出proper风险和已知有限人口风险的纯接口。失败记录不含伪造媒体，未注册异常或I/O错误直接中止。它不运行神经网络；任意opaque callback的有限终止仍须实际adapter另行证明。

`PROOF.zh-CN.md` 给出完整输出律的有限primitive条件、PSD直和证明、失败概率风险下界、保留偏好时钟的递归、RR单侧bias继承、旧梯度可能遗漏的参数依赖拒绝边界，以及任意候选提出者的联合NDU/risk gate有效性。

`components.py` 已实际执行精确有理组件。结果在 `COMPONENT_RESULT.json`：0个神经路径、0次更新、0个真实或dummy媒体文件。

`SOURCE_SITE_INVENTORY.zh-CN.md` 及JSON把8个真实源文件的110个raise站点做成只读实施清单。它们不是获准捕获的白名单。新发现是原core会根据grad/no_grad选择不同拒绝域，吸收目标必须固定这一语义。`FAILURE_CAP_PLAN.json` 给第三个直接失败率capital的后续建议与精确样本表，不改现有双capital gate。

## 目标与接口的关键决定

| 项目 | 新profile的明确含义 |
|---|---|
| 输出 | 正常完整joint输出，或单独失败原子 \(\bot\) |
| 失败记录 | code/site/primitive/clock/fuel/model/input/profile，不能冒称正常媒体 |
| target | 原固定外部完整Q，失败质量为0，不进入生成信息集 |
| 核 | 正常正常沿用原k；正常失败为0；失败失败为1 |
| 末值 | \(g_x(y)=E_Q[1/(1+\bar k(y,T))]\)，失败末值为1 |
| 时钟 | 三次固定逻辑偏好时钟，c=1/16、β=1；吸收后0新神经调用，剩余偏好仍存在 |
| 已知失败续值 | 时钟0/1/2/3分别为16/19、8/9、16/17、1 |
| 全局NDU | \(\mathcal U=1/E_XW(X)\)，不是 \(E_XU(X)\) |
| 绝对风险 | 完整conditional joint-output MMD²的输入平均，QQ必须保留 |
| 优化候选 | 允许使用带偏proposer；新独立gate只认证实际新law的改善和cap |
| 旧梯度 | 新失败边界的合法性未证明，不能沿用“已无偏”标签 |
| 真实接线 | 尚未执行；需要另注册具体站点/primitive上界/guard/RR吸收adapter |

## 三个最容易误报的结论

1. 正交失败核给 \(R_x\ge p_{fail}(x)^2\)，但风险不必随失败率单调。错误正常atom全部输出的风险2，改为一半同样错误atom、一半失败可降至3/2。因此仍需NDU改善和risk cap两个条件。
2. 失败后停止神经调用不等于删掉剩余偏好。保留原固定三时钟时，早期失败续值不是1。改变这点会定义另一个目标。
3. 输出律有定义不等于旧hybrid梯度对它无偏。参数依赖拒绝区域可以有边界贡献；有限seed程序还可以是分段常数/跳跃目标。值gate不需要proposer无偏，因此可以先给具体更新可检验的改善证书，仍不保证找到好更新。

## 已复算的有限组件

正常执行、encoder/core1/core2/core3/terminal五处失败都经过纯执行接口；算法fuel耗尽产生失败tag；未知code/site、未审查异常、I/O失败和伪正常失败回执都中止。组件的回执明确标为synthetic，仅用于有限原子接口资格，不当作真实媒体交付。

核组件核对343个显式Gram二次型、45个完整有理概率律、风险不单调反例，以及U4的−1/4和2端点。一个三期失败模型的81个四输出世界全枚举，U4期望206/225精确等于完整人口风险。

同一模型的真实递归根值为94352/126731；取消失败后的剩余偏好会得到221840/283753。相同终端边际、不同揭示时间得到3568/4813与208/279，说明最终输出样本无法一般恢复条件NDU。

三个cap的完整压缩RR值分布均与精确capped-mean递推相等，并受原单侧bias界约束。三组参数下连续移动边界的真实终值导数为1/2，旧几乎处处pathwise表达为0；显式failure事件score恢复1/2。八点有限seed程序的局部差分为0而跨边界跳跃1/16，两种目标被分别保留。

在真实包含失败atom的risk-null有限世界中，合法下注factor非负且期望严格为1，Q64资本向下舍入保持下界。此验证与完整证明共同说明gate的条件期望身份不依赖候选是怎样提出的；它不是一次神经改善实验。

## 如何复算与接线

```bash
python -B components.py
```

真实adapter调用顺序是：冻结新的生成/primitive/kernel/objective合同；将encoder、core和terminal的已审查数值站点接到`NumericalRejection`；正常payload或失败记录先真实持久化；新tagged guard检查四个独立roots的指定路径；读取固定完整Q；用`terminal_inverse`与`tagged_four_particle_risk`评价；RR只折叠已知吸收节点，并记录实际计数；候选冻结后才抽新的qualification输入和创新供联合gate。

不得通过一个外层`except Exception`、墙钟kill、跳过不成功seed、伪造媒体或将正常核评价失败改成模型失败来完成接线。源中 `Fuel` 需要覆盖primitive实际全部工作；源码hash和有限组件通过不证明opaque神经primitive已全域终止。

若另加直接平均失败率cap，可重用每个input block的四个新root首路径，用四个失败indicator的平均作为一个[0,1]增量。三个检验的alpha相加支出。四root共享input，不能按四个global IID Bernoulli扩大样本数；相同input下的条件独立不能消除输入异质性。

正RR值证明和代码来自独立已封 `ndu-positive-rr-b388`；联合gate数学与实现来自 `ndu-joint-ndu-risk-gate-b388`。本目录只复制纯依赖，不改两份封版文件。新profile的真实adapter和gate研究必须另立身份，不复用旧 numerical-v5 的统计资本或成功样本作新独立资格。

# 二元序贯停止参数场

本组件根据明确的二元观察律和每次观察成本，直接构造有理动作权重，无梯度、无样本拟合、无GPU。它是HCSN干细胞的可解释任务控制部件，不是通用语义基础模型。

## 参数到权重

准入已知固定准确率p∈(1/2,1)、正观察费用c，静态二元隐藏态、条件IID观察、半先验、正确奖励1/错误0、无折扣。正观察表示支持状态0。模型选择最优首达阈值m，保存从−m到m的格点及两个确定态，每个状态包含三个动作的精确Q权重、belief、后继、期望观察数与成功率。

```python
from fractions import Fraction
from tools.hcsn.binary_stopping_field_20261231.field import StoppingField, LoadedHead

payload = StoppingField(Fraction(3, 4), Fraction(1, 64)).dumps()
head = LoadedHead(payload)
decision = head.forward(head.initial_state)
# decision["value"] == Fraction(393, 448)
# decision["action_label"] == "observe"
```

forward读取已保存的权重行。加载器先对完整规范payload重新构造并核对，再建立不可变权重与状态映射。输入不是任意encoder向量；观察来源、实际费用、owner和可信历史由外层提供。

## 数学范围

令r=(1−p)/p、d=2p−1：

- S_m=1/(1+r^m)；
- T_m=m(1−r^m)/(d(1+r^m))；
- C_m=d(1−r)/(r^(−m)+(2m+1)(1−r)−r^(m+1))。

选择最小满足c≥C_m的m，价格相等时规范停止。内部V(k)=S_m−c(T_m−T_|k|)，外部立即停止。完整证明见[THEORY_ZH.md](THEORY_ZH.md)：它覆盖整个整数后验格与所有适应的有限期望停止规则，单列m=0、平局和c=0非取得边界。

实现预算为输入有理数64位、阈值至64、输出有理数12288位、artifact至4MiB、JSON嵌套至32层。工程预算不足即拒绝，不能夹紧后继续宣称无限域最优。浮点数、布尔数伪装整数、重复键和非规范分数不准入。

## 已实际执行的范围

34个冻结条件覆盖四种准确率、多阈值、七个价格等号、旧九态、m=37及m=64。原构造源产生34份实际权重，共1488个有理Q标量；116个独立吸收方程系统、496次权重forward返回、730次合成symbol转移完成。符号转移不是自然观察或设备任务。

执行历史保留两次失败：

1. 原记录器对dataclasses.replace的异常类型预期错误。Python3.14真实返回TypeError；34条件已完成，18个ValueError拒绝已留存，第19项单列。
2. 仅续执行剩余23项时，21项已拒绝，第22项万层JSON被原解析器接受。原来依赖RecursionError，不是明确限深。
3. 最终源码加入32层预检；完整数学类和LoadedHead类保持原字节。实际重新加载34份原HEAD，6个原始JSON正例、4个深度拒绝及原最后1个位宽拒绝通过，stderr为空。34次loader中的构造/document/dumps单独计账；没有重跑原forward、吸收求解或symbol轨迹。

最终源SHA256：89ebdc5e9af764c730b67ee919a4b272c5d7d1825011a24f984cc3fe6f156ad8。三阶段合并记录已独立全量只读核对：206份原始运行文件，另保留全部五次冻结；最终审查10965项检查，0新模型、参考或原生执行。前两轮仍为failed，不能写成一次完整通过。

三个阶段合计六入口为构造127、document108、serialization108、loader80、forward500、observe734。实际成功HEAD加载69次、成功forward496次、成功observe730次；拒绝入口与返回必须分开。原42种拒绝条件最终分别为41个ValueError和1个单列TypeError；连同额外深度33测试，46次negative调用中45次拒绝、1次旧万层JSON接受，后者历史不能抹除。

完整可公开证据见[evidence/three-run-field.tar.xz](evidence/three-run-field.tar.xz)，264成员，SHA256为465d2d3fd52bb5be47d6b43da71c79edb4d2070060f5c919fbdadb2678490b40。其中包含34份真实HEAD、完整参考解、原始调用日志、实际parser输入/返回、五次冻结源与协议、两轮只读审查。仅两份stderr的私有源码根路径做了明确替换，错误内容和行号保留；原始和发布字节对应表在[PUBLIC_PROJECTION.json](PUBLIC_PROJECTION.json)。退出记录中的stderr哈希仍指原始字节。

独立审查结果见[independent/REVIEW_RESULT.json](independent/REVIEW_RESULT.json)，原始206文件清单见[independent/ORIGINAL_MANIFEST.json](independent/ORIGINAL_MANIFEST.json)，汇总口径见[QUALIFICATION.json](QUALIFICATION.json)。冻结文件中的Library状态为当时记录，不表示本次交付状态；所有完整私有原件另行保存。

## 接入边界

旧九态HEAD、HIA停止核和普通Rust consumer均有自己的schema/执行资格，本组件不继承它们。它不自动覆盖任意先验、未知/时变准确率、相关传感器、折扣或多模态语义。改变p改变后验语义，改变c改变目标，均要求新完整身份与外层状态迁移合同。

一般有理先验的有限轨道推广正在独立研究。解析控制、记忆与生命周期的组合需各自实际验证；这里不宣称生产采用、外部任务收益或全局RSI已完成。

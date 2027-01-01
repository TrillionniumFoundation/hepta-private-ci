# 整数 Cell 参数场：实际构造结果 V1

## 实际结果

封存规则不变且没有读取新64输出，固定12个teacher隐藏锚点与64个开发保护锚点已完成一次实际整数构造。76个锚点全部合法，12个最近保护距离都严格大于0，无量化碰撞。数值体为7776 B，SHA256为61ae99a3bbdfcab023833442ab3c9e2effd0cde38b4841c145db41a2661b8744。

完整768个距离、中心、半径、逐锚点来源和计数见[ACTUAL_CONSTRUCTION_V1.json](ACTUAL_CONSTRUCTION_V1.json)；完整数值体见[CELL_FIELD_BODY_V1.bin](CELL_FIELD_BODY_V1.bin)。规则已在[6b3a5c9a](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6b3a5c9a147a8da05e23883e0dad0291989ae8a4)封存，本次未改S=65536、域256、D_i=min距离、R_i=floor(D_i/4)，未删点或换候选。

## 分离结论与执行范围

teacher到自身距离0，故12个目标都选已有W1；每个保护点到每个中心的实际距离至少D_i>R_i，故64个保护都选父W0。这应用完整768个距离的精确整数不等式；生产构造没有额外运行76次query。

连接实际模型仍要求相同body/state、隐藏字节、完整50304行head、shape和求值图。满足这些条件可继承已有native88目标margin，并使保护点完整输出逐位等于父模型。本次没有gated-native forward、新64保持或总体泛化测量。原[native88实际报告](../../joint76_native_actual_v1/ACTUAL_RESULTS_V1_ZH.md)的88次前向没有重跑。

## 实际工作量

| 对象 | 实际值 |
| --- | ---: |
| 构造attempted / returned | 1 / 1 |
| 合法向量 | 76 / 76 |
| 精确量化词 | 9728 |
| BigInt量化命名原语 | 311152 |
| 距离 / 坐标 | 768 / 98304 |
| 距离减、乘、加合计 | 294912 |
| 最小值比较 / 半径整除 | 756 / 12 |
| SHA调用 / 原始字节 | 85 / 232499 B |
| 整数体 / 共享patch | 6240 / 1536 B |
| 距离最大实际位长 | 47 |
| 模型 / tokenizer / solver | 0 / 0 / 0 |
| 新64读取 / 权重RNE | 0 / 0 |

量化包含189个half-even-down与196个half-even-up。科学坐标与距离均使用BigInt，Number仅承担有界字节、索引、计数与SHA字运算。

执行位置是functions.exec会话V8。Date.now观察366ms，覆盖factory编译和一次construct，排除输入取得、最终结果编码、落盘及Git发布。CPU与RSS未提供，均null；墙钟不作为原生速度或BP加速比。

## 来源与审阅

生产源码[construct_gate_v8.js](../v8_constructor_v1/construct_gate_v8.js)为20106 B / 9c68125df1d07df13be4d84ed168951abd0ed4f7048de03fb7176b0d71cd9301。Root全文审阅，interval_verify在运行前独立全文复核347行且无must-fix。独立数值复算将另存原件，此处不预写结果。

原AFFINE输入86463 B / 1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316；patch1536 B / 3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7。入口核三个原JSON、完整capsule、三隐藏段、76行和patch后才算数值。

完整拥有者JSON94744 B / e0fc386041e637dd8dd4b6f6ec034a8e4a6d4ff0297873141713150c226273f6，status=completed，thrown/error均null。

新64仍先完成不变父—候选实验，再做固定分支重放。HIA helper、真实head选择、多运营商版本合并及active owner切换分别保留验收。原Colab请求未被此次V8计算执行或标为完成。

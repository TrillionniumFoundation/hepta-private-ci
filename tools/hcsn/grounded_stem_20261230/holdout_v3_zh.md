# 第三份跨语言诊断的来源与方法

这份诊断依据 W3C Web Accessibility Initiative 的公开交互示例与表单教程独立构造。取材限于控件、状态、组合关系和用户反馈等设计概念。作者重新编写了中英文任务、控件集合、坐标、状态、段落及判定目标。它属于受公开页面启发的合成样本，不能视为 W3C 官方试题、从真实用户采集的任务或浏览器端评测结果。

构造时未查看第二版模型、后续开发代码和当前模型预测，未运行任何策略，也没有调用设备。此前已知第一版策略、观察格式和诊断样本，故不能声称对整个项目完全盲测。所有输入与预期在评分前固定。

## 公开来源

| 编号范围 | 参考页面 |
|---|---|
| P01 至 P10 | [WAI-ARIA 按钮](https://www.w3.org/WAI/ARIA/apg/patterns/button/examples/button/) |
| P11 至 P20 | [WAI-ARIA 模态对话框](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/examples/dialog/) |
| T01 至 T10 | [WAI-ARIA 手动激活页签](https://www.w3.org/WAI/ARIA/apg/patterns/tabs/examples/tabs-manual/) |
| T11 至 T20 | [WAI-ARIA 折叠面板](https://www.w3.org/WAI/ARIA/apg/patterns/accordion/examples/accordion/) |
| M01 至 M10 | [WAI-ARIA 复选框](https://www.w3.org/WAI/ARIA/apg/patterns/checkbox/examples/checkbox/) |
| M11 至 M20 | [WAI-ARIA 单选组](https://www.w3.org/WAI/ARIA/apg/patterns/radio/examples/radio/) |
| W01 至 W10 | [WAI 表单输入说明](https://www.w3.org/WAI/tutorials/forms/instructions/) |
| W11 至 W20 | [WAI 表单分组](https://www.w3.org/WAI/tutorials/forms/grouping/) |
| F01 至 F10 | [WAI 控件标签](https://www.w3.org/WAI/tutorials/forms/labels/) |
| F11 至 F20 | [WAI 表单反馈](https://www.w3.org/WAI/tutorials/forms/notifications/) |

## 预先固定的观察与判定

每组各有 5 条中文和 5 条英文指令，两种语言各有 3 项应操作、2 项应保持不动。总计 100 条不同题面，60 项应操作、40 项应保持不动。中英文内容分别撰写，不能视作相同题目的平行翻译。公开材料决定每组所考查的交互语义，样本配比由诊断设计指定，不能据此估算自然流量的成功率。

模型只能接收当前题面、可见段落和可见节点，评测脚本保留角色、编号、类别及正确行为。节点包含类型、文字、屏幕横坐标、屏幕纵坐标、当前值、激活状态及勾选状态。部分节点的数组顺序与视觉顺序不同。对于空间关系，以坐标方向判定。每例独立，只取单步提议。正确操作要求位置和写入文本均与标注一致。空目标要求不发动作。涉及提交或取消时，明确要求按下控件与撤回操作授权分开标注。未要求实际执行、输入或提交任何信息。

预检覆盖题面去重、每组配比、坐标范围与唯一性、动作目标存在性，以及写入目标的类型。发布后若根据这些结果调整模型，本组即成为回归集，下一轮应另留未见样本。

冻结文件的 SHA-256 为 ba9e25f5150004af745d5f809d75305d57d5d83d2efa13dbcc4e7be292192c1b。

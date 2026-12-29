# HCSN/HIA 的有限真实电脑效果测试

日期：2026-12-29（America/New_York）。本项在 Pocket4 新建的独立 Xvfb 显示上，
用冻结 v3 的实际权重与 HIA ELF 完成一个真实表单任务。没有修改用户已有窗口。

## 实际结果

模型产生 `OBSERVE → ACT`，实际执行三个 `xdotool` 命令：窗口聚焦、输入文本、
Return 提交。独立 Tk 进程收到 `hepta hcsn 85cbbb ready`，记录 23 个字符/空格
事件及最后一个 Return，界面显示 Verified。三个命令均退出 0。

相同初始事件下，父模型输出 ACT；该父调用只用于单事件反事实比较，未让父模型
另跑完整 GUI。候选的新观察倾向来自既有直接权重编辑，当前测试没有再次修改权重。

| 检查 | 结果 |
|---|---|
| 候选真实模型动作 | OBSERVE、ACT |
| 首事件候选 ACT / OBSERVE 分数 | 0.2000002861 / 0.4000000358 |
| 观察后候选 ACT / OBSERVE 分数 | 0.2005755901 / −0.5999999642 |
| 实际 X11 命令 | 3，全部退出 0 |
| GUI 收到的按键事件 | 24，严格按时间递增 |
| HIA 调用 | renewal 3、readout 3、lowpass 36，全部状态 0；含父模型一次调用 |
| 权重变化、optimizer、backward | 均为 0 |
| GPU | 未使用 |

远端 job 为 `1a2c22c9380-49c7-16e56`，终态 succeeded、退出 0，输出完整且持久。
模型和状态在这里使用 HIA Q24 arithmetic 身份，候选 ID 为
`a01da2da867aef86aa866247851daba2f2d58721f76b6bf734f48730ddfadbef`。
它使用与此前 CPU/HIA 资格相同的实际候选权重；不同 arithmetic 的模型身份分别保留。

来源：[结果](RESULT.json)、[实际事件与模型分数](EVENTS.json)、
[实际 X11 调用](EFFECTS.json)、[界面收据](gui_receipt.json)、
[运行回执](JOB_RECEIPT.json)、[独立复核](../DEVICE_EFFECT_REVIEW_ZH.md)。

![实际隔离界面提交结果](gui_result.png)

## 观测、动作与验收边界

测试使用明确的结构化观测合同：风险 0、证据 1、进度 0、预算 1；观察前后
不确定性分别为 0.55、0.05。OBSERVE 读取测试表单的存在/空值元数据，ACT
执行预定义的三步键鼠程序。间隔来自单调时钟，模型在界面就绪后初始化。
这些数值没有从截图或自然语言中推断，动作坐标/程序也不是模型自主发现。

这项证据闭合的是一个有限链路：结构化观测、HCSN/HIA 决策、真实界面事件、
独立结果收据。它没有安装生产 Agentd provider，没有验证手机任务、原始图像
理解、开放任务规划或 RSI。它与先前 27 案数值协议分开记录，不混为通用能力分数。

## 冻结与复现

执行前协议 SHA256 为
`3c7915e4f5aab88b53c932a178c305de04e2754391858fec6dc9ac6f6dcab407`；
执行脚本 SHA256 为
`6aea76fac99c301268840524894d50204e078c42d9e37c88383d9f2ef5d65872`。
上传包中的 13 份输入已逐字节核对，四个导入模块直接复制自冻结 v3 源码。
截图原始 SHA256 为
`577aab108dd087a888bbe894dcd0164f432f69e1b4e3aa40ffbabfee888fd247`。

[复现包](qualified_public_package.zip) 包含实际模型、HIA ELF、导入源码、协议、
独立脚本及原始结果。解压到新的空目录，在装有 NumPy、Tk、Xvfb 和 xdotool 的
Linux x86-64 主机上运行：

```bash
xvfb-run --auto-servernum --server-args='-screen 0 800x600x24 -nolisten tcp' \
  python gui_effect.py --root /absolute/path/to/new/extracted/directory
```

历史执行证据位于包内 executed/，不要把已有根目录输出作为新一次执行的结果。
原始 GUI 截图可选依赖 Pillow；它不参与通过条件，也没有用于训练。

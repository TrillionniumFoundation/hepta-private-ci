# 原页 192 次交互和下一批预案

[原预案](vision_protocol_zh.md)的两份固定任务在桌面上用 Google Chrome 159.0.8154.112 和 Playwright 1.62.0 离线运行。工作进程为 Python 3.12.3 与 NumPy 2.3.5。浏览器端 Pillow 10.2.0。获取 Playwright 时曾发生超时和不完整下载，拒绝不匹配文件；仅在分段取回的 47,748,926 字节完整轮子通过 SHA256 ba33bae6a13b3d9d354c751cb618af357d20fe1d57767cbcce52079bbef17ad3 后安装至专用虚拟环境。浏览器禁用 GPU。

[启动检查](vision_browser_smoke.json)与[正式回执](vision_browser_trial.json)分开。正式 192 帧均被 100,824,092 项 F32 的同一编辑子代接收，累计 HIA 复合 6,144 次、解码 192 次。设备执行只用本地合成页面，不能视为真实用户任务。

|原始页面|可见|换图|全白|
|---|---|---|---|
|视觉加法|32 对|32 错|32 拒|
|旋转多边形|32 拒|32 拒|32 拒|

每次均重新打开原件，真实键鼠事件由控制器按可见控件执行，任务本身的终态和原始分数为准。拒绝时没有触发终态，不能计为完成。这里的手工特征已经编码了大部分知识。接收 32 张票的整数求和也能重现同一提议。

## 定位与修正

[诊断程序](vision_diagnose.py)只重放四个启动检查。每帧有 30 个像素落在原来的蓝色区间，原读出只要见到一个这样的像素就会走方块路径。该路径要求单个 8×8 支撑内至少 56 个命中像素。30 小于 56，从计数上就能证明这四张图必定被拒绝，尚未调用轮廓提取。完整[数值](vision_diagnose.json)保留原图摘要、暗度和角分布，不含答案。不能把四张启动图的像素数推断成全部 32 张的像素数。

[新读出](vision_focus.py)把蓝色判断和轮廓限制在同一 105 行，并使用方块提取本来必要的 56 个像素门槛。未改变模型、权重、票数、计数方法、视口、动作与计时器。[新控制器](vision_focus_browser.py)支持 --replay 重放旧题，--trial 固定为每种任务 9,134,560 到 9,134,607 共 48 个新种子，包括两端，仍为可见、置换、空白三臂。可见各任务都要 48/48，空白 48/48 全拒且可见成功数分别高于置换。报告每组全分母成功数、错误、超时、拒绝及有效画面。旧题为诊断。新种子仍来自同一已知程序，不能作为开域视觉或独立新任务。

按原预案配好环境并使用相同 HTML 根目录，可运行以下命令。浏览器墙钟字段随机器变化。

```sh
sha256sum -c vision_browser_trial.sha256
python3 -IB vision_diagnose.py "$HTML"
"$HEPTA_VISION_PYTHON" -IB vision_focus.py --selftest
python3 -IB vision_focus_browser.py --smoke "$HTML"
python3 -IB vision_focus_browser.py --replay "$HTML"
python3 -IB vision_focus_browser.py --trial "$HTML"
```

# 两个未列入旧清单的 MiniWoB++ 页面

[旧 TASKS](TASKS) 有 23 项。本次使用同一固定上游 [9817e4c9](https://github.com/Farama-Foundation/miniwob-plusplus/tree/9817e4c9618092f2db8962e13690ed718d3f4db8/miniwob/html) 的 [视觉加法](https://github.com/Farama-Foundation/miniwob-plusplus/blob/9817e4c9618092f2db8962e13690ed718d3f4db8/miniwob/html/miniwob/visual-addition.html) 与 [旋转多边形](https://github.com/Farama-Foundation/miniwob-plusplus/blob/9817e4c9618092f2db8962e13690ed718d3f4db8/miniwob/html/miniwob/count-sides.html)。已查看两页源码设计读出，未知的是试验实例。该结果只适用于这两个模板。程序、任务、分组和判分规则固定后再实际评分。

## 观察与动作

[浏览器](vision_browser.py) 只在临时上下文打开已固定的本地文件，禁用网络、下载和服务工作线程。Chrome 视口 400×360，像素倍率 1。每轮从原页启动计时。仅截取 x 从 0 到 159、y 从 50 到 209 的操作区，排除题面、计时器和奖励显示。截图转成未压缩 RGB。每 76,800 字节是一帧，不含种子、页名、DOM、属性、动作、奖励或文件元数据。

[独立读出器](vision_pixels.py) 与模型常驻另一个进程。实际内容只来自该帧。蓝色小块的局部实心拐角落在最多八列、每列四个槽。没有蓝块时，读出器仅在上方 105 行用暗度加权估计重心，将轮廓划为 32 个角扇区，以平均半径从低越过中点为脉冲。两条路径都给出 32 个二值事件。无法形成观察时提交零事件并标记缺失。手写视觉规则带有强颜色、尺度与布局先验。目标是验证实际像素到动作这段路径，没有通用视觉识别结论。

外部提供的 vision_physical.py 需实现 build()，返回预测函数和可序列化统计。每帧调用一次 predict(bits)，返回 Python int 或 None。只给 32 个事件。约定可用 16 个状态中两条长度 5 和 7 的循环计数，票 0 保持，票 1 递增。因互素，两个余数唯一确定 0 至 34 的候选。当前入口不在宿主重算票数代替模型。人工构造事件的直接计数能作等价算术对照，该任务不能据此证明使用大模型的必要性。

浏览器收回预测后才取得可见输入框和按钮的中心及按钮表面文字，用于执行点击与键入。没有读取隐藏目标、绘图命令、答案属性或网页中的计数。匹配输入表单仅接受 2 至 20，随后输入数字并点击 Submit。按钮页按可见文字点击 3 至 7。观察缺失、无答案、无对应控件时不作操作。只认原页实际终止且原始奖励为 +1 的回合。原页失败、超时、无终态、拒答均留在分母，未触发原页终态的拒答记 null。脚本结构错误或原件改变会中止整批，不能当作通过。模型初始化在试验前完成，截图、传输、预测和动作均在原页计时范围内。

## 对照与记录

- 开发用 11 到 14，主试验每页用 8275460 到 8275491，共 32 个字符串种子。每页分别进行可见、同页打乱和全白三个条件，共 192 回合。保持相同任务实例，不能视作 192 个独立样本。
- 首组逐例取当前截图给读出器。第二组用固定摘要排序的下一项作为供图实例，最后一项取第一项。即使不同种子给出相同像素或相同答案也不剔除。第三组遮住整个输入为全白。两组每次都重新打开当前原页并核对初始 RGB 逐字节一致。
- 原始聚合附每轮种子、当前截图与实际送件摘要、供图种子、票位图、观察标志、模型预测、控件布局索引、动作、终态、原始分数、超时、全对和墙钟毫秒。票位 0 为首个事件。布局表仅记录可见控件，不给模型。记录三臂汇总和模型返回的调用统计。控制端与模型由同一实验方启动，进程分开不能证明独立机构复验。
- 合成自检只运行读出器。检查一张白图、100 种小块数量对、5 种边数各 181 个旋转角的近似多边形。V8 原型对 905 个轮廓均恢复边数。Python 自检和真实浏览器成绩须单独报告。

## 本地复跑

浏览器端需 Python 3.12、Pillow 与 Playwright，模型端需 NumPy 和对应物理模块。CHROMIUM、HEPTA_VISION_PYTHON 和 HEPTA_VISION_MODEL 均指绝对路径。HTML 是上述固定仓库的 miniwob/html 本地根。图像模型进程会获得 HEPTA_VISION_MODEL，在实际测试前由 build() 完成初始化。此清单只固定观察和控制端，另需在发起试验前固定物理代码和权重。

```sh
sha256sum -c vision.sha256
"$HEPTA_VISION_PYTHON" -IB vision_pixels.py --selftest
python3 -IB vision_browser.py --smoke "$HTML"
python3 -IB vision_browser.py --trial "$HTML"
```

以下六个相对文件名是唯一本地网页依赖。四个共享文件与 [旧摘要](mw.sha256) 一致，程序仅按原文字节接受。

```
42fa2a627721582d2dae15716e59691ac1e87ade875dc2be21db167ccd935b4d  miniwob/visual-addition.html
507646195382fb14bbdc7c18137bc6d16af4b58ee479cbdb5c0aaf371015503e  miniwob/count-sides.html
795f8e686125b71e89a21ffe9e03406c6498f1e135175ba63321f3051a720042  core/core.css
db8f489ab947a3194b99e718bce5e59ea9aaf0a3c35410d8c9c79e56e6123d14  core/core.js
8ca4da6691fb142cd76283014e887e7c3e61e3b63eff9ebb08eeb5c51d56aafb  core/d3.v3.min.js
65301ee11f483df7e9114f3fac2e2938e8b56933fecbed36bce310e2d8d90368  common/ui_utils.js
```

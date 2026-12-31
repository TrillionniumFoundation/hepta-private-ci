# 用原生 HCSN 时钟配对同一句话的两次录制

## 研究问题和新样本

[上一轮固定时窗外测](HISTORY_AV_REPEATED_RESULT_ZH.md) 使用录制条件 02。它未通过四项主检验，预定描述项中的统一重采样得分较高。本轮仅用此前未进入两轮主评的条件 03、强度 01。以同人同句的两次录制区分是否能识别同步事件。固定四项主判断，不替换模型、不按分数补样。预案提交前只做合成数据和编译检查，尚未读取新条件的片段。

材料沿用 Livingstone 与 Russo 的 [RAVDESS](https://doi.org/10.5281/zenodo.1188976) 和 Swanson、Livingstone 与 Russo 的 [RAVDESS Facial Landmark Tracking](https://doi.org/10.5281/zenodo.3255102)，两份发布均列 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)。本次为非商业研究，使用原发布者提取的嘴部坐标。人员 1 至 4 不进入评估。人员 5 至 24 各两句，每句一对、每对两次录制。合计 20 人、40 对、80 段。仍是同一人群，新材料仅独立于此前的录制片段。按原始顺序每五人汇总，一至二块、三至四块分别作为前后半区。不输出原媒体、轨迹、个人或逐对结果。

[只读取样](history_av_clock_source.py) 相较上轮工具仅将条件 02 设成 03。仍只通过固定官方同域归档的有限范围提取，单路串行，预计 162 次请求，最高 220 次且累计请求字节小于 48 MiB。校验目录尾与成员路径、尺寸、压缩和 CRC，保留匿名组收据。遇错误只用预定传输重试。已封存组不重复请求。全部核齐才作确认判断。采样窗和格式同 [上轮预案](HISTORY_AV_REPEATED_LOCK_ZH.md)。

## 直接写入的状态和读出

所有样本统一裁切 [1.10, 2.30) 秒。24 格主输入用同一非线性采样映射 $g(u)=u+u(1-u)/2$，音频对应格的均方能量、视觉取格中心的内唇开合比。两路均不传文件长度、人物编号或条目路径。

第 4 至 24 格，每路计算当前值与前三格分别比较的三个符号，不先相加。每格共十二路独立的三值串。正负符号和零进入 [HIA 原生核](../clock/direct24/terminal24.hepta)，零是一次中性更新。四个状态差按快速边界、快速就绪、慢速边界、慢速就绪顺序记为 $f,r,s,t$。从 0.5 冷启动，连续 21 拍，每拍读出。[直接赋权](history_av_clock.py) 产生五列，即原 fast、$-4r$、$4s$、$-4r-1.5s-3t$ 和原 cubic。每列截断到 ±4，乘 4096 后取最近偶舍入整数。三个时距相加，再对两次录制的对应通道作差。

[等预算选择](history_av_clock_fit.json) 只在合成样本上进行。输入是两次录制共享时刻模板、各自带抖动的七峰曲线，每组 384 对、四组共 1,536 对。HCSN 和 EWMA 分别比较 10 行手写整数权重、3 种视觉延迟、3 种共同延时差和 3 种声音预加重，共各 270 个。目标是四组平均方向分数加上最小组分数的四分之一。EWMA 各通道衰减取自 HCSN 中性步进系数，稳态尺度和符号按五列的定义匹配。没有反向传播、GPU 训练或真实材料拟合。

两种状态独立选中同一个第四列、视觉延迟一格、共同差分和声音预加重均关闭。权重文件含每臂八个 int8，两行均为 [0,0,0,1,0,1,0,0]。视觉列向后移动一格，左侧补零。声音列乘四。实际应用读取这 16 字节，逐项校验选型记录。在两输入列 $V,A$ 上计算 $D=V^\top A$。同步判断按正、零、负给 1、1/2、0。方向分数为

$$R=\frac{D|D|}{(V^\top V)(A^\top A)}.$$

分母为零时记 0。由 Cauchy 不等式其值在 −1 与 1 之间。它是带符号余弦平方，不解释为概率或成功率。每对的符号、方向分数与参与者平均用整数和有理数计算，汇总均值再转为二进制浮点。

[运行器](history_av_clock_event.py) 的主臂和等时格对照使用 HIA v8 原生状态，并对五个量化列逐值与向量化参考核对。重置和 EWMA 用向量化实现。HIA v9 解释器执行平方差内积，与整数点积交叉检查。输入比较、索引、量化、聚合和统计在 Python/NumPy 执行。两代 HIA 依赖分进程装载。

## 判定与检验能力

固定每人两对平均后进入检验。四项检验依次为主臂准确率减 0.5、方向分数减逐拍重置的同一读出、方向分数减等预算 EWMA、方向分数减原 fast 同延迟读出。用精确零判定个人差值是否平局。去平后单侧精确符号检验，假定零假设下人的非平正负等可能、相互独立。每项要求单侧 $p\le1/80$，前后半区的均值差均严格大于 $10^{-12}$。四项全过才算联合通过。每项同时公开两种口径及非平人数，非主口径的 p 只作诊断。只有三个实际对照的二值成功率在前后半区也均有正增，才报告为本面板任务改善。方向分数改善不能代替多做对任务。另报等时格、去延迟、统一变形下上轮转折头及其无投影和静态秩、音频逆序及全部非零循环移相均值，均不改主选择。

[控制实验](history_av_clock_control.json) 在四个新合成条件、各 512 对上，HCSN 正确率 85.64%，EWMA 为 86.33%，fast 为 85.35%，复位为 78.00%。与 EWMA、fast、复位的判断分别只有 44、40、330 对不同。测算单项精确符号检验，即使七个非平参与者也须全赢。20 人全非平须至少 16 胜。非平中真实胜率为 75% 的假设下，20 人全非平的单项功效约 41.48%，单项功效首次达到 80% 需要 37 名非平者。前后半区等附加要求还会降低通过概率。两句话和两个时间网格均不能扩大独立人头数。未通过不能据此主张体系等价。

## 复现

依赖 [原生环境](../clock/direct24/NATIVE_ZH.md) 和 [解释器环境](HISTORY_AV_REPEATED_LOCK_ZH.md)。下述命令在本目录中执行，控制检查也会重新校验模型源码和权重。若没有权重文件，控制模式加 --emit 可从选型报告重建。仅在有相应材料使用许可时启动 public，目录必须空置。

~~~sh
python3 -I -B history_av_clock.py new_fit.json
python3 -I -B history_av_clock_event.py compile --tools "$TOOLS" --hepta "$HEPTA_ROOT" --terminal ../clock/direct24/terminal24.hepta --lib clock.so
python3 -I -B history_av_clock_event.py control --deps "$COMPILER" --lib clock.so --output new_control.json
mkdir fresh
python3 -I -B history_av_clock_event.py public --deps "$COMPILER" --lib clock.so --output fresh
python3 -I -B history_av_clock_grade.py fresh new_report.json
~~~

源锁定摘要如下。CPU 单线程。独立 [评分程序](history_av_clock_grade.py) 仅读聚合块。

| 文件 | SHA-256 |
|---|---|
| history_av_clock.py | 028d51aae704badfff943ad3409e749bc4e12e67a79254efa78a8ae1187f8982 |
| history_av_clock_source.py | b5619b8ed87548d328dff28f42c499bd3f6ad601bc30510b2c3f9358e1019b0b |
| history_av_clock_event.py | 5f6855c922bc5b4c824c66e9c4f36bb360231a28fbf6f24c0da8822d66fb815f |
| history_av_clock_grade.py | 863ef4870ce4169573f16073fc5cdd5b0e2b8ffd20581af93a50d011ea48eb2f |
| history_av_clock_fit.json | f48e012e450f82e82c6bb844098de5a02f5e672be20691b6b71a37de47352c5e |
| history_av_clock.i8 | d871b21b7a3e5e3ca95028b7df8261d6527511ee5a753ba8495f689798f44ef0 |
| history_av_clock_control.json | 7e9238c463798f0c7328db927c4c413b33b15de8024e1b1f1854bac9fd93429a |

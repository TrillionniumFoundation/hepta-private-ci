# 已执行的网页控制与语言迁移

## 页面任务

[初始协议](PROTOCOL_ZH.md)固定于 59c075d28013，[策略锁](FROZEN.sha256)固定于 447ea4b5e798。来自 MiniWoB++ 的 [23 份原始任务页](TASKS)由 Chromium 158.0.8127.0 离线执行。Python Playwright 1.62.0 提供鼠标、触摸和键盘事件。每个任务的 20 个新实例使用相同的一组字符串种子，数据模式 test，最多 16 次动作，网页终止且原始奖励等于 1 才通过。合计 460 个任务种子对，两个输入接口合计 920 回合。页面脚本自行判分，动作模型不读奖励、页面脚本、目标标签或任务名。测试范围只覆盖作者已看过模板的任务子集。

| 输入接口 | 成功 | 动作提议 | HIA v9 决策 | HIA 原生 Q24 插值 |
|---|---:|---:|---:|---:|
| [鼠标](mouse.jsonl) | 460/460 | 1,091 | 1,091 | 1,885,248 |
| [模拟触控](touch.jsonl) | 460/460 | 1,091 | 1,091 | 1,885,248 |

两个接口均使用相同桌面大小的 Chromium 视口，触控启用了 has_touch。浏览器把模拟触摸转换成页面事件，文字由键盘插入。没有连接 Android 或 iOS，也不代表真实桌面应用。两个接口用了同样的页面和种子，动作轨迹一致，不能当作独立的自然样本。

### 输入、分化和误差归因

在 [policy.py](policy.py) 中，母读出将当前控件和已经访问的目标降权，六条子读出按显式系数分工处理点选、遍历、勾选、录入、聚焦和像素辨色。每一条都是独立不可变的整数权重向量，共用状态核。题面解析、目标文字匹配、顺序优先级和可见性由人工规则实现。读取 DOM 的部分限于显示区域的题面、可见文字、类型、状态、值和命中点几何。每个候选的分数由 [HIA 程序](hia_action.py)在参考 VM 中执行。高精度边界与就绪度由 NumPy 计算，θ 记忆由仓内 HIA 的原生 Q24 动态库执行。视觉分支只拿题面、160×210 的 RGB 像素与点击历史。该分支先由专门的像素读出选择坐标，HIA 只对一个候选作门控。

每个地址按事件驱动写入正负脉冲。可见状态与读出的访问标志共同决定后续动作。用同三项记忆任务、同种子重跑。完整模型从鼠标结果取对应 60 回合，其他五臂额外跑 300 回合。

| 记忆方式 | 两次顺序点击 | 普通跨标签 | 困难跨标签 | 合计 |
|---|---:|---:|---:|---:|
| 双状态与 θ | 20 | 20 | 20 | 60/60 |
| 只用 θ | 20 | 20 | 20 | 60/60 |
| 只用双状态 | 20 | 20 | 20 | 60/60 |
| 每步清零 | 0 | 16 | 9 | 25/60 |
| 精确访问集合 | 20 | 20 | 20 | 60/60 |
| 固定单头注意力读出 | 20 | 20 | 20 | 60/60 |

清零发生在记忆通道，页面自身的状态仍在。结果表明，过去动作对这三项任务有用。其他五种完整轨迹逐步一致，没有证明 HCSN 相对精确集合或注意力更强。这一注意力对照仅替换访问检索，未运行预训练 Transformer。三档模型分别编译出首层就绪通道，替换相同地址记忆，[各 60/60](projected.jsonl)。这些执行没有逐步调用十亿参数。全宽成绩在[独立实验](architecture.md)中。

[核验代码](check_results.py)逐项检查任务、种子、对照、输入接口、步数以及网页结束与奖励是否一致。[汇总](checked.json)涵盖 920 主实验、300 记忆对照、180 首层投影、720 运动干预，共 2,120 个回合。后面三类有意重复条件，不汇成一个通用成功率。原始网页数据留在上游，程序从固定版本加载，哈希见 [mw.sha256](mw.sha256)。

### 输出端

将两组各 1,091 步输入[辅助提示器](effector_zh.md)。[逐步核验](cues.py)从文字、光栅图、三段提示音和三帧动画独立回读角色、坐标，[合计 2,182 步一致](cues.json)。两组各 395 个不同的角色坐标组合，顺序摘要相同。这里的可逆编码不涉及语音识别、自然语音合成、开放图像或视频创作。

## 首次迁移与后续开发

以下是另一种评测。单条界面描述仅提供题面、可见段落与控件。期望输出为唯一坐标及应写入的文本，或拒绝。每次都重置短期状态，无动作实际执行。用同一判分器对全部输入评估，没有因拒答而剔除案例。人工设计的错误与有效指令比例不代表实际流量。

| 评测组 | 原策略 | 双语子代 | 加入空间关系子代 | 解释 |
|---|---:|---:|---:|---|
| [A](propose_probe_zh.md)，50 次应动作 | 44 | 100 | 100 | 后两列为开发回归。双语子代初试 98，修复两项 |
| [B](language_holdout.json)，50 次应动作 | 47 | 79 | 100 | 双语子代首次接触。空间子代用本组开发 |
| [C](spatial_holdout_v3.json)，60 次应动作 | 38 | 52 | 52 | [重新构造的控件状态和依赖关系](holdout_v3_zh.md)，三者首次接触 |

每行均为 100 条。C 上拒绝所有动作能得 40；原策略比此基线还低。空间子代在 60 个应动作样本中正确 14、漏提议 42、目标或填入内容错误 4，在 40 个应拒绝样本中仍有 2 个误提议。两种新策略都是结合已见错误手工增加词汇、语法、匹配与动作掩码的候选。空间子代在有方向条件时直接执行 HIA 整数线性读出。只把动作得分提高到固定门限解决不了指令歧义。后两版未替代网页模型，不能把网页满分与语言分合并成同一端到端能力。C 之后若继续调试，须另取新来源。

## 重放

先按 [interfaces.md](interfaces.md) 准备独立的 Hepta 仓库或 26 个文件，将其根目录设为 vm。Linux x86-64 环境，Python 3.12，NumPy 2.3.5，Pillow 13.0.0。使用可用的 Chromium 可执行文件设置 CHROMIUM。原机器系统启动脚本指向缺失的二进制，实验以 npm 包 @sparticuz/chromium 158.0.1 解压的 headless shell 成功运行。不同浏览器、字体与触控实现可能引起坐标差异。所有日志路径都要求新文件。

~~~bash
root="$PWD"
d="$root/tools/hcsn/grounded_stem_20261230"
work="$(mktemp -d)"
git -C "$work" init -q
git -C "$work" remote add origin https://github.com/Farama-Foundation/miniwob-plusplus.git
git -C "$work" fetch --depth=1 --filter=blob:none origin 9817e4c9618092f2db8962e13690ed718d3f4db8
git -C "$work" restore --source=FETCH_HEAD --worktree -- miniwob/html
export MW_HTML="$work/miniwob/html" PYTHONPATH="$vm:$root" OPENBLAS_NUM_THREADS=1
cd "$d"
sha256sum -c FROZEN.sha256 EDIT_FROZEN.sha256 REPAIR_FROZEN.sha256
sha256sum -c LANGUAGE_FROZEN.sha256 LANGUAGE_HOLDOUT.sha256 SPATIAL_FROZEN.sha256 SPATIAL_HOLDOUT.sha256
python check_results.py
python test_policy.py
python lab.py test "$work/mouse.jsonl"
python lab.py test "$work/touch.jsonl" --touch
python lab.py memory "$work/memory.jsonl"
python visit_lab.py "$work/projected.jsonl"
python motor_lab.py "$work/motor_mouse" mouse
python motor_lab.py "$work/motor_touch" touch
python spatial_eval.py holdout_v3.jsonl
python cues.py
~~~

最后一行处理本目录附带的原始验收记录。重跑产生的文件留在 work，避免覆盖已冻结证据。

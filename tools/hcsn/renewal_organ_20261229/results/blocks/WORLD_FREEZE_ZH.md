# Blocks 全部预测和计分程序冻结

本文件沿用 [首份预案](BLOCKS_PROTOCOL_ZH.md) 的两个分区、三个来源和全部测量规则。发布这一版之前只取 TRAIN 原始字节。固定最终臂名为 edited，对照为 initial 和 literal。其余臂即使训练分数较高也不接替最终臂。[计算依赖表](world_lock.json) 的 SHA256 为 a7a5a455a63b898dc9cc342accab4127ac0c00b40d1c4452481248f7bfc3902c，24 个条目相对研究目录定位。权重直接赋值及一次训练侧自编辑见 [world_write](WORLD_WRITE_ZH.md)。冻结期间不再更新权重、分词、评分、缺失处理或选取策略。

## 预测范围

- edited、initial 分别用相同 [五拍](WORLD_CLOCK_ZH.md) 坐标分支和编辑后的准入行、未编辑的准入行。受控投影来自 0.1B 规格的活动行。为令计算可复核，先用 HCSN 扫描 4096 个事件掩码，与有符号整数读出逐一核对再查表。每次新命令都实际推进坐标通道五拍，所有九项读出逐一检查。宿主仍承担文本解析、离散选取和几何约束，模板生成的修订坐标由宿主量化。
- literal 是原直接语句基线，field 是早期七角色方案。linear 用整数直接代替时序计算，包括分轴提议和编辑选择。erased 每拍抹去坐标状态，保留分轴选定的主体，跳过后处理。
- safe 取所有通过格点约束的提议，raw 跳过保护，board 和 retained 分别要求在整个域和旧命中域内不增距。local 和 nearest 只在 edited 之后作不同移动限额的碰撞修正。no_split、no_pair、raw_shape 分别去除分轴锚、双锚点或替换空白形状通路。不同算法的计算预算不相同。

[封存程序](world_seal.py)只向[推理子进程](world_worker.py)传一个分支选择和单个可见观测。无目标、路径、索引和往后指令。预热之后用 Python 审计钩子禁止推理期间再次打开文件、枚举目录、启动子进程及连接套接字。独立指令以索引散列顺序和全逆序分别在新进程完成，全部动作逐字节一致才写入。每个完整世界的每一臂都从真实首盘单独开始，此后只在预测盘面递推。隔离用于限制无意的信息流，不能替代通用进程安全隔离。

[评分程序](world_score.py)必须收到 release.json 的外部 SHA256，逐份复核封存、投影、全部命令、分支长度、格点精度和源码身份，验完两份留出再开始计分。两个评分器独立构造参照，分离逐世界符号翻转的实现，核对所有离散结果及相对或绝对 2×10⁻¹³ 内的浮点。报告中保留末位不同计数。完整输出的散列保存在 seal.json。逐条动作不上传。

## 准入条件

回报 dev、test 各自和合并数据。edited 的单句 joint 必须在每一分区严格优于 literal，合并后每个来源不低于 literal。相对 initial 要求合并 joint 严格增长且不丢失任一条旧 joint。保留连续执行、碰撞、编辑对每一控制的得失、源数据去重、适用域偏离以及与线性实现的差异作为独立审计项。这四个条件只决定本试验门。无法从一次实验推出真实设备闭环或持续自我改进。若出错，记录失败，原样复跑只允许恢复中断，不能看过成绩改方案再报同一留出。

## 全训练重放

[清单](locked_train/release.json) 固定 168 个世界和 [15 臂输出](locked_train/train/seal.json)。[双重评分](locked_train/scores.json) 的 2413 个离散字段相同，767 个浮点字段中 140 个末位不同，仍符合容差。换序核对 350775 条动作，连续阶段另有 38880 次输入。edited、initial、literal 的独立 joint 为 14977、14880、9276，分母均为 23385。相对 initial 得 97 失 0，连续碰撞多 7，终盘由 26 到 30。linear 与 edited 全部字节一致。raw 命中 15148，但相对 edited 得 406 失 235。训练总分最大不代表满足保持要求。

在本目录下运行。SOURCE/train、SOURCE/dev、SOURCE/test 分别放原压缩文件，按 MNIST.json.gz、Random.json.gz、Version2.json.gz 命名。先建立空的输出父目录，TRAIN_RUN 和 HELD_RUN 应是未用过的子目录名。NEW_SHA 必须取自独立登记的封存清单摘要，不能由待核文件现场替代。

~~~sh
python3 -I -B world_seal.py dry "$SOURCE" "$TRAIN_RUN" 0
python3 -I -B world_score.py "$SOURCE" "$TRAIN_RUN" 9210cab1c10c98323f33538d46bcad9f38d06d80583db59af04f318ce8db6139 "$TRAIN_RUN/scores.json"
python3 -I -B world_seal.py seal "$SOURCE" "$HELD_RUN" 0
# 两个 seal 和共同清单对外固定后再运行评分
python3 -I -B world_score.py "$SOURCE" "$HELD_RUN" "$NEW_SHA" "$HELD_RUN/scores.json"
~~~

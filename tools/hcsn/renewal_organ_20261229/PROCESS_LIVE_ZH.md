# 将存在性与地点判断分别写进参数

## 证据与选择

[训练上限证明](results/trainingbound/TRAIN_CEILING_ZH.md)给出了只使用旧 12 位地址的局限。即使知道每个标签且允许随意填写任意 4096 项决定，在线短长两路在训练上只能达到 4431/9904，保住每个原对则只有 4410。为减少信息混合，允许独立判定一个实体是否存在、在场时位置是否有依据，以及另一个实体能否提供候选。[跨实体分支](results/processplace/PROCESS_PLACE_ZH.md)按地点、来源、容器和转化关系给出提案。线上因果臂关闭全段提案。

[第一版](process_life.py)给出两个额外地址。从手填的逻辑电流按脉冲响应写成 24、30、38 层的 41 维 F32 向量，各自保存在 [exist](weights/process_exist.json) 和 [place](weights/process_place.json)。主机先读存在性，失败返回不存在。若存在，先取确定的基线地点，其次短窗提议，最后长记忆。候选缺失或第二门未通过，返回存在但地点未知。原先明确消失一词仍可被其余存在项覆盖。改版对肯定消失使用 −52，对失去旧地点的运动使用 −64，相关正项的最大可能和分别为 52 和 64。加上偏置存在门至多 −11，地点门至多 −9。负面证据能否被解析出来仍是另一个问题。

[第二版](process_live.py)保留独立门，另加入有限否定范围和运动方向。参数见 [live](weights/process_live.json) 与 [loc](weights/process_loc.json)。第一次[边界实测](results/processnegation/edges.json)在 19 组中还漏了主体明确否认消失时的旧位置，因长记忆已被早期解析清空。补上之前已报告地点对否定句的支持后，[重测](results/process_edges.json)在两种可见范围内均从初稿 8/19 到 19/19。这里的题目用于调试，规则不覆盖任意句法、否定嵌套、转喻或丢失未输出的历史。未经验证不得将消失线索的可靠性等同于门的代数约束。

## 训练侧验证

[首版](results/process_life_train.json)、[保留的中间版本](results/processnegation/train.json)和[修订版](results/process_live_train.json)均只在训练投影测试，报告数字为严格匹配数，改对与改坏都相对整段 policy。表中各行由各自文件 metrics 字段计算，回放时第一版和修订版的 life 和 forward 在各自报告内同名。

|版本|句后 /9904|具体地点|变化事件|终态|整轨|改对|改坏|
|---|---:|---:|---:|---:|---:|---:|---:|
|原整段门|4371|728|867|518|47|0|0|
|初稿|4261|716|873|482|36|596|706|
|修订版|4426|705|925|521|53|380|325|
|修订版仅前缀|4434|550|862|514|47|308|245|
|移除外部地点|4429|671|917|517|49|347|289|
|循环替换供体|4427|703|922|524|53|378|322|
|地点免审|4438|780|950|509|59|418|351|

在线版超过先前 4431 的限额 3 格，因为特征和动作集合均已改动。这里没有突破原有假设下的数学上限。去掉外部提议和打乱供体也能在句后得分上超过完整版本。直接允许所有地点获得更高总分，削弱最终状态。故完整臂作为明确可被否定的实验假设，所有负对照继续保留。没有放宽准入门槛。两版权重和解析规则都是人工设计，不能算作自编辑的独立增益。

## 复算

在[在线试验](PROCESS_ONLINE_ZH.md)的实验副本中再将 results/processplace 的 process_place.py、process_place_bounded.py、process_place_window.py 复制到脚本同一目录。FIRST 和 SECOND 为两个不同的已有空目录，输出参数与本实验的 weights/process_ 加原文件名逐字节比对。回放初次修订可在另一份副本中用 results/processnegation/process_live.py 覆盖同名脚本。

~~~sh
python3 -I -B process_life_train.py "$TRAIN" "$FIRST"
python3 -I -B process_live_train.py "$TRAIN" "$SECOND"
python3 -I -B process_edges.py
~~~

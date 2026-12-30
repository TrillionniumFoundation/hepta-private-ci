# 独立自然语言过程追踪的开发面板预提交

按[双重核验协议](results/propara/PROPARA_PLAN_ZH.md)使用筛查后英文自然过程网格，开发面板的盲投影 SHA256 为 `caefb8ab58aee04406d19df25e7fc63a1b1ac6dca1cd7482796d203d25692c96`。32 段、128 个独立参与者槽，857 个句后状态。每段的第一列为初态。开发标签和输入均未提供给本次建模。训练侧的公开词句、标注、失败和指标已用于设计算法。测试面板另行冻结。不得把这一轮的事后修正计作本轮盲测。

## 从已有细胞分裂

[权重程序](process_field.py)验证父代的确切参数身份，保留受控问答任务使用的 0 至 20 号 HIA 门，为新任务手工填写原来未用的 21 至 31 号门以及稀疏英文动作和角色连接。[解析器](process_tracker.py)将词类对通过同一五拍投影编码，读出位置、来源、产生、消失、代词和语义变化线索。动态名词短语取自段落，只在本实体的轨迹中编号。实体独占临时地址，先前状态位于 250，每步输出用 2 至 230，初始用 1。当前实现只处理 1 至 229 句、每实体少于 512 个局部符号、至多 4096 条事件。每个参与者独立处理，相同名称仍会预测同一轨迹。需要不同身份时存在已知限制。对外 `-` 为不存在、`?` 为存在而地点未知，两者都计入评分。

[自检程序](process_search.py)没有训练或盲样本参数。从人工变换中产生 480 组自检，短场景先由初代答复。必须保留原答，代价为扩展不一致数加翻转数。对六个二元开关穷尽 64 项。[首轮](results/processfirst/first.json)漏掉 80 个转化场景，原因是 turns 在移动列表中先匹配。修复后[全部自检](results/process_search.json)唯一最低为 6，掩码 63。起点 400，单坐标贪心终点 84。确认历史保护和转换定义均为人设先验，不代表自发创造了训练目标。子代参数见[权重](weights/process_child.json)。

## 失败证据与人为修正

[完整训练对照](results/process_training.json)保留所有掩码。训练侧句后分数 seed 4225/9904，selfedit 4024，后者改对 1368、损失 1569。具体位置由 300 到 1110、整条轨迹由 33 到 127。反面是变化步多对 148，稳定步少对 349。自检目标并不识别自然域损失。详见[六位参数场的离散证明](results/processcube/PROCESS_CUBE_ZH.md)和[按出现时段分解](results/process_damage.json)。所有完整非平凡行为都在训练稳定步上退化，故未将单纯自检作为上线判据。

[独立输出门](process_readout.py)在读出时比较掩码 24 与 63。前者在已知训练网格上句后总分最高，故这个比较明确用过训练监督。后者保持内部记忆，外部输出不反馈到它的轨迹。手填 11 个特征系数和常数项，包括当前位置证据、前后再次出现、近期、来源、实体消失和后文印证。规则固定后，沿用原 HCSN 的 41 个脉冲响应。设全关响应为 r₄，第 j 时刻单脉冲为 rⱼ，层数 L，第 j 组第 k 位系数为 a。把该行权重设为 a√L/(rⱼ−r₄)，最后一行设为所有位权重之和的相反数。除回 √L 便得整数分数。固定常数位 1，偏置为奇数，其余项为偶数，整数边界距零至少一。按最近整数后大于零才报告长记忆值。对全部 4096 组做实数和实际浮点核验，查[收据](results/process_readout.json)。直接整数实现应等价。

[训练侧复核](results/process_verify.json)中 policy 命中 4371，仍低于 short 的 4410 和独立训练段留一检索 4447。policy 的具体位置 728，变化事件 867，整轨迹 47。仅报告表现较好的单项会掩盖保持性损失。原问答 20,000 输出完全相同，原事件编码只发前 21 行，实际以新表重放。不得据此推论旧任务以外均不受影响。

## 固定开发判定

[运行程序](process_blind.py)摘要为 `087a51fa3fe56b62b63fa3edd69000e44fa760651de66fd542af5a1576f66720`。固定 17 个版本与源内 PAIRS 的 23 个方向。policy 是人工调试的主系统，selfedit 是自检产生的独立报告版本。不能用最高分者替换任一主张。

|版本|允许的信息与操作|
|---|---|
|seed、short、greedy|手填初代 0，训练诊断选择的短期规则 24，贪心 60|
|causal、selfedit|联合搜索子代，前者关闭所有回填，后者可读整段|
|online、policy|各自混合短期和长期规则，前者不读取未来特征，后者可用整段|
|host、clockoff、reverse、muted|分别为两处整数直算、词码每拍重置、词对次序互换、输出门静默|
|absent、unknown|两种合法定值|
|name、order、retrieval、blend|只读[训练计数基线](results/propara/PROPARA_PRIOR_ZH.md)，可用整段，单独报告|

1. 主指标是 post。要求 policy 对 seed、short、selfedit、retrieval、blend 均严格增加，且对 seed 的具体位置和变化事件正确数都严格增加。另验主版相对 seed 无逐格原正确损失。两道门分别报告，不得把净改进当保持。
2. 自编辑增益要求 selfedit 对 seed 和 greedy 均严格提高 post，对 seed 位置和变化事件均提高且没有旧对变错。在线改进要求 online 对 short、causal 均严格提高 post，单列 online 对 seed。在线只使用已知参与者和已见句子，训练侧已核对全部前缀。整段回填绝不计作在线收益。
3. host 与 policy，muted 与 short，必须分别逐格相同。对照违反身份条件即停止判分。所有统计按预提交的 23 个方向保留，包括负结果、终态、稳定步、变化步、整轨迹及段级配对。按[预定归因](results/propara/PROPARA_ATTRIBUTION_ZH.md)检查语料重合及最后提及之后的误差。三元组 policy/selfedit/short 仅指输出比较，不把它当作内部写入记录。
4. 无独立反馈不批准覆盖生产模型。即使本面板全通过，也只允许对这批开发题下结论。需要另一次预提交和独立测试、其他自然领域和实际操作复验。

## 复算

在新的实验根目录副本，把下列依赖放在程序旁。TRAIN 只用于复算对照统计和训练诊断。新输出目录均预先不存在。开发输入按投影协议重建。Python 3.12，NumPy，Linux x86-64。推理只读已冻结的计数和无答案输入。

~~~sh
cp weights/story_admitted.json .
cp weights/process_readout.json .
cp results/story_seal.json .
cp results/propara/propara_prior.py .
python3 -I -B propara_prior.py "$TRAIN" "$COUNTS"
python3 -I -B process_search.py story_admitted.json lexical_head.json eventfield.b64 "$CHILD" "$TRIALS"
cmp "$CHILD" weights/process_child.json
python3 -I -B process_readout.py "$NEW_HEAD"
cmp "$NEW_HEAD" weights/process_readout.json
python3 -I -B process_diagnose.py "$TRAIN" "$GRID"
python3 -I -B process_damage.py "$TRAIN"
python3 -I -B process_verify.py "$TRAIN" "$STORY_BLIND"
python3 -I -B process_blind.py "$DEV_BLIND" "$COUNTS" "$OUTPUT"
~~~

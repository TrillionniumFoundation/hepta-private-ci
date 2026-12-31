# 关系规划的七种动作，取题前注册

检验此前的属性选择与方向比较能否接到一个新的动作表，解决两个未取题的离散关系域。主实验比较逐步合法性、达成目标以及总动作数。附加实验在执行中途干预状态，比较重算后续计划与照搬未执行尾段。输入包含初始事实与目标条件，目标是任务规格。没有参考动作序列或训练问题。

## 来源

取 [Fast Downward benchmark collection](https://github.com/aibasel/downward-benchmarks/tree/e21d49c2cb61d147a46c5966f2581bf6fd422b9f) 的 [blocks](https://github.com/aibasel/downward-benchmarks/tree/e21d49c2cb61d147a46c5966f2581bf6fd422b9f/blocks) 与 [gripper](https://github.com/aibasel/downward-benchmarks/tree/e21d49c2cb61d147a46c5966f2581bf6fd422b9f/gripper)。这是一份非官方的国际规划竞赛题目汇编。来源仓库顶层目录未见明确许可文件，只引用清单和摘要，私有复算不复制题目、域文件及逐项动作到研究分支。执行器不访问其他系统。

在程序封存前查阅了两域的通用 domain.pddl、目录文件名、大小和 blob 标识及来源说明。未取 35 份积木或 20 份运输任务文件。私仓默认分支检索 blocksworld、gripper pddl、blocks.pddl、pddl-benchmarks、pddl-instances 未发现命中，仍可能存在改名版本或预训练接触。问题、域和算法本身都不是新创。这里只为这次程序建立取题前证据。

封存并回读后，按 [ip_sources.json](ip_sources.json) 中固定版本和路径取两域全部问题。只交给规划器域标识、对象列表、初始条件和目标。忽略文件名及题名。按词典序排列对象与文字事实。仅支持无类型、无量词、正原子合取的 STRIPS 问题。解析失败保留在原位置并判失败。所有候选和动作摘要一起提交再按原 PDDL 域的前提和效果评分。全流程不取其他解法、现成计划或测试答案。领域和文件开卷前已知，不是无先验黑盒迁移。

## 三张表及宿主

前两表沿用 [gSCAN](sg_protocol_zh.md) 的 selector 和 motor，第三张是 8×16 四位 planner。三表前四行保持相同的移位寻址。行号与列号从零开始。每个新地址由四个真假条件按高到低组成。

|表与行|输入|意义|
|---|---|---|
|selector 7|旧角色 0|合取。用于顶上无阻且尚未就位、目标支撑可用、抓手空闲且物体同室|
|motor 5|先前最佳优先级和新优先级|原有 0 到 3 的坐标序比较，新值更高才替换|
|planner 4|已持物、可用、有支撑物、已达标|积木动作。空手时可用指有候选，有支撑物指候选不在桌面。持物时可用指可放到最终支撑，有支撑物指最终支撑不是桌面|
|planner 5|能卸、能装、正持运、需去异室|双爪动作，先卸后装，再按需移动|
|planner 6|可选、可直接就位、非桌面、目的地是桌面|积木优先级，直接就位先于临时移除|
|planner 7|需要运输、物体在本室、可以装载、同目的地|球的优先级，本室同向先装，异室用于找货|

动作码 1 到 7 按序是 pick-up、put-down、stack、unstack、move、pick、drop。0 停止，8 拒绝。宿主解析事实，找出从桌面起已满足目标支撑关系的链，枚举无阻挡的积木和待运物体，绑定动作参数，更新离散世界。目标没有给出的支撑默认桌面。未就位的积木在目的支撑稳定且空闲时直接放好，否则允许把阻挡物先移到桌面。双爪版本选择空闲抓手并优先卸下已到达的球。按状态重复及步数上限停止。这里采用已知的领域策略，未训练语言理解、传感器、动力学或真实机器人控制。

## 独立判定与对照

[检查器](ip_verify.cjs)只用通用域描述解释动作，把参数代入原谓词，逐步查前提、删除负效果、加入正效果。最后重验全部目标，记录非法、重复、空动作和停机状态。它和规划器共享基础 S 表达式解析，不调用任何候选排序或内部世界更新函数。只有状态 done 且整条轨迹合法、最终目标全部满足才算成功。

- transfer 用三表执行，direct 在相同宿主中换成普通布尔条件和数值比较，两者动作必须逐项相同。
- simple 对积木先全部拆到桌面再重建，对运输只用一个抓手。idle 不做动作，故意报告未执行。noType 将旧合取槽退回只看第二条件的编号 3。noOrder 将电机比较整行换成齐平。另逐一禁用动作，把新表相应动作输出换成拒绝码。
- 两域各自全部问题均须成功且动作总数严格少于同样全部成功的 simple。主策略不许非法、无效动作或状态重复。direct 轨迹必须一致，idle、noOrder 各自须有失败。两域合起来须覆盖七个动词，在某域实际使用的动词逐一禁用后，该域成功数必须下降。另报 noType，未将它的独立收益作为主门槛。不得仅用这些干预宣称相对等价的手工算法有优势。
- 附加干预在原计划一半处，以检查器生成的状态寻找与原下一步不同且合法的动作。积木尝试放下、拾起或解除堆叠，运输尝试卸、装或移动。取首个合法非空动作。报告可干预数和两种后续方式实际恢复数。没找到替代动作的样本不计作恢复。
- 当运输题中两个抓手都空闲、所有 n 个球与机器人在起点、全部目标为运至同一异室时，每个球至少装卸各一次。至少有 ⌈n/2⌉ 趟去程，最后一次之前都须返回，总代价下界是 2n＋2⌈n/2⌉－1。只对满足这些条件的题报告达到下界的数量，不对其他问题声称全局最优。

## 合成验证及复算

四个积木枚举 73 种完整堆叠。5,329 个有序起终组合全部合法到达，最长 12 步，73 个起点已满足目标。132 个自制搬运问题全部通过，12 个单向运输例达到容量下界。五种错误轨迹均被拒。再取 73 个确定的积木组合及 10 个搬运例，69 个允许中途干预，照搬尾段 0 个通过，重新规划全部通过。依据预先公开的文件字节数用模拟任务检查整条打包、摘要与篡改拒绝流程。合成成功不替代原问题。

R 为本地固定版本的来源根目录，其中保留 blocks 和 gripper 目录。Q、M、P、B 为私有临时路径。使用 Node 22。

```sh
sha256sum -c ip_frozen.sha256
node ip_weights.cjs | cmp - ip_weights.json
node ip_check.cjs "$R/blocks/domain.pddl" "$R/gripper/domain.pddl" | cmp - ip_check.json
python3 -IB ip_hia.py
# Acquire named task files only after checking the method commitment.
node ip_stage.cjs prepare "$R" "$Q" "$M"
node ip_model.cjs "$Q" > "$P"
node ip_stage.cjs seal "$Q" "$M" "$P" > "$B"
# Verify the receipt before evaluating trajectories.
node ip_score.cjs "$R" "$P" "$B"
```

`ip_hia.payload("planner")` 取新表，另有 selector 和 motor。调用 `verify(planner=p,selector=s,motor=m)` 核对三表读回，预期 103 次 HIA 复合。Node 入口为 `ip_model.cjs` 的 `plan(task,s,m,p)`，其中 task 来自 `ip_input.cjs` 的 `project(raw)`。返回 status、actions 和各类调用次数 calls。该核验仍依赖宿主提取谓词和更新场景，原 VM 执行、实体同驻与逐题回放需独立记录。

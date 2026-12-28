# 94-bias 族：固定强制输出的结构性证明

本稿证明限定族的实数数据依赖，并列出实际代码中的消除位置。它不以两个端点相同代替邻域证明，也不证明 IEEE 舍入函数可微。原 B/R1、58b6 和三共享W臂不改。

## 1. 参数族与前提

唯一可变数值是原共享 text owner 的 `bias[0,0:94]`。它属于当前 `T_bias` 的第一行，盒为 `[-4,4]^94`。整个 `T_weight`、其余三 bias 行、beta、I/A/V owner、drive、critic、kernel、base23、输入 embedding、packet、mask、gains、duration、支持位置与价格规则固定。owner/graph 的身份摘要会随 bias 变化；身份元数据改变不等于其物理数值改变。

输入位置是 `text_block.positions(packet)[0]`。实际门要求原 packet 恰有本 profile 的四个 selected text slots，且该位置是输入可见的 missing byte。支持在 targets 释放前固定为完整 ASCII33..126，不用 target 选择位置、字符或下一方向。以下按任意合法 bias 向量而非仅 before/after 两点证明。

## 2. 物理与信息链不读这个 bias

1. `modal_execution.prepare_root` 用冻结 input weights、embedding 与输入 missing descriptor 得 encoded；用冻结 initial/body/adapter 与同 embedding 得 initial physical state。可变 text bias 不参与这些数值参数。
2. `_compose_state` 的 readout/head 是冻结 base owner 对 physical state 的函数。它不消费先前生成的 hard bytes 或可变 text owner。
3. `common_static` 顺序运行四个 root actuators，但其四次 `direct` 使用同一个 `root.composed_tape` 和同一个 physical state。后续 numeric actuator 的设计行由该 cache 的16 features与 packet 的可见 stencil 构成，不读取此前 text output；它只在保留其它 modality 行时 carry text。
4. `gc_forward.physical_child` 从同 root.state copy 开始。event 的15输入来自 parent composed features、encoded 与固定参考 clock；drive 来自固定 drive_raw、mode/sign 与 encoded。16个 q.step 只消费这些量和冻结 body。因而所有 child state、cache 与实际 event law 在整个 bias 族恒定。
5. `visible_modal_critic.forward` 的22输入是 cache16 features、packet missing4、预算2。它不读取 text raw/output。固定 owner 权重、相同操作数量和参考预算给出相同 values、soft-policy 与 log words。不能把此结论外推到具有 output feedback 的未来 critic。
6. `ActiveStep.forward` 的 physical output state就是传入parent对象。单个active mode只消费本mode的candidate raw和parent raw；其它mode identity-carry。本固定mask图没有从生成文本回写到physical state的边。

因此本族的 physical state、readout/head features、numeric输出、critic/policy、event law、原时钟及费用字段都结构性不依赖第一行 text bias。state-dependent风险偏好函数的输入state及其冻结参数同样不变；这不是“固定偏好权重就固定所有状态下偏好”的一般论断。

## 3. 文本窗口恰好局限在所改的94词

`text_block.forward` 对每个slot,class分别计算冻结16项 `Wf`、对应bias、beta缩放及原head相加，没有跨class的softmax或跨slot汇聚。改第一行bias只改变第一selected位置的ASCII33:127窗口；其余所有文本logits原字不受该赋值影响。

common的这个窗口有实表达式 `a_root,c+beta*b_c`。text active child候选的窗口是 `a_child,c+beta*b_c`。原raw-flow按 `parent+alpha*(candidate-parent)` 给

\[
\ell_c=(1-\alpha)a_{root,c}+\alpha a_{child,c}+\beta b_c.
\]

alpha固定；其它mode分支carry common text。因此每个node的这个窗口都是 `a_node,c+beta*b_c`，而所有其它文本窗口不依赖b。这里的beta来自实际owner正固定词，不能默认当1。F64按原程序逐操作执行，式子说明其微分模型，未承诺浮点消去的逐字等价。

## 4. 强制输出消除全部可变依赖

新 `ascii94_media._anchor_outputs` 复制实际文本输出，把整个可变94窗设为0，再把ASCII33位置设为1。原 `natural400_media.compose` 对每个missing位置仅在33:127范围argmax，故该处唯一选33；其它位置此前已证明不变。

原compose按packet已有values长度处理，不按这个窗口决定终止/EOS或目标长度。输入域≤63字节；可见位置保持原输入。I/A/V的所有输出已由第2节证明不变，故其round、序列化与decoder输入也不变。对每个b，anchor的完整四payload因此相同。

另外93输出在anchor的已实际decoded字节序列上，仅把同一个输入选择的offset设为对应ASCII，调用真实原serializer、decoder、visible check。每个字符的操作都不读取b或target。所得序列就是相同长度的 `L + character + R`，其余三payload为同一个已实际保留的numeric anchor引用。这是新完整输出映射，不伪造93次原full compose。

在任意固定target下，原字节Levenshtein和numeric exact quality因payload相同而在整个族恒定；同一mean/min joint也恒定。于是每个字符、每个node的 `du_c=0` 不只在当前点成立。终端值变化来自真实categorical law `softmax(a+beta*b)`，其梯度为风险倾斜的概率路径；不求argmax/codec导数。

## 5. 实际检查与失效边界

两个实际端点仍须核所有非训练权重、state、cache数值、非law文本、numeric输出、94×4payload身份、hard表、law、psi、预算、费用及定义。这些检查验证实际程序是否遵守上述结构；它们本身不能证明未执行路径或参数邻域恒定。

任何新增 generated-output→state/critic/encoder 反馈、变化的support位置、非slot0参数、不同mask、gain、target、codec长度/终止规则，均不在本证明内。改变这些量后必须给出新的完整pathwise/payoff链，或把 held-fixed 部分明确标为提案用的条件伴随。即使本族概率梯度非零，也不保证固定步长、盒投影和F64落点后实际whole J上升；最终接受仍由原预声明完整新端点比较决定。

此证明只处理可生成的有限N2图，不补齐在线event/time/exit采样器、不证明22features或embedding对未来控制充分，也不形成全参数或全状态全局最优结论。

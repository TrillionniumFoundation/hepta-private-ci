# 固定解析文本替换：独立数学与指标接线审阅

## 结论与范围

对 `runtime_hia_direct_text_pipeline_v1/source` 的所列数学路径，未发现确定源码阻断。本结论是有明确前提的源码审阅，不是本次真实 forward、codec、计费结果或 HIA 资格通过。完整执行器、durable graph、正常进程及归档边界由 repo_audit 的独立执行/保全审阅覆盖；本稿不替代那份审阅。原冻结文件未改，未导入任何候选，未调用模型、量化、codec、目标、H 或 Git。

本片只涉及已曝光的 P18_08/P31_06，固定 Direct static15。它是从原独立 Direct-after 起点进行一次保存解析文本参数的实际管线验证，不是另一轮梯度训练、16-menu 搜索、动态 recursive NDU 或七视频前瞻结果。

## 1. 仅替换 T_weight/T_bias 与 I/A/V 不变

`fixed_checkpoint.restore_candidate` 先恢复原 Direct-after 全11块并验证原 actuator/critic identity；然后只从固定两份 f64le 原件替换 T_weight(4,94,16) 和 T_bias(4,94)。`freeze_words/require_frozen` 覆盖原23块、kernel weight/bias、其余九个新块、beta 和 actuator source 字段。新的 text/actuator owner 合法重新绑定；critic 的权重与 bias 词不变，critic identity 因 actuator identity 而变化。后者不是新增训练，也没有 critic forward。

“参数分块不重叠”单独不足以证明输出不变。这里成立的具体图依赖如下：

1. `execution.prepare_root` 的 input、initial、readout、head 使用同一 base、embedding、packet 和原 source 字段，不读取 T_weight/T_bias；旧根 composed 数值因此不因本次替换而改变。
2. `execution.common_static` 固定按 T/I/A/V 顺序调用四个 Direct actuator，但各次使用同一个 root composed tape，不把已改文本输出重新送回 input、物理场或 head。
3. `modal_actuators.forward` 的 numeric 分支只读取其模态的 weight/bias、共同 beta、root features/raw head、同一 packet 的 visible stencil。previous 输出只用于 carry；numeric 计算不读取 previous 的文本内容。
4. 每个 actuator 仅替换本模态缺失位置，其他模态逐字 carry；`validate_return` 检查所有非选中位置。故三个 numeric 模态的连续输出在相同确定性源/环境/输入下保持原表达式与运算顺序，文本改动只改变文本分支以及涉及完整输出的 identity。
5. `_fixed_frame` 取四个真实 steps 的对应模态行，生成的全15历史与 `common['frame']` 一致，并显式验证 output identity 相等。没有另跑 head 或用目标替换输出。

这里给出的是依赖图条件证明。实际二进制相等仍由 `fixed_inputs.compare_reference` 的六份新 I/A/V payload size/SHA 门及后续原件审计确认，不将源码推导写成未运行的实际结果。完整 old23/kernel/source/packet 同一性是必要条件；换 backend、改变初值或把文本送回后继网络后，本证明不自动成立。

## 2. 752 个保存 logits 的逐词比较

`compare_reference` 对两个 row 的每个四位置、94类逐一提取 `text_tape.text_output[offset,33:127]` 的 little-endian F64 八字节，和原 reference 返回 JSON 数字经 `struct.pack('<d',x)` 恢复的八字节比较，共752项。比较不是只看赢家或误差容差。每项保留 actual/reference hex 与相等标志。

比较前同时绑定 packet、composed identity、state identity、完整16 feature词、原四个 selected head窗口、beta词、位置，以及原 after actuator identity。新候选参数原件另由 `restore_candidate` 的完整 byte/shape/box 门绑定；reference 正常返回/成员身份由 `fixed_inputs` 原件准入关联。因此不能把另一组 feature/head 或另一候选的94个结果混作本图 reference。

文本原函数 `text_block.forward` 的顺序为16次 scalar F64乘法、15次逐项加、一次bias加、beta乘、原head加；不是BLAS/FMA等价假定。first maximum 以严格 `>` 更新，与原 ASCII 范围的 `np.argmax` 破平局规则一致。原 reference 采用同一运算次序；本次真实执行仍须实际满足所有752词相等。

输入 reference 是已经保存并钉住的有限 F64 JSON 返回，原产生链使用可回转的完整 JSON 浮点文本；本稿没有读数值数组来重新计算这些输出。对任意来历不明、截断或自定义十进制 JSON，此处不存在无条件的“原F64恢复”保证。

八个 selected ASCII 与冻结标签相符是一个本次成功门。代码没有据此代替整段文本 Levenshtein、四模态 joint 或含费CE；`execution_pass_does_not_require_or_claim_reward_gain` 和 `eight_character_match_not_assumed_whole_text_or_joint_reward_gain` 正确限制了最终报告。

## 3. 原完整 codec 与目标使用顺序

`execution.emit` 调用原 `media.compose`。compose 从 packet 原 visible 值出发：文本只在 missing 字节取 ASCII33..126 first argmax；I/V 用原127.5映射舍入；A用原32767映射舍入。随后调用原 `memory.serialize_integers`，再 decode、visible check。四模态是独立的序列化路径；文本参数不参与 I/A/V codec。

`fixed_static15.generate` 两行各输出四份真实 payload，之后以已经返回的 decoded text 调 `text.verify_emitted`，不新增一次文本 decode。全8 payload 封存/读回后才调用新的 fixed-static15 target reuse 入口。这里是已曝光 development export 的再次使用门，不是项目首次目标释放，也不是盲测。source/data 已含旧标签与旧结果，协议已如实说明。

`fixed_static15.score` 再调用原 `media.exact_reward`。它重新 decode 原 payload、核可见位置与原 corruption contract，然后调用原质量函数。硬文本质量是整段字节 Levenshtein；数值质量是全长度整数码平方差；joint 为 `sum(q)/8 + min(q)/2`，是 exact Fraction。该路径保持原有语义，没有用 SmoothTerminal 替代硬评分。

本审阅只读上述函数源码，没有读取新的 target export body，也未运行任何 codec。真实执行是否跨越完整seal须由本次实际证据及执行同行审阅确认。

## 4. SmoothTerminal 和费用的位置

`fixed_targets` 钉住原 joint export、原 terminal source、两个 target binding、固定四文本标签/位置和三个数值 missing/target codes；`SmoothTerminal.identity` 与原定义必须相等，不重新 DP 对齐。`fixed_smooth.forward` 只替换原 `direct_live.call` 的记录边界，原 forward 的函数、参数、数值返回不变，并在 finally 恢复。

原 SmoothTerminal 的文本 q 是四个冻结标签的 softmax 概率平均；数值 q 是未舍入连续输出上的平方差延拓；joint 使用 tau=1/32 的归一 soft minimum 与均值平均。它与硬字节 Levenshtein、整数码舍入和硬 min 不同。provider 会附带原 output-gradient 返回，但本 profile 不执行 pullback、参数更新或 hard-codec 导数。

令 P=1/2000，e 为原 `9*core.PRICE` 的保存F64乘法词对应 Fraction，C_i=1/1024+visible_i/2^24+原extra-root词。固定 mask15 原静态费用是

`fee_i = 6P + e + C_i + 4P = 10P + e + C_i`。

硬路径先算 exact `joint_i-fee_i` 再转F64；smooth路径先把 provider 的保存F64 value转Fraction后减同一 `fee_i`，再转F64。两条路径各自调用原 ETA=4 `_context`。没有把不同 row 的费用先平均后移出CE，也没有多扣 dynamic entry、current Refine 或 critic。固定静态生成没有运行那些控制分支；不收费并非漏项。

原 `_context` 使用保存F64 `-np.log(2)` raw log-mass，并非严格实数规范化1/2的区间求值。因此报告的 context value 是原普通F64路径，不能写成经证明的实数 CE enclosure。本 profile 明确如此；原F64词与名义P也没有混同。

原四模态价仍是已声明的 normative price，不是硬件时间标定。两次完整 input/head、六次数值 actuator 和所有保全的真实工作不能由这个静态任务费用反推出耗时。原费用 helper 返回16个静态费用项不意味着做了16个输出搜索，本profile只消费mask15。

## 5. 接受条件与未覆盖事项

所读范围没有要求更改冻结源的确定数学/指标阻断。可继续根的源码准入，但实际可接受结果必须同时具有：正确的原 after/候选字节来源、完整root/input同一性、752词相等、六份IAV payload相等、原target/terminal定义、每行原fee位置、真实全部输出/评分返回。未满足时保留失败，不将本稿的条件论证替代实际检查。

本稿不宣称 pipeline 已运行成功、文本或joint必增、full recursive NDU已改进、Q13已在模型中运行、HIA已通过、七视频有效、额外训练完成，亦不作执行资源/归档资格的重复批准。

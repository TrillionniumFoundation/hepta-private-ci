# natural400_terminal.py 接口交接（源码候选，未运行）

## 调用顺序

1. 使用 core packet 8c55deb539ea03f050dcafb741b091111d8314a1 的 forward；目标不进入 owner/input/packet/kernel。
2. actual：core.emit_all(tree) 的完整返回必须保全。之后 score_tree(tree, emissions, targets) 只消费这些实际 payload 并评分；C0 仍取 gross_quality_f64，由独立 objective 完成固定递归，完整精确 Fraction 仍在 exact_hard_scores。
3. 外部CE：每叶完整累计 fee 在 scores[path][row]["fees"]["external_total_fee"]；singleton_target_external_moments 只是该叶的 exp[-4(G-c)]，尚未乘物理路径概率/上下文prior。多目标时先对同一份真实生成调用 score_leaf，再 conditional_actual(scores, probabilities)，保留四模态联合 target、次序与完整概率。不要改用四个边缘独立目标。
4. proposal：对 node.head_tape.outputs 的第row行构造 means=tuple(output[row] for output in ...)。epsilon形状仅为(text_missing_count,94)、image_missing_count、audio_missing_count、video_missing_count；文本只覆盖33:127。sigmas是四个事先冻结的正float，不在本片给默认值。
5. make_proposal_pair返回完整mean/noise/未clip与clip后两个sign。先保全；compose_proposal(packet,pair,+1)独立返回并保全，再-1；每个实际返回后才进入 score_leaf。不得用一次“生成两sign”的包装把第一返回藏在第二次失败后。
6. proposal_output_bars(packet,pair,plus_scores,minus_scores,probabilities)返回quality与moment两套完整head输出bar。singleton使用tuple(score,)与tuple(Fraction(1),)。将对应每row堆成N批，供head.pullback或core generic proposal_pullback。同一个量只能reverse一次；numeric tanh斜率由原heads承担。
7. C0 proposal用pair_gross_quality_mean_exact和quality bars，并由objective提供C0 credit/actor/kernel/preference-state等全部项。外部moment用moment bars及物理P的score项；外部CE的 -1/(4Z) 在完整root moment形成后应用，不在每叶单独归一。
8. 实际接受必须重新无噪声emit和评分；score_tree拒绝带proposal_identity的返回。hash/marker用于诚实调用的字节绑定和误配检查，不是防任意伪造Python对象的安全保证。

## 费用与记账

fee只返回累计路径数：static15；dynamic16/34/52；price1/2000，setup1/1024，visible copied samples/2^24。copy_actual独立付setup+STOP1/256+observed payload bytes/2^24。累计路径费不能被每层C0重复扣。core的INIT7/EMIT9/REFINE18及setup/copy各自进入固定递归的时点由objective确定；它必须另核每一路费用总和。

每个输入每sign会实际生成4份payload，重新decode、评分也有实际成本；尚无资源执行器或冻结样本数。其费用不由path tariff冒充。scope不含新的RNG/均值方差评估/自然数据/训练。

## 原件接口

retention_view(value)供支持typed arrays的snapshot调用：Fraction保存完整十进制分子/分母，bytes保存完整hex/长度/hash，tuple-path mapping保留有序键值。ndarray不变成JSON列表，原dtype/shape/字由snapshot保存。不可把返回直接塞进只收JSON primitive的Store.event。调用者还须记录每个真实调用的attempted/returned/retained/failed和实际limits。

core.emit_all目前以一个函数返回全树；如果要保留中途compose失败前已经完成的单次返回，执行器必须在media.compose边界逐次包装并即时持久化，不能仅在emit_all成功后截整图。terminal不声称已经实现这一执行器。

## 当前未完成

只有源码与数学/ABI说明；0 AST/import/RNG/codec/模型/数值执行。新qualification、sigma/K/seed、优化器菜单、C0 objective、actor/kernel评分链、实际保存门都待root整合并发布。旧25头资格与28接口资格不被改写，也不声称它们已验证此新目标。

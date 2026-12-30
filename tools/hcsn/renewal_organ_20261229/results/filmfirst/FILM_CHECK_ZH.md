# MetaQA 独立核分和预注册判据

## 四臂结果

冻结程序对应 Git 提交 3d42b5104ba00c8610f84c617d2dae25572c2fa2，预测摘要提交 ba37d879335331ed1b6616230618a167529e628e。四份输入和原排序逐字节复核，所有 78,186 行计入。以下分母包含空答。集合正确要求提交项与原始去重标签集合完全相等。首项命中只看提交次序首项。宏 F1 是逐行集合 F1 均值，微 F1 先合并分子分母。四组输入摘要、预测端声明的实现摘要见 meta_seals.json。摘要约束无法独立证明预测器执行过程。

| 方案 | 集合正确 | 空答 | 非空错误 | 首项命中 | 宏 F1 | 微 F1 |
|---|---:|---:|---:|---:|---:|---:|
| pulse | 73,374 | 203 | 4,609 | 74,384 | 0.951064 | 0.958064 |
| exact | 46,110 | 31,427 | 649 | 46,422 | 0.595080 | 0.761632 |
| bag | 73,234 | 359 | 4,593 | 74,166 | 0.950448 | 0.950272 |
| reset | 8,340 | 6 | 69,840 | 10,496 | 0.119959 | 0.062949 |

**主判据未通过。** Vanilla 一至三跳 pulse 与 exact 的预测集合逐行相同，正确数为 9,404、14,871、14,274。NTM 上 pulse 相对 exact 新增 27,264 条正确且未丢失原正确项，相对 reset 新增 30,728 条且损失 73 条。两个对照在各跳的两项主指标均低于 pulse。与 bag 对比时，NTM 二跳两项均落后。下表的新增和损失分别为由 bag 错转 pulse 对及由 bag 对转 pulse 错，逐行配对后独立计数。

| NTM | 行数 | pulse 正确 | bag 正确 | 新增 | 损失 | pulse 宏 F1 | bag 宏 F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 一跳 | 9,947 | 9,067 | 8,860 | 356 | 149 | 0.945888 | 0.925303 |
| 二跳 | 14,872 | 13,211 | 13,467 | 716 | 972 | 0.896467 | 0.918421 |
| 三跳 | 14,274 | 12,547 | 12,377 | 933 | 763 | 0.891152 | 0.880307 |

全体相对 bag 有 5,063 条预测集合发生变化，其中新增正确 2,024 条，损失 1,884 条，净增 140 条。NTM 的 5,044 条变化中，新增 2,005、损失 1,884。另 19 条净增来自 Vanilla。全体净增约 0.179 个百分点。两种措辞同位标签集合一致的有 39,093 对，pulse 预测一致的有 35,333 对。两者均正确 34,824 对，仅 Vanilla 对 3,725 对，仅 NTM 对 1 对，均不对 543 对。不能将两种措辞当成独立试验，不能据此证明开放域推理、生成、语音或普遍自我改进。

## 复核办法

本包只含代码、规则收据及汇总。原问题、答案、逐行预测、顺序种子和对照映射保留在评分端。执行端须持同一份私有排序和封存文件才能逐字复算。本包不提供重建旧排序所需的密钥性材料。另建种子需重新建立承诺、重新生成输入及预测，不能复用本次摘要。

- meta_score.py 以原评分程序读取每组提交。验证全部预测记录总数、完整字节摘要、无重复项、模板投影程序、私有顺序承诺、混排输入字节及每行问题。具体计数含配对标签和回答一致性，见 meta_pulse.json 等。
- film_compare.py 独立解析原文本及提交，复用原排列函数与分母常量。先核全部预测摘要，评分时再核一遍流。用有理数累加宏 F1 并进行严格大小比较，复核冻结评分器 12 组的所有整数与末端 F1，浮点差容限 1e−11。新正确与旧正确损失的差须与集合正确数之差一致。比较见 film_initial.json。合成核验覆盖重复项、空未见组、无净增、纠错和损失相抵。
- SOURCE 指向原数据根，OWNER 含本次私有 ordering.bin、receipt.json、projection_inputs.json。PROJECTION 为问题及 Vanilla 模板投影根。INITIAL 含 pulse、exact、bag、reset 四份同名 JSONL。首轮使用本包封存的 meta_seals.json，输出须与 film_initial.json 一致。

```sh
python3 -I -B meta_score.py --synthetic-only
python3 -I -B film_compare.py --synthetic-only
python3 -I -B meta_score.py --score-sealed "$SOURCE" "$OWNER" "$PROJECTION/blind_questions.jsonl" "$INITIAL/pulse.jsonl" "$PULSE_SHA" "$PROGRAM_SHA"
python3 -I -B film_compare.py "$SOURCE" "$OWNER" "$PROJECTION" meta_seals.json "$INITIAL"
```

## 预设四代评价

作者说明中两个文本版本对应并保留主体，训练投影仍逐对作原字节检查，丢弃第一个制表符后的所有内容后再解码，遮蔽主体为 []。329,282 对通过，主体不符和结构异常均为零，共 3,795 种组合，保留 325,487 次额外出现。顺序另取独立承诺。无答案平行样本给出了措辞映射，且原型继承手工指定路径，故不能称零样例。template_pairs.py 与同目录 plan.json、training_only_pins.json 一起运行。receipt.json 是本次训练对收据，勿与 OWNER 内的同名私有收据混用。

后续 SEAL 提供 program 字符串和 sha 对象，后者的键为 pulse、g1、g2、g3、g4、fine，各值为对应 JSONL 的完整 SHA256。EXTRA 只放五份新预测。PAIRS 是训练无答案模板对投影文件。旧题型覆盖直接比较 Vanilla 521 个原模板逐字相同。NTM 未见按 film_roles.py 的 Git blob 35a04f9ecd4a8b1e00805ec40eaea01d03dffb1e 中 tokenize 的小写词序定义，在全部 329,282 个训练 NTM 模板中检查，先遮蔽主体。每代均与初始及上一代比较。保持逐跳严禁丢掉任一原正确 Vanilla 项。迁移要求最终各跳 NTM 集合正确数和宏 F1 均严格优于 pulse，另要求三组未见部分均非空且两项均优于 fine。持续升级要求每次代际转换 NTM 各跳均无旧正确损失、合并净增至少一条。三个门独立记录。此段定义判据，未包含新预测和成绩。

```sh
python3 -I -B template_pairs.py "$SOURCE" "$PAIR_SEED" "$FRESH_PAIRS"
python3 -I -B film_compare.py "$SOURCE" "$OWNER" "$PROJECTION" "$SEAL" "$INITIAL" "$EXTRA" "$PAIRS"
```

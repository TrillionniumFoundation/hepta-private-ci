# 有限步验收的最小接线

## 现有模块如何复用

此包不挂接运行consumer，不修改425或其输入选择v2，不指定新训练步数/阈值。未来若冻结一次参数提案，可使用既有接口：

1. walsh_tree_parameters.from_owner/admit/make_owner：完整20块、826119词；每次新owner独立seal。参数盒不能代替整个图的准入。
2. 固定原input、packets、kernel与连续扩展；natural400_walsh_core.forward重算候选完整21节点。初值、state和head改变时不能直接重用原树。
3. native_walsh_entry接原native worker与完整objective；所有20个scalar C0记录仍按其真实raw weights/increments/covariance。当前数学小函数可以读取其真实输入词，不调用第二个C0。
4. 若只产生提案，可用完整cotangents和natural400_walsh_adjoint：全部边汇总root carry后一次initial pullback，一次input桥，加直接embedding/missing一次。基础encoder冻结；missing不作为参数。
5. walsh_tree_math.fee_check复用独立费用检查：从values[()]开始扣base/setup/copy及extra，而不是给context_values反加fee。固定M诊断仍不认证候选硬CE。
6. 完成返回及原异常先保留，再提取recursive_ndu实际F64词，调用compare_saved_returns。实际输入/来源认证仍由现有Store、owner/tree/Objective seals、source与outer成功门承担。

## 新小函数的精确输入

finite_step_checks.py只使用标准库Fraction和整数binary64解码；没有浮点加减、exp/log、文件读取、模型、求解器、候选循环或自动采用。

- compare_saved_returns(old_word,candidate_word,margin_word)：三个16位小写大端F64十六进制字符串；拒绝NaN/Inf。把已完成返回解释为精确有理数。要求事前margin≥0；严格difference>margin。Signed zero在input_words中保持原字，数学值为0。
- local_c0_box_certificate(words)：精确九字段 weight_minus/weight_plus/increment_minus/increment_plus/rho/kappa/a/lower/upper。每个值都是实际F64大端字。认证的是这些输入字定义的实数一维C0在完整共同盒上的充分单调门，不认证原浮点求解、整个树或来源真实性。原worker成功、原盒和branch条件仍须单独核实。
- compare_valid_enclosures：输入区间端点和margin均为(numerator,denominator)整数对，要求denominator>0。若外部已证明区间真实有效，输出才可作为全图改善的标量结论；本函数不生成或验证外包。
- hard_ce_constraint_if_enclosed：同样仅比较独立有效的候选硬CE下界与固定基线上界。传入研究固定M诊断不满足该合同。字典标签不是不可伪造的来源认证。

每个输入及返回整数限制65536 bit，超出即拒绝；没有对任意超大有理数保证及时完成。这里只有固定数量标量操作，无数组求解或新数据资格。此新文件尚未AST/import/运行；不写“测试通过”。

## 完整费用与验收输出

建议未来调用方返回三个分开的状态，而不是一个含糊的passed：
- execution_complete：实际完整执行/原件/封口成功。
- research_saved_return_improved：同合同净NDU返回词超过事前margin。
- deployment_candidate_accepted：只有另一个已冻结的实际硬输出、独立CE与真实费用合同才能给出。

当前profile即使前两项成立，第三项仍不成立。研究部署成本未标定，evaluate_actual/work拒绝仍保留。数学区间门重叠或局部充分门失败是“未证”，不证明不可行。

未来试步数、科学资源和失败保全必须先冻结；本包不规定或启动它们。现有五树仅为方向资格，不能事后改作调参菜单。

## 时序与保留

v1首跑在输入恢复失败，0树/0C0/0编译；v2仅改为原成功NPZ的fwd_002训练基点。该修复不改变本稿使用的递归、初值、反传或费用算术。此理论包存于独立文件，不修改源清单、原失败、输入NPZ、任何Git ref或生产权限。

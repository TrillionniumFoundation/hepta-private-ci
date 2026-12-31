# 作者追加静态合同复核

本文件是作者自查，不冒称第三方同行意见；root的独立全文审阅见原ROOT_REVIEW_V1.json。绑定freeze2576e081b400abad3069fb8e8eddf400aa8d26fcf8c88fd7726b705b289fbf66，八份冻结成员未改。本自查未执行控制、模型、求解器或NPZ解析器。

**EOS：** 原greedy_core 64–80行只以实际argmax append，遇EOS或耗尽K停止。新input_plan固定K=3、EOS=0、此前无EOS；free_chain从prompt逐步用重新求出的token构建真实prefix，核input_ids/call_id/step/长度，禁止EOS后继续，穷尽每阶段调用。候选三步逐token等于含EOS目标；教师路径没有代替自由路径。

**Ties：** 原NumPy argmax取最低索引。新scan只在严格更大时换索引，有限F32符号/幅值序与实数相同。+0/-0数值同序，位模式变化另计；NaN/Inf拒绝。完整扫描前后全词表，直接比较argmax，没有由小差值推断排序保持。

**KL：** before为父、after为候选，整数差after−before与KL(parent||candidate)方向相符。全量核未编辑位模式后才使用三个差与零；通用“没有零差”情形也求真实极值。Fraction聚合明确denominator=1，没有二次除以2^149。近似浮点KL不作门；32前缀界不扩成序列分布界。

**身份：** 原greedy_io的SHA是C-order tobytes。新解析强制little-endian、C-order、F32/int64、shape/bytes/raw SHA和唯一完整名单；NPZ文件→数组→逐行SHA→call_ids→112连续ID→224事件完整绑定。补丁必须是[0,2502,4797]三行，各128项。外层是21工件加归档清单，共22成员。

四项未发现改变本次有限结论的静态遗漏。完整head payload缺席仍保留为限制；全字段恢复只据原hash与冻结source。静态自查与root唯一实际核验是不同证据，不记为第二次资格。读取在返回前若失败，只保留attempted/异常，未知部分物理字节不补零。

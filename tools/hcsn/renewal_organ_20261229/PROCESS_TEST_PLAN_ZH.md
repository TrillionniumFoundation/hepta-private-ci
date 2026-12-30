# ProPara 独立测试预提交

在读入[独立投影](results/propara/propara_test_identity.json)前固定[程序](process_test.py)、[输入和程序明细](results/process_test_plan.json)与[去标签训练侧试跑](results/process_test_smoke.json)。测试输入为 21798 字节，含 50 段、339 句、214 个实体、1483 个句后格、含初态 1697 个状态。按[双路协议](results/propara/PROPARA_PLAN_ZH.md)取样。先提交本方案，再生成全部输出，单独提交预测摘要，之后评分。已参考训练材料、人工例句和开发失败。公开材料上的程序隔离不能保证既有知识从未涉及题目。

## 版本和控制

42 个版本同时报告。明细固定 32 个文件、66 组比较、7 个三元诊断。保留[开发时](PROCESS_PLAN_ZH.md)的 17 个旧版本。

- bare 是因果单头提议，guarded 是[双门](PROCESS_ONLINE_ZH.md)选择，context 可见整段。directguard 直接对三点换分。
- local、memory、linked、swap，bounded、own、swapped、shift，window、owner、shuffle、delayed 对应[跨实体提议](results/processplace/PROCESS_PLACE_ZH.md)。最后四个定位窗口为当前和前一句，仍可依赖整段。shuffle 是循环错位，delayed 是时点错位。
- initial 与 live 分别为[存在与地点门的初稿及修订版](PROCESS_LIVE_ZH.md)。directlive 只把两项新数值读出换成整数点积。fixed 沿用旧门存在性，isolated 不接外部地点，alternate 只接本实体，relayed 使用错位主体，lax 允许已有地点提议直接报告。
- causal_live 关闭整段提议、回填和未来特征。所有版本事先知道参与者。bare、guarded、online、causal 和 causal_live 从第一句开始，在每个句尾重新计算此前所有答案，必须与整段运行的相同前缀完全一致。主机负责词法、保存和控制，HIA 执行基础事件，五拍缩减核给出整数读出。不把盲测计为 42 路完整张量运行。
- 启动时重建自检和提议，训练计数只供四个统计对照。提议、位图、四项新权重及所有源码必须与明细一致。预测程序不得读评分端文件。

## 预定判定

主指标为严格句后格 post，辅助为具体位置 named_location 和变化事件 changed_event。严格提高指本面板计数。无损要求逐格原正确变错为零。双侧符号检验按段进行，未经多重性校正，仅说明分布。禁止按最高分事后选择。

1. 旧版单列。policy 对 seed、short、selfedit、retrieval、blend 的主指标都提高，对 seed 两辅项提高，另验对 seed 无损。selfedit 对 seed、greedy 的主指标提高，对 seed 两辅项提高且无损。online 对 short、causal 都提高。已知 online 与 short 恒等，故该旧在线要求必失败。
2. 局部提案要求 guarded 对 online、bare、causal 主指标都提高，对 online 两辅项提高并无损。另看 context 对 policy 与 selfedit。
3. 新的整段主候选 live 必须超过 initial、policy、short、selfedit、retrieval、blend，对 policy 两辅项提高。保持性另要求对 policy、seed 均无损。在线主候选 causal_live 要求同时超过 guarded、short、causal，且对 short 无损。净增和保持分别报告。
4. 跨主体附加值要求 window 同时超过 owner、shuffle、delayed、local，且具体位置相对 owner 提高，终态和整轨不降。live 同时超过 isolated、alternate、relayed，且对 isolated 整轨和终态不降。两路计分和主归因完成后再用[分组](results/processplace/propara_prior_cross.py)核实上一格已有地点的转移。
5. host 与 policy、muted 和 online 分别与 short、directguard 与 guarded、directlive 与 live 均须逐文件相同。所有前缀、双评分和归因合计核验成功。新方案联合门需第 2 至第 5 项全通过。即便通过也缺跨领域和外部宿主验收。

## 重放

在干净副本将明细 deps 内每个 file 复制为键所示平铺文件名，核验 SHA256。按既有协议生成冻结计数表和投影，使用全新输出目录。

~~~sh
python3 -I -B process_test.py "$BLIND" "$COUNTS" "$PREDICTIONS" > "$SUMMARY"
~~~

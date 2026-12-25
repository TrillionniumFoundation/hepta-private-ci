# Root 静审：保留 dual 的全 secondary eta 转换

已完整阅读原 SOURCE 29,615 B 及 PROOF，并核对补入10输入前后身份复核的 v2 diff。获准源码为30,396 B，SHA256 `1284a5422e081d6ee76ca18f571241316f1ee30bbdc5fac3f6e0947d8c13be27`；协议22,999 B，SHA256 `b261c46af7d9a7d56ad086e03aa486d5917b361b2c07f09af911b4a09cc2ce5d`。该文件是执行前审查，不是运行结果。

数学检查通过：只改变secondary risk/gain的hinge与RHS，c=20wR+5wG、k=wR+wG/4符号正确；x乘正rho、z乘负g；free tau保留精确1。原dual自身RHS先由401+39行重构，全1469列原资格通过后才转换，不用min后的展示上界替代dual目标。对每点负列加同一非负mass权重，增量RHS为8r，全部1468非负列再次核验。

区间中x最坏取hi、z最坏取lo、RHS最坏取lo，固定三个闭区间覆盖全部192格点，并保留平坦或端点情况。点上界不裁负；只有完整输入与195项逐列检查均通过，才结合既有primary全eta筛选形成max(0,max upper)全问题上界。基线根SUBMIT_0给出实际0下界；正的微小上界仍保留，不宣称精确最优为0。

v2修复通过：input_mutation_not_performed不代替事后身份；完成前从磁盘再读全部10输入，任何pin不符都保留失败并禁止形成全eta完成结果。没有VaR cut、新LP/DP/PMF/策略、模型、RNG或生产采用。

允许范围为冻结单次纯stdlib/Fraction执行，单CPU、512MiB AS、60/65秒CPU、90秒alarm及协议输出限额。需独立methodology静审同一v2无阻断后启动；若耗尽预算或任一检查失败，保留partial与原操作身份，不自动扩大资源或重跑。

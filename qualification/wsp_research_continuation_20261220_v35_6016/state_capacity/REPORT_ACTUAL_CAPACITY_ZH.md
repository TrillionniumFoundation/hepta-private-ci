# 固定对偶状态错误容量：一次实际结果

## 结论

原2271个历史已曝光状态完整保留。原保存lambda在45个状态上具有正支持，其余2226个仍在总体分母。使用每状态上下行共享logit的耦合容量、精确有理数排序和前缀检查，四个冻结视图都得到 **k_min=1**：

| 必要外域 | 参数域 | 错误数必要下界 |
|---|---|---:|
| C：理想零margin first-legal | 原R4且eta=.5 | 1 |
| C：同上 | 删除R4、仅eta=.5 | 1 |
| N：指定native B49+保存Q0..3 | 原R4且eta=.5 | 1 |
| N：同上 | 删除R4、仅eta=.5 | 1 |

四次首次越阈值均发生在精确容量降序的首项，状态身份2263；前一空前缀严格低于阈值，首项严格高于阈值，没有相等。所有正支持及容量0的正支持均保留，未挑选更有利子集。

这个结果没有加强为“至少2行错误”。首项容量足够覆盖对偶缺口，不能推出2263在任意参数下必错、只牺牲2263即可修复其余状态、存在只错1行的参数或某个候选的精确错误数。它是这一个固定lambda与盒容量上界的必要下界，不是可达到的最优值。

## 数学与执行范围

同原4640行对偶身份，保留硬盒行对原g的贡献。没有重新解码lambda、求和原g/A^Tlambda、计算H或norm。原prefix已验证r_s=2^-25||h_s||1；本次用该r恢复L1并计算固定logit盒区间。C/N均使用此前已审必要外域，去掉旧储存reserve及正MU；N只使用已保存K。

两端点凸函数容量共9084次，4542个max。原R4阈值g−rho2/2与去R4阈值g−81/8共四视图复用两套容量。N的输出a+bK为精确编码，所有比较、排序和阈值仍使用完整Fraction。

N结论限已资格native B49链、固定保存Q0..3与原H；actual_FP_exclusion_admitted和NumPy_Actor_exclusion_admitted均保持false。没有新NumPy exp界、原Actor泛化、OOS、NDU或生产部署资格。错误数不能直接换成root价值或占用概率。

## 实际终态和成本

唯一命令严格沿READY/protocol 946695da3bebb8ecf311b120ea1fa82cbbe141b0e57d453b6263c5221f44ca83。真实工具9a5885启动session80943，47cd9c收回exit0；child已停止，未超时、denied events=0，输入与源前后逐字未变。

- worker CPU：0.650073979秒；wall：0.660539806005545秒。
- child合计CPU：0.762332秒。
- supervisor实际wall：0.8300796209950931秒；父自身CPU字段0.369615892秒。
- maxRSS：17028KiB。
- 0 solver、模型、Actor、head、DP、训练、候选、H解码/点积、新log/exp/sqrt、原乘子解码或原对偶重算。

没有重跑或追加更强容量/新lambda选择。保存原prepared-only记录，实际终态另记，不回写历史准备状态。

## 完整原件

目录 b49_state_capacity_execution_v1/scientific/：
RESULT.json 26893B，SHA f780f1ca9ea83b5b5bd9a5d3f1d8f8f1a988c258e96385ac8df47b3edc44028f；
ALL_STATE_CAPACITIES.jsonl 738399B，SHA d56883b862a46690dd023bda774f055ceecd7825743cc3e89e13cf8d06bfd684；
C_RANKED_PREFIXES.jsonl 10124B，SHA cf8e26c0d44339ef798d027e4f3a4b81d3c45b928385867ad79808713dce5972；
N_RANKED_PREFIXES.jsonl 11453B，SHA 799cb2431bfa7d45c7bb7b37dd58b3ce3028dc2ca8e4d68cff5d52a9f583c99f。
监督器RESULT为1926B，SHA 30c5fb384e8e19828e7289a5af218e36e5072dafa1666f2640856230ea3a3eea。完整原输入、所有输出和源码随private Library包保全；公开包只给源码、准确汇总和原件pins，不公开私有geometry或逐状态容量。

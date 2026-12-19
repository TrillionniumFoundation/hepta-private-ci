# Q1 实际树上的 affine Y/Z NDU 计算

正常作业1a28f43f6de-774e-9313成功。完整 JSONL 2,120,332 B / SHA256 ae213454191cee12d9c08eca8e479303328e03729c2318a947ac530e8cb2c225已收回，以reference.jsonl.gz保全。gzip 186,255 B / SHA256 165d1ccb4cff5ae9dd42baac4eadcefbefce0473cedfed58222e17f9a567b0e4；接收方独核三块SHA/版本、单成员CRC/EOF、无余尾和完整反解SHA。4790条JSONL覆盖32棵实际保存树、128 tree profiles、4608 generation steps、16 cohort means和4个训练差。

固定Δ=1/64秒，ΔW=±1/8各概率1/2，r=0。每步先从continuation扣右端费用成为ξ，再算Z=E[ξΔW]/Δ及U=(E[ξ]+ΔκZ)/(1+βΔ)，左端启动费用另扣。四profile的1+κΔW均非负。actor混合置于生成步外，STOP即时，随机总时长0/Δ/2Δ不当成统一一步。两原子例子的正交余项0不能外推一般可预测表示。β=κ=0在各树精确退化为保存原奖励的风险中性期望。

参考源记录891997项检查及339170个Fraction结果。源码全文和方程已审；本次接收器只验证原字完整性，独立保存字段算术复核另记。实数Fraction与Q32外包区间分别保留。

| β | κ | 训练candidate−baseline精确差 | 近似差 |
| --- | --- | --- | --- |
| 0 | 0 | -27790018956566429/108083092547174400000 | -0.0002571171707031 |
| 0 | 1/4 | -422469474152709521/1614040848704471040000 | -0.0002617464573414 |
| 1 | 0 | -142284860918177983/570813832514764800000 | -0.0002492666659659 |
| 1 | 1/4 | -45063399250940458601/177586525671260160000000 | -0.0002537546082430 |

四个完整差及Q32差区间上端均负。同一retained checkpoint的initial/final eval结果相等。旧CE∧B仍HOLD，accepted ef11b38c9b2db74c51930b042ece9f682d333faf52c8dfce958d58ab7334fee2不变。

实际树已接入同时依赖Y和Z的有限NDU参考递归。本作业没有执行Rust原生核、重新打分codec或训练模型；continuous model/critic/owner evidence误差均null。另一条Rust affine CI成功不等于已做这份实际树的端到端原生执行。

## 不确定历史保全

原job1a28f39f294-774e-92b3是launch_unknown。读取错误、缺失路径观测及两次正常retirement原字全保留。最终future_original_launch_fenced=true、retirement_publication_confirmed=true，历史执行仍unknown，current_process_quiescence_verified=false，未声称回滚效果。原请求未重放。之后同一只读源使用新输出和独立正常v2请求取得上述成功。

gzip纯数据job1a28f4faa5b-774e-9380成功，原JSONL/source前后完整SHA/stat不变且反解相等。发布前CPU0.15250102秒、wall0.5728537188842893秒、RSS22548480B；这不是reference未测的CPU，也不是训练费用。

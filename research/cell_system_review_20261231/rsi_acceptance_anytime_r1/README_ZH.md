# RSI 成对效用连续监测 R1

完整前提、跨轮错误预算、任意首次停止、恢复和整数界见[THEORY_ZH.md](THEORY_ZH.md)。文稿在执行器重建后重新整理；已执行参考代码和结果按原摘要恢复。

## 已执行证据

- [REFERENCE_RESULT.json](REFERENCE_RESULT.json)：远端Linux CPU原结果，16,382前缀、3,600坐标与精确停止概率。
- [REFERENCE_EXECUTION_SUMMARY.json](REFERENCE_EXECUTION_SUMMARY.json)：来源身份、计算路线与实际限制。
- [native/README_ZH.md](native/README_ZH.md)：1024不同夹具、2048实际原生调用，零不匹配；同ELF重复执行。crossing有指定模型下精化，capital step没有。
- [REVIEW_ZH.md](REVIEW_ZH.md)：独立证明及实际返回复核。

Python3.10以上、仅标准库，在本目录运行`python3 test_anytime.py`。数学结果应一致；时间与环境不必相同。

R1在d=0、每块X=1/65536时从正常初值永久停滞；未越界不证明没有正效应。crossing仅返回1表示数值越界，2^62拒绝哨兵不能按非零放行。sticky和资本必须绑定同一比较。

实际Agent episode、模型修改和生产采用均0。后继版本须独立状态单位、证明与执行，不能替换本版原资格。

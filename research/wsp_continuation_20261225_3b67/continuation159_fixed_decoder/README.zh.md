# 固定 159 continuation 合同：精确不可达目标

这是一次新完成的正支持实现性检查，源自本目录 `ndu_budget_lp/` 保存的固定策略。它没有重做旧 177 世界拟合或改变原 159 合同。

节点 389 的合法动作仅为 STOP、SUBMIT_0、SUBMIT_1；159 参数只影响 WAIT、READ、REPAIR。目标 STOP 的固定分数为 0，而 SUBMIT_0 的固定分数为 593601072100493/2251799813685248 > 0。该行在两个归档 law 下均有严格正占用概率，所以任何有限 continuation 权重都不能实现这份固定目标。结论不依赖参数半径，也不依赖优化器的不可行状态。

实际执行恢复了 8 个目标行（4 个复用缓存、4 个补齐），12 次原 Actor.predict 与 9 个重合缓存行逐字核对。按预冻结规则发现固定分数冲突即停止：0 LP、0 梯度、0 权重候选、0 新世界。目标包含一次 READ，不能只用 WAIT bias 处理。

- `RESULTS.zh.md`：结果、范围和后续独立控制参数任务。
- `FIXED_DECODER_WITNESS.json`：可直接检查的精确见证。
- `SOURCE.py`、`PROTOCOL.json`、`FREEZE.json`：原执行程序和预执行字节身份。
- `PROOF_AND_SCOPE.zh.md`：共享仿射约束、tie 规则、输入 codec 和策略继承条件。
- `EXECUTION_RECEIPT.json`、`STATIC_REVIEW_RECEIPT.json`、`PUBLIC_RESULT.json`：一次真实执行和独立静态审阅记录。

私有模型、特征缓存、来源世界和全部结果按协议 hash 保留在私有复现交付中。程序的全部输入均为显式 CLI 路径（`--help`），不读取生产模型，不修改线上服务。

此结果证明指定旧解码合同无法表达指定新策略；它不是整个 159 策略类的质量上界。调整 η 属于另外一个明确变更合同的研究任务，不覆盖本次失败。原生根 K 门已经单独资格，但完整联合策略尚未部署。

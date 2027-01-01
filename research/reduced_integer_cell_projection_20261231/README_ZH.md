# HCSN 有类型压紧查询：原生资格

完整 NPZ 权重、银行模型、预算、精确整数状态和原策略树保留。执行视图按同动作支配证明删去冗余评分行，HIA 投影与评分后映射回原始策略索引。超过64行的表保留原表。

## 实际结果

- 主进程17条查询，独立冷进程1条；18投影+18评分=36 owned调用，另有24次构建准入，共60次实际原生调用。
- 18条参考的原动作、child、价值区间、regret界与精确状态全部保持。
- 本次评分行400→161，系数40,364→17,584。Dense64普通两步38→17行，初始相位38→19行。尚无完整任务的配对延迟结论。
- 新递推、参数编辑、梯度步骤、自然任务样本均为0；费用1/64→1的演示对应不同目标，不计同目标收益。
- 查询runtime为 `68e58275acfca9c215dfb43e48df3ef81e457d0d1dd07f5cf1363992ad2274ed`；旧银行runtime未重标。

## 冻结与复核

协议 `cd5c353d05011270244600011df5a5805c4b024a144f45ee2be3235306f854c5` 在执行前固定18份源码与11份输入。Hepta固定 `4959d90065628ef211531e7272e74d4f980d11b3`；实际backend/catalog/worker匹配原资格。运行环境为Python3.14.4、NumPy2.3.5、x86_64。
每调用先同步intent，再原子发布完整返回；错图像、错缓冲类型、残缺完成文件、非严格整数状态/序号均拒绝。启动后不自动重放未知结局。最终10项CPU故障检查通过；早期检查有重叠，不累加。
独立审阅器检查484份文件、36返回、18整数投影、161完整压紧点积、17,584个系数映射、24次准入与4服务关闭，新增native为0。它核对受信服务证据的内容/身份，不独立证明历史执行真实性。

## 重放

`PUBLIC_REPLAY_CAPSULE.zip`包含冻结源码、完整合成模型/头与数值参考。公开派生仅删服务receipts及冷阶段非决策元数据；`PROVENANCE.json`列出原始/派生SHA、大小和删除字段。原协议承诺原私有字节，重放须重新prepare。

```bash
unzip PUBLIC_REPLAY_CAPSULE.zip -d replay
cd replay/source
python3 -B -m tools.hcsn.reduced_integer_cell_projection_20261231.qualify_native prepare --retained ../inputs --output /absolute/new-cohort
python3 -B -m tools.hcsn.reduced_integer_cell_projection_20261231.qualify_native execute --hepta /absolute/Hepta-4959 --output /absolute/new-cohort
```

输出目录须不存在，执行盘至少32MiB。完整私有资格归档可用 `research/reduced_typed_query_root_review_20261231/review.py` 独立复核；其固定结果及源码身份已保存。CPU复核使用Python3.12.16。
删行证明见 [5dade4e](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5dade4e06d460804e5950ed7ce8bd8ee76a7345a)，原完整查询见 [e0748d0](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e0748d0b81d6d160a8d9de679e3498eb3c3be83f)。
当前资格覆盖有类型独立查询；完整episode、普通任务采用、设备结果与持续收益分别验收。

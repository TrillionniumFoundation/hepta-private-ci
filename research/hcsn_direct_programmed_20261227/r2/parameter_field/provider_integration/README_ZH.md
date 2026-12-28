# 参数场权重进入实际有状态 provider

`qualify_provider_edit.py` 使用已经冻结的 v2 provider，运行一次完整的
参数场编译 → proposal → adopt → 下一次使用 → rollback → 旧结果只读恢复。
它没有替换 provider、journal 或预算算法的实现。

新声明的成本端点为：bias=0，2 秒、10 焦耳、1 单位资源的成本为 0.8。
CPU 图参数场求解得到以下实际价格系数：

```
[0.0, 0.06495327102803738, 0.05414953271028036, 0.12859813084112148]
```

初始化后先实际观测一次 hold/observation=1，再提出并采用该权重。
发布 generation 为 1→2，物理后验和已发生成本保持不变，事件矩阵的
protected digest 相同。随后关闭并重开 provider，从 SQLite 冷恢复新模型，
实际观测第二个事件并按新价格记账。

编辑确实改变了预算语义。在相同历史和剩余预算下：

| 动作 | 编辑前 value | 编辑后 value |
|---|---:|---:|
| emit | 1.0092058432889632 | 不可行 |
| hold | 1.197138983967105 | 0.7794495595733841 |
| stop | 0 | 0 |

选中动作仍是 hold，不能把这个结果表述为决策质量提升；变化在于新的
权重使 emit 超出预算可行集，而且 value 随声明的新成本一起变化。

rollback 将原数值模型身份重新发布为 generation=3。它保留第二次事件
后的 live posterior 和全部历史成本，不把物理时间或账本回退。之后调用
真正的只读 original-result lookup，得到第一次调用的原 generation=1
输出，未新增执行或 journal 记录。

实际计数：2 次物理事件、6 条 journal 记录（初始化、两次事件、proposal、
adopt、rollback）。只读查询不计为事件。`QUALIFICATION.json` 保存原始
结果、前后身份、端点、实际根价值和精确分数成本；`provider.sqlite.gz`
是关闭连接后的真实数据库压缩副本，原始大小和摘要见 `EXECUTION.json`。

该检查在 Python `-O` 下通过，全部断言均为显式条件检查。这是本地研究
provider 的实际接入，不表示已经完成生产身份认证、CellOwner 跨代际迁移
或三档 dense 主体中的通用知识扩充。

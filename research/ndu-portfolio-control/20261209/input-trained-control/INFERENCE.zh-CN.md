# 从实时公开状态选择生成组合

`infer.py` 读取已冻结的模型文件、原 Hepta encoder 的 32 维 context 和四位模态掩码，输出生成程序、文字头增益和服务预算上界。真实前向的原接口为 `base.encode(public).context`。和训练相同，context 的类型转换为双精度，一次传入一个请求。

```python
from infer import FrozenPortfolio

portfolio = FrozenPortfolio("portable/FOLDS-AND-PARAMETERS.json",
                            "portable/FROZEN-560-PREDICTIONS.json")
context = base.encode(public).context.detach().cpu().numpy()[0]
decision = portfolio.decide(context, mask, public_hash=public_sha256)
```

传入已登记的公开张量哈希，会使用此输入从 FIT 和 DEV 同时留出的那一折。选项由实时 context、掩码、岭回归系数和冻结价格重新计算。对新公开条件，可以事前指定五套冻结规则中的一套，例如 `portfolio.decide(context, mask, model=0)`。跨输入的已测数值覆盖原登记 560 个条件的留出与新随机流，对其它输入须另作评价。

程序选择包括立即停止并交付四种媒体、原完整历史表、shared→audio→video。冻结历史表的七个非终端可达节点都选择文字推进，三个推进之后停止。增益为 0.5、1 或 2。模型接口将文字 decoder 的最终权重和偏置乘以增益。原生前向及物理输出采样由 `deploy.py` 调用，`infer.py` 可以独立校验其中的配置决定。

```bash
OPENBLAS_NUM_THREADS=1 python infer.py --self-check portable/ROWS.json
python verify_menu_oracle.py portable/ROWS.json FINITE-MENU-ORACLE.json portable/FROZEN-560-PREDICTIONS.json local-menu-check.json
```

第一条命令重算 2,240 个留出配置选择。第二条对全部 5,040 个机会评分，用 Python 有理数重新核定 560 项决策的可行性与全局下界。外部联合风险在这张四种子表上使用 U 统计量，各公开输入的总成本与风险按原先验加权。离线最优候选读取整张表，其数值给出同一表上的上限；五折策略用真实 encoder 在看不到测试标签时作出决定。

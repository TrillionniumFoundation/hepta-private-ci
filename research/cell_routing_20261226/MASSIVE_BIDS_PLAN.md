# 把本地需求放到四台设备上

[旧四机测试](MASSIVE_EXCHANGE.md)的每端只在设备内合并了训练统计，评分由中心复算。[自选连接](MASSIVE_LOCAL.md)和 [Chain 价格](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/57af4b3575ca51fd2cb063e4bc684ee31fb4948c/qualification/cell-routing-20261226/LOCAL_PRICE.md)已经在单一程序中给出了所有结果。这里检验具体的部署步骤，属于已知数据的跨实现重现。只使用原开发任务。四端由同一操作者控制。

1. 每端仅取自己获准的公开训练分片、原有菜单坐标、原开发片的 118 个有标记请求。自行生成前一轮的整数充分统计包，经中继核对和转发完整四包。每端使用既有 HIA 程序形成自己可用的七种输入。用 Python 标准库单独做浮点分解和判定，避免共用原 NumPy 求解。开发得分需跨设备、与原表全部一致。
2. 中继从零开始询价，每次只提供轮次、冻结版本、各发送者当前价格。四端返回所有本地最优的集合。中继先找所有满足供给、且正价物品全部成交的分配。若不存在，按[链侧规则](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/57af4b3575ca51fd2cb063e4bc684ee31fb4948c/qualification/cell-routing-20261226/local_market.py)对编码最小的过量需求加价。只在收到四个有效回复时前进。核对真实轮数、每次需求、最后成交的全部组合和未成交情形。区分训练和控制的字节，不声称接入真实网络市场。
3. 取字典序最小的成交结果。每个接收者按原统计复建，再让每个发送端分别撤掉自己的输出，检查接受者是否重回对应的较小集合。恢复后核对全部旧决定。未达到或超时的运行单独保留。没有修改实际网络、授权、支付、设备服务或长期存储。

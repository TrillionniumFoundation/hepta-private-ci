# Head-only query/static：首次有限资格结果

## 已经完成

源码 commit3391ae7a6b68a5fb95dc193a25498b4149265d59、science manifest c6e6e1b91379bf9f6921a5fa72f174bfe275810243911415d358613973a3cedb、executor888b43a047fcb9c45f8cf23141d603f48d3b3d779c595629792087f2fe94d213 的唯一首次资格真实通过。ROG durable job1a2af9b9555-d253-2a6cd 为 succeeded/exit0；日志完整持久化，stderr为空，没有重试。这里尚无任何训练更新或新性能实验。

两个独立378参数头共享固定的真实HCSNQ001全400状态前向；参数块不共享可变内存。query读两条后验驱动child的最终真实状态，static comparator读真实parent16状态。BareBaseline19仍为固定可行参考，未加入dummy隐式节点。

## 原身份与 derived anchor

原847输入参数没有独立保存的完整原件。本片没有从输出或梯度反推并宣称恢复它们，而是在冻结新环境按原明确公式生成一次，保存新847字及全部相关输入身份。ANCHOR.npz为12,522B，SHA8169961ce711d28faf0ea9f4d6ae992e095d4257b7836f7eed4a74e1e565f7fc；它是随后训练唯一允许恢复的快照。

新初态、parent/两child每tick全状态及三个头输出，与原留存记录比较共41,052个坐标，全部逐字相同，maxscaled=0。这个事实验证所存输出链，仍不证明未保存的原847参数字节身份。

新实际bare CE=0.5069809708285984，恰与不改写的旧硬参考F64值相等，因而本环境下bare初始可行。独立完整law求和显示0.5069809708285983，差1.1102230246251565e−16；这是既定算法/求和舍入范围，硬门没有据此放宽。query初始CE=0.4980482225795244；该值只说明已公开两context上的初始劣势，不是训练结果。

## 梯度、信息与合同

32个两步长方向比较覆盖两头、categorical token与连续像素、外部root CE和真实隐式NDU。最大已保存scaled误差7.803964451654627e−12，低于预定3e−7。另16个常数彩票mixture方向比较复用同次返回值，最大误差2.7964206471275954e−12，没有额外物理图。

5个删链反例各保存8个针对同次FD的见证；token、image及query隐式NDU链缺失均至少一个方向显著偏离完整FD。18项非法合同在物理算子进入前拒绝，6项纯选择例覆盖CE恢复、约束丢失拒绝、可行后的NDU改善及固定index tie。

保存journal明确显示：g=0时query头信用为0，两种部署目标对query头的一阶梯度为0；独立counterfactual branch梯度范数分别0.012520954151815504（外部CE）和0.011234364299007963（NDU）。对应gate概率导数为负，未宣称当前query有净价值。这里的常数mixture是声明的数学合同，不是已经实现了无开销学习gate的部署。

完整环境/事件/target/token律共240个保存原子，两个context各自质量为1。目标仅进入离线打分；target扰动不改变生成/物理缓存。没有读取517确认集，没有原Optional整轮重跑。

## 实际费用与时间

实际进入数与完成数逐项相同：

| 算子 | 次数 |
| --- | ---: |
| encoder / initial / prior | 各2 |
| 批量qvi_step | 64（128 tick-examples） |
| fixed controller / channel | 各1 |
| head / terminal | 55 / 57 |
| implicit / implicit_reverse | 38 / 2 |
| terminal_reverse / head_reverse | 14 / 9 |

两次物理cache构造、37次decoder评价，共356单位实际抽象枚举工作。query单条被执行路径合同为37，static为19；资格计算了全部counterfactual分支，不能用单路径37冒充实际枚举工作。初始化、原件读取、求导和持久化包含在实测时间中，只有显式Ledger算子有独立计数。

科学wall3.558585748s，child入口至结果3.906312509s，外层至归档4.178569739s。新增只读原件复验约0.168s（至summary前），不混入科学用时。实际CPython3.14.4/NumPy2.3.5；实际getrlimit与requested均为CPU85/90s、AS2GiB、FSIZE4MiB、NOFILE64、CORE0，affinity1，四个线程环境变量均1。外层是已声明的150s h/120s deadline accounting/90s child合同，不据本次短运行推断通用硬实时界。

## 原件及下一步边界

原ZIP为2,239,369B，SHA3cb3047d0b37368794224bd7ef742771cbd6ffe85e4429b0ff8ebfc4a34f7fed；575载荷+manifest，CRC和每个成员哈希/磁盘原字只读复验一致。science495文件，FILE_MANIFEST为901fa66e667f543b96663d971b912611cd91d6b5615432f1d52b423d7a80b10e。全原件保持在授权ROG任务目录，项目Git发布小结果及精确索引；没有声称本批新增Library对象。

本次仅关闭有限head接线/梯度/保全资格。原两context为已公开探索性development；没有自然四模态、人口泛化、训练净收益、GPU加速或生产采用结论。训练需根审阅本次完整原件后独立授权，固定两个378头各16更新、全部三候选及拒绝费用均须保留；源、旧硬baseline和菜单不得在看到结果后修改。

# 两条真实新基记录的精确 V2/V3 对照

24项精确资格检查通过。两父各28行×32坐标，constructor、decode、encode、aggregate均与原记录精确相同，canonical wire逐字节一致。没有新模型调用。

| 父版本 | V2 decode CPU三次 / 秒 | V3 decode CPU三次 / 秒 | 中位CPU比 V2/V3 |
|---|---|---|---:|
| configured_parent | 0.163611 / 0.242316 / 0.262567 | 0.019881 / 0.019958 / 0.023376 | 12.1414 |
| latest_retained | 0.164912 / 0.165343 / 0.234070 | 0.031938 / 0.020213 / 0.019924 | 8.1800 |

三次交错顺序在协议中预定，全部结果保留。每次decode包含canonical解析、上下文、来源绑定、精确重算和适用门。导入和原始文件首次读取在分段之外、整次实验之内；没有挑选最优重复。

configured_parent：原generic builder供V2使用，新的dyadic builder供V3使用。builder+首次decode+encode+aggregate四段CPU加总 1.052583 → 0.085932秒，比例12.2491。stat 105563 B，context 14275 B，raw F64 7616 B，通信大小比15.7350。
latest_retained：原generic builder供V2使用，新的dyadic builder供V3使用。builder+首次decode+encode+aggregate四段CPU加总 1.691728 → 0.104103秒，比例16.2506。stat 105615 B，context 14275 B，raw F64 7616 B，通信大小比15.7419。

整次wall 4.540422秒、CPU 4.065829秒、RSS 29659136 B，Python3.12.16、NumPy2.3.5。单线程，CPU30/31秒、wall60秒、AS2GiB。旧正常私有Colab请求未收口、新CPU600候选未live激活，因此这个已捕获数据上的小型精确计算使用本地fallback；0模型重跑。

两份V3实际共同源指数61、权重指数59、Gram分母指数181，lift最大62位、majorant177位。16632次整数乘法和15708次整数加法在循环前保留原预算；majorant另用56次原Work乘法和28次加法，总32424，原V2为32340。速度来自一次整数累加及减少Fraction规范化，不是降低数学工作预算或忽略来源门。每个最终Fraction仍通过原验证；循环内中间量由已证明且实际算得的majorant约束。

四段加总是同功能分段测量，不是独立进程、网络或训练的端到端加速。仅两个固定记录，主机缓存/调度差异可见于原始数据。wire体积没有下降。177位实际上界可容纳于192位有符号容器，但尚无对应HIA实现或原生速度测量。

V3是更严格的dyadic profile。例如权重为0而特征为2^2048时，一般V2可得全零stat，V3仍可能在保守majorant平方时拒绝；此类拒绝不是原问题无解。全部32维、4096bit、1,000,000算术以及消息/哈希/验证上限未改。

完整q224、840块、多主机、一般非零物理prior、严格margin与F32模型接受、独立heldout都需各自实际证据。此前新基验证的投影质量在此作为已绑定来源使用，没有重新运行完整零空间或模型。

执行源SHA：c0b6e712efb824ba2efabee391d24992192ceae4ed2f27e3f2657fdf35da0a13。实际RESULT SHA：98dc375d4b1ccccc0dfe5da9404d5df525922c3d8fe7a5949661ff3b48562edd。

# Walsh 初值首资格：源码、整数秩门与记录边界

本候选只包含两个合成行。输入不来自银行，未读取自然 target 或 eval；没有训练、原生 C0、21 节点新树或生产采纳。原 initial_walsh_field、walsh_initial_exact_rank、qualify_walsh_initial 三份源码逐字保留，仅按它们已声明的 import 名复制。

## 固定算子和导数

自然 Walsh 行 r=0,...,391 在列方向以512为周期。每个输入行先把3072个 embedding 字分成六块累加，再把四个 missing 字加到折叠向量前四坐标，执行九层 Sylvester 蝶形，取前392个并乘1/64。转置先补392个 cotangent 到512、乘1/64，执行同一实线性蝶形，然后复制六块并返回前四坐标给 missing。

每行 forward 为2564次折叠加法、2304次蝶形加法、2304次蝶形减法，合计7172次加减及392次缩放。transpose 为2304次加法、2304次减法及392次缩放。两者合计11780次加减、784次缩放。gain/bias 仿射另有392乘和392加；旧 raw、softmax、B3、seal、IO与内存成本不包含在该局部计数内。共享 batch 的 1-mix 减法可只做8次，不能误记为每行独立成本。这里没有测量速度或校准 tariff。

模态 unit 球切空间且 missing 固定时，用实际保存字建立四个互不相交的法向列 E，D=diag(norm(e_m)^2)>0，C=Ae E。投影满行秩的判据为 D-(4/3)C^T C 正定。若 missing 允许连续改变才有额外 R R^T；本 exact-rank 接口不采用后者。

写 e_m=w_m/2^d_m，T=diag(sum w_m^2)，S 为392个有符号整数和，L=diag(2^d_m)。有
K-delta D = (3072q)^-1 L^-1 Q L^-1，
Q=3072(q-p)T-q S^T S，delta=p/q。
四个顺序主子式严格正等价于 Q 正定；Bareiss 每步显式检查整除，零 pivot 仅作保符号的行交换。非正主子式只拒绝这次已声明裕量；资源异常不当作秩结论。

每个完整 rank 调用最多38679次被预算器覆盖的数据整数运算：
3072移位、9216个范数/折叠加乘、18432个整数蝶形加减、7840个Gram加乘、36个矩阵加乘减、83个四阶以内行列式加乘减除。输入解码、索引及 Python 控制操作另受时间/内存门。
在 |e|<=2、d<=1074 下，可取 |Q_ij|<2^2196；四阶行列式位长<8790，Bareiss 未约分中间乘差位长<13184，均小于16384。返回十进制字符串也在普通 Python 字符数限制内。这是上界推导，不是已执行计数。

## 固定资格与真实工作量

八个独立参数/输入块、一个 local joint、一个16tick复合、一个 input+16tick 复合，各用两个中心步长，共22行。两端点各两条单侧差分，共4行。除此之外是固定五个 exact-rank 门、完整 dyadic forward/transpose 参考、legacy 原字比较、softmax minor 与质量守恒。

调用数为54次新 initial forward、6次新 initial pullback、10次16tick rollout、2次完整 physical pullback、5次 input forward、1次 input pullback。十条轨迹对应160个批 step、320个逐行 step 例。旧19/25/10资格都不重跑。wrapped API 中还明确保存 owner 构造、投影、三次旧 initial、两次旧 initial pullback、160次 step 及参考 eigen 返回；完整成功总368个请求与368个返回，另两snapshot，共738帧。它们没有新增模型计算。

## 保全修补

原 qualifier 没有完整持久化每条 physical rollout 返回，数组最终/except 才集中落NPZ。新增 walsh_retention 只观察原函数；原args、kwargs和返回对象逐次转成有 dtype/shape/SHA 的原始字节及局部 alias 描述。原函数仅调用一次。每帧全部写完、fsync、逐字读回之后才交回实际返回；计算返回后不会先因 deadline 检查丢弃它。任何短写、拒绝、异常和未完成尾都保留并导致失败，不能伪装完整返回。

原 qualifier 的 save_json 和 NPZ 文件输出通过有界写入器，数值算式与原NPZ内容不变。NPZ seek/header 重写分别统计真实 os.write 字节与文件高水位，不把缓存接收或逻辑生成量当物理完成。完整 typed reader 不实例化科学对象、不运行模型，核全部帧/数组/请求响应关系。

科学 data 上限120MiB，保留4MiB child终结与4MiB outer原件空间，总原件128MiB；另完整ZIP上限128MiB。science协作入口115秒、父进程等待120秒，CPU115/120秒、AS1GiB；normal180秒/1CPU/1GiB。存储、同步、原件读回均计入这些预算。资源耗尽只保留实际前缀并失败，没有自动重试或延时。

## 验收范围

source-only 静态准备只作 SHA、AST、compile，不 import 候选。发布后一次实际运行还需 normal 真实exit0、child真实exit0、原矩阵全部门、完整保存返回、原源码不变、archive SHA/CRC 全核同时成立。

rank、有限差分、成本与任务质量分开报告。full-rank392 不表示全部 lambda 都满秩、不表示已解码质量提升，也不能替代同预算强对照。普通 F64 的微分资格不等于全实现 IEEE 外包证明。

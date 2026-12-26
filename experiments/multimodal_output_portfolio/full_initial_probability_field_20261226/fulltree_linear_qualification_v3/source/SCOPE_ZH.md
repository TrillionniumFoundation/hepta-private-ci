# Dense 初值扩展 v3：真实 N2 的两方向全图链式资格

本 v3 候选尚未执行数值。原 v2 已实际 FAILED：job 1a2b4073028-d253-33d18，在协作 600 秒界限仅完成 4 dynamic、1 VJP、1 FD；原全部结果/失败/两层 ZIP 原字保留，不改记通过。原 47 dynamic + 1 static 大矩阵源码包保留原字且没有运行；本修订按根已明确授权的缩减矩阵准备。局部 dense 算子已有独立资格，不在这里重演。新 Owner 仍为 22 块、2,056,135 个 F64 参数，物理核、初值算子和伴随运算原字不变。

## 固定输入与矩阵

原 17 块和两个真实 train 输入来自已执行的 C0 compact：NPZ SHA baa9d39123bdfe3616d48a790cefd90408bba1343005a648997f5ec976c68fff，binding SHA 2c7f22109ae534fe1407e57e786e470995fbb4ca643889460927d65ea4fec2e1，owner d891bc232a5294c4893e0bc287456efb90b9fe3f1de5fb9c35e45ffdff82f9d3。只解码 17 参数、kernel weight/bias、embedding/missing 共 21 成员；42 个 G/M 成员不解码。完整文件 SHA 读取包含这些未解码成员的原字节，不称为未读过其字节。

五个新块取原 NUMERICAL_WORDS.original.npz（47,998,836 B，SHA 657e71d3be95ae95dbec20fd907cc2c9df7c37758dba10dc20ce2a7c004610eb）的 input_boundary_w、input_boundary_b、input_mass_w、input_mass_b、input_mix；原结果 SHA 4463ee5e5ba2ae41f3eaf7e631db29e6cd10afe42b0bf0f02a3e328cab30fa76。没有重抽样、重建 head、重新编码或重放旧树。

两条固定方向分别为：所有 22 参数块与 embedding 切向同时变化的 joint，以及仅 embedding 切向。每条方向采用 ±2^-13 与 ±2^-14 四次前向，加一个共同动态基准，共 9 dynamic；另一个 static，共 10 棵树。动态、静态各一次 VJP。4 个 central FD 都使用原先固定 atol=1e-8、rtol=2e-5；第二步长不用于选择更有利阈值，也不以趋势替代四项独立门。

Joint 的解析投影来自同一完整梯度的 22 个参数块内积加 embedding 内积，共 23 项经一次 math.fsum 合成；它不是 23 个新 FD。方向在既定盒面保持零分量，没有事后重新归一。半步使用完全相同方向。所有候选由真实 Owner 构造器建立，不手改 Tree 或重造 seal。

## 线性 critic、根反向与拒绝

动态每树 199 个连续线性输出块，静态 9 个。四个 head、四种完整 state、有效 actor logits 与两类内部 innovation probability 有预先固定的非恒定 cotangent。forcedEmit 与 static 的 actor seed 为零；static 无 kernel/edge seed。不会对硬 argmax、采样、量化、codec、私人评分做 FD。

动态 20 条边各 16 ticks；完整 carry 汇总后恰一次 initial.pullback，再恰一次 input.pullback。初值还含直接 embedding/missing 条：两个实际局部返回先完整保存，再以与 adjoint 同一加法顺序逐字检查最终和，并分别要求直接条与 encoded 条实际非零。missing 是离散观测量，不做整树 FD。静态 body[:68]、driver、actor 的零梯度仅针对本包明确的静态 seed。

2 项类型拒绝只换成错误类型并复制原 identity，不 reseal、不新增 forward。4 次原 work() 调用必须继续拒绝未标定新 tariff；它们是实际尝试，计入失败调用。旧415原件和两处 exact inp.Weights 类型修订的审查链都保留。

## 精确调用与保全计数

成功路径有 3,868 次成功函数返回和 4 次预期 tariff 拒绝。9 个动态树对应 180 个 rollout、2,880 batched step、5,760 row step；20 个动态 edge pullback 对应 320 reverse batched tick。初值、input 根反向各 2 次。新的 10 次初值前向对应 24,608,000 源码 dense MAC；这不是标定后的货币费用。

计数合同逐 phase 给出 44 个入口键。2,880 个 q_step 请求已由完整 rollout/前步原字及 tick 哈希绑定，不重复 capture；完整返回仍逐次保全。成功路径 4,907 captures、2,911 events、7,818 frames、最终 serial 3,919；32,768 capture 上限还余 27,861。一次扫描读回 16 个完整 typed 返回：输入、方向、两份 critic、两份 VJP、10 棵树。计划值只能在实际计数逐项相等后采用，失败前缀允许部分未知。

## 存储、时间与环境

COUNT_CONTRACT 按固定数组形状给出 644,516,016 B 的保守内容配置，加 192 MiB 元数据计划余量，共 845,842,608 B，低于 1 GiB raw 门 227,899,216 B。该元数据余量是工程计划，不是每种 Python/NumPy 序列化的成功定理。每次独立 array snapshot 都重新取得当前 F64 字节并计算 SHA；只有已 ACK 的相同 dtype/shape/字节键才跳过重复 np.save。同一帧同对象别名仍使用原 seen 引用，不声称别名再次读字，不按对象 id 跨调用缓存。

硬界独立有效：每新调用前 raw < 1 GiB；已返回 capture 先保全，最多跨入一个 67,108,863 B frame，再有至多 1 MiB 管理尾，故失败 frames 文件硬上界 1,141,899,263 B。science ZIP 1.5 GiB、outer ZIP 3 GiB，最低 6 GiB 可用空间。超过任何真实门保留首失败，不扩界、不删矩阵、不自动重试。

固定一核、nice15、normal memory 4 GiB、child AS 3 GiB、CPU 450/451 秒；协作 work 600 秒，child 780 秒，normal 900 秒。环境为已实际安装并完整锁定的桌面 Python3.12.3、NumPy2.4.6、av19.1.0 与系统pip24.0；三项新增系统 ELF 原字独立绑定。av 仅为原环境身份检查载入，不发生 codec。没有宣称沿用 ROG3.14/NumPy2.3.5 的机器结果。

## 尚未覆盖的真实 NDU 接口

本 profile 不导入旧 objective，不读取私人 G/M 值，不调用 C0，不通过类型转换伪装成旧 Tree。后续真实 NDU profile 要显式绑定新 Tree/Owner、真实 C0 局部 state bar、actor/kernel probability bar 与叶 G/M；全部边仍保持唯一根反向，并另订新增初值的工作费用。当前 work() 拒绝未绕开，线性 FD 通过也不能写成 NDU、CE 或自然质量通过。

n4_retention、n4_return_pack、n4_meter 采用已实际纯8资格的原字修订；reader/fraction 及全部数学源原字不变。Meter 继承 finalizer 规范十进制 call-id 出口。不会重跑旧存储、42 树或初值局部资格。本候选的完整封口、sourceafter、真实 outer exit0 和全 ZIP SHA/CRC/EOF 仍为独立必要门。

## 已通过的独立记录资格与新封口

纯8 source commit 4f08e17958c65d87d189eea1e2e16782f14b390e、normal 1a2b43477a4-d253-34623 已实际 exit0，8组/3预期 fsync 失败全部保全。新协议逐字固定该 RESULT、PROCESS、SOURCE_AFTER、READBACK、两收据、完整两ZIP SHA和原正常状态；运行前只读复核，0夹具/模型重演。原 member SHA/CRC/EOF 验证继承精确成功收据，本次只重新核整ZIP SHA，不冒称又遍历全部ZIP成员。当前九个 recording/environment 依赖必须与该纯8 sourceafter逐字相同。

992 个非 tick 的完整 request 与 call_intent/计数合并为一次 before-attempt durable capture。2,880 个 q_step 仍保留独立 durable intent；每个完整真实返回仍保全。requested/attempted/returned/retained ACK 分开；进程在后来记录未知时不能仅凭较早 pre-attempt 快照推断未调用或自动重试。成功封口独立检查 4,907 captures / 2,911 events / 7,818 acknowledged frames / serial 3,919；失败保存真实前缀，不要求凑计划数。

单独 STORAGE_TIMING.original.json 记录当前字节/哈希、np.save、底层写入、fsync、commit/readback 的实际 elapsed/CPU。层级有包含关系，不可求和解释总 wall；npy_cache_hit 行的零 timing 只是计数占位。原 41.446s precommit 不能解释全部 605s wall，更不能把 wall−CPU 全叫 fsync。纯8通过不保证本次在600s内成功；所有旧时间、内存、raw和ZIP界保持不变。

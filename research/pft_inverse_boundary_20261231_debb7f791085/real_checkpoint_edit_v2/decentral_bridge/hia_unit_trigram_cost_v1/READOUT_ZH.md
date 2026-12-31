# 单位权 124-bit 三 Gram 桥：正确性通过，当前路径明显慢于 bigint

本轮在同一 ROG 主机上完成一个独立、有界、预先冻结的实验。18 项纯接口拒绝、6 个合成桥案例、两个真实父本各 1 次预热和 4 轮配对测量全部通过；新 native 子调用精确为 48 次。完整桥与两个预先指定的 Python 原生大整数算法逐项相等。

当前实现没有获得加速。按冻结标准比较“计算路径加同一宽整数序列化”的 wall-time 中位数，configured 父本的桥比最佳 Python 基线慢 12.2261 倍，latest 父本慢 11.4632 倍。4 次样本只支持此处的描述性比较，不构成普遍硬件结论或统计显著性结论。

## 1. 闭合的具体接口缺口

原物理基 B 的精确 dyadic lift 含最多 124-bit 有号整数，而已冻结的六 limb HIA Gram 核要求 |Z|<2^62。新 helper 保留全部整数精度，以 R=2^62 将每个元素拆成同号 L、H，再令 D=L−H。三个输入均满足旧域，组合为：

G(Z)=(1+R)G(L)+(R+R²)G(H)−R G(D)。

三项使用相同行、坐标顺序和严格单位权重。输出经符号、六 limb 规范性、unused 槽、分量幅值与分量对角非负检查后，在 Python host 中组成宽整数；最终分母指数为 248，幅度容量标注为九个 radix31 limbs。它不是把旧六 limb 数组重新命名为 124-bit Gram，也不支持任意 52-bit 权重。

这里的实现是“已冻结 HIA native 分量核 + Python host 拆分/验证/宽组合”。本轮没有重新编译，不是整个三 Gram 桥都由 HIA 原生实现。数学恒等式与实现见 THEORY_ZH.md、trigram_unit_bridge.py；组件必要条件不能代替 Typed/source/context 验收。

## 2. 固定输入、资格与调用账

使用两个已有 B 的 first32×32 原记录，不重新运行模型、encoder、SVD 或 lift。每条记录严格 32 行、32 列、N 全 1、E=124，没有追加残差列。整个原 header 和字节身份被冻结。

| 原输入 | 字节 | SHA-256 |
|---|---:|---|
| configured_parent | 40,145 | 6b97fda536d8995c4d98f213a082169d6dfde539a155238d2de9770d6df428b8 |
| latest_retained | 40,151 | acd84f6a7fab8ce7bed13cb45dbae6e8098769acc828bc915334b81a46be0d9c |

18 项纯接口拒绝不调用 native，也不计算 Gram；包括 ±2^124 域边界、非整数和形状错误、非规范输出、分量负对角等。6 个合成案例覆盖最大幅值、正负 cross 抵消、R±1 边界、低部为零、非对称有号拆分以及完整 32×33 域。

| 科学阶段 | 桥组数 | native 子调用 | 直接 bigint Gram |
|---|---:|---:|---:|
| 6 个合成案例 | 6 | 18 | 12 |
| 两父各一次预热 | 2 | 6 | 4 |
| 两父各四轮正式测量 | 8 | 24 | 16 |
| 合计 | 16 | 48 | 32 |

所有 48 次 packed u64 均为 ABI 高32位=0、Core 低32位=0；整个输入 allocation 未变，输出声明区域外字节未变。两个独立活 allocation 保持不重叠。旧 full-Gram 的 48+4 次资格没有重跑；新 18 项 helper 拒绝也不能冒充新增 ABI 边界覆盖。

## 3. 预声明比较与完整原样本

两个强基线是直接 Python bigint 的 rowwise 累加和 column-sum。它们都直接计算同一源的 Gram，没有采用较慢的 Python 六 limb 解释器作为唯一比较对象。

每父固定一次预热，然后按四个顺序运行：native→rowwise→columnsum；columnsum→rowwise→native；native→columnsum→rowwise；rowwise→columnsum→native。每个基线恰好两次位于 native 前、两次位于其后。预热成本保留，但不加入四样本中位数。

native path 包含验证、拆分、三次编码、分离且带 guard 的 allocation/FFI、三次规范解码、宽组合及边界检查。三算法另计同一 host-wide decimal JSON 序列化，并报告相加总窗口。原始输入 I/O、源 hash、ELF 装载和审计日志/产物写入在路径计时之外，包含在 worker/observer 成本中；后续打包另计。

| 父本 | native 桥含序列化中位数 | rowwise | column-sum | 预声明最佳基线 | native / 最佳 |
|---|---:|---:|---:|---|---:|
| configured_parent | 17.539891 ms | 1.4346265 ms | 1.490115 ms | rowwise | 12.22610275 |
| latest_retained | 18.047912 ms | 1.908749 ms | 1.574428 ms | column-sum | 11.46315487 |

大于 1 表示本桥更慢。30 条原预热/正式路径记录见 SAMPLES.csv，完整公开数值见 QUALIFICATION_AND_COST_RESULT.json；48 个已有 FFI 窗口见 NATIVE_CALL_WINDOWS.json。细粒度 CPU 字段按原记录保留。不少短 serialization_cpu_ns 为0，CPU样本也出现接近毫秒级的跳变；这不能解读为序列化没有CPU成本。本次比较明确使用预先冻结的 including_serialization_wall_ns，不据这些CPU字段反推出未采集的内部步骤成本。

## 4. 进程、终态与成本

本轮使用正常 HeptaRuntime ROG process 接口，不把它描述为 Colab/Kaggle admission。内部约束为 CPU soft10/hard12秒、AS512MiB、wall30秒、单 CPU affinity、nice15、单文件4MiB、NOFILE128、CORE0；外层正常 H 请求另有60秒期限。11 个已审生命周期函数未变，保留同一进程身份、WNOWAIT、唯一 reap、PDEATHSIG 和终态检查。

H 与内部 OS 均确认 exit0；日志完整持久，无残留活进程。内部 result、terminal 与外层 COST 按固定 SHA 绑定。worker 成本已经包含于 observer 递归成本，不能将两者相加。

| 观测项 | 值 | 范围 |
|---|---:|---|
| worker self CPU | 0.447665 s | 科学子进程的累计 self CPU |
| worker 观测 wall | 0.697551734 s | 子进程函数窗口 |
| observer 递归 children CPU | 0.660505 s | 已回收 supervisor 及科学子进程 |
| observer 自身 CPU | 0.000702798 s | 观察进程自身 |
| observer wall | 1.015905841 s | 观察窗口 |
| worker 峰值 RSS | 50,733,056 B | 实测峰值，不把 AS 上限当作 RSS |
| 后续打包 CPU / wall | 0.476565641 / 0.491696064 s | 单独的归档操作，不在性能窗口内 |

未发生新 HIA compile。原 SO 构建历史递归 CPU0.642603秒、observer wall0.695933810秒单列，不将 cached 调用结果冒充冷启动免费成本。传输、源码准备和其他研究任务没有被包含在此小实验总耗时中。

## 5. 原件与发布边界

冻结协议 SHA-256 为 d73776a099b3281bb4dc7678b011784378c6d7126bece180bfd4676e299ed5d5；实际 result 为 a7a75e4d77d0bdf91969c04d30958b789ebe765b52178ff9f643c7ed9e521fcd。原 SO 仍是 38,376B 的 9b8906fce55f665c3fe75abec05fab31ceaa03d25c838b1ec6785fd4af9aba61。

115 个原始产物共 2,100,407B；完整私有归档含 117 个成员，640,967B，SHA-256 c377ef0c96f14e8bbf5d7af373b5bd140360d5c62c54db0602490c601dff5d8c。逐文件 manifest SHA、结果—终态—COST 绑定均已读取相同已 hash 字节核验。全部产物满足4MiB单文件/16MiB总量限制。Library、V8 和 ROG 均已保存；原始 B、native 输入/workspace 和账户/进程私有回执不进入公开白名单。

独立审计见 independent_peer/ACTUAL_BYTE_PEER_ZH.md：115份成员、9项protocol pin、48份规范前缀、30个真实B分解输入、24个重复前缀与16组宽组合均通过，两个比值独立重算一致。它没有重算来源Gram或再次观测原始allocation canary，未把四轮交错顺序称为六排列完整counterbalance。

R1 只完成源码冻结且从未科学执行，R2 唯一变化是明确“raw artifact writes”和“later packaging”的计时文字；R1 原 scope 与归档保留。完整已审 R2 driver 为 d3befea26b0d9b6268083589060ab34709d99b1f89ba3dc1cb9e9c8cead3e7a8。

## 6. 尚未闭合的目标

当前两条 B 局部记录不是独立评价样本，也不是两父全部 2520 条物理 prior 记录。此桥只闭合单位权 124-bit 输入域与精确局部组合；完整物理 M 的来源组成、Typed 验收、求解和真实模型质量仍各有独立门。

本轮速度结论不支持把该桥称为高效训练方案。没有新增模型加载、forward、训练或物理分布式工作节点，也没有动旧 UNKNOWN 请求。下一步应由已有成本字段确定最小优化对象，保留本轮较慢结果和两个强基线，不能通过扩大样本调用或省略验证来改写这一轮结果。

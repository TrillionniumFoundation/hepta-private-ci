"""Render fixed original JSON findings; no array access or new experiment."""
import hashlib
import json
from pathlib import Path
import time

base = Path(__file__).parent
began, cpu = time.perf_counter(), time.process_time()
raw = (base / 'GN_PROTECTION_COLLECTION.json').read_bytes()
c = json.loads(raw)
rows = c['all_eight_points']
summary, details, allocation = [], [], []
for row in rows:
    values = row['descriptive_components']
    signs = ', '.join('−' if item['raw_directional'] < 0 else '+' if item['raw_directional'] > 0 else '0' for item in values[:4])
    mesh = values[4]
    summary.append(f"| {row['seed']} | {row['model']} | {row['backend']} | {signs} | {mesh['raw_directional']:.12g} | {', '.join(row['raw_negative_but_endpoint_increased_items_NOT_CAUSAL']) or '无'} | {'是' if row['original_all_five_finite_endpoint_items_nonincreasing'] else '否'} |")
    allocation.append(f"| {row['point']} | {row['allocated_new_diagnostic_outer_seconds']:.12f} | {row['original_GN_conditional_inclusive_all_listed_seconds']:.12f} | {row['conditional_original_GN_plus_new_diagnostic_and_listed_sidecars_seconds']:.12f} |")
    for value in values:
        details.append(f"| {row['point']} | {value['name']} | {value['original_baseline']:.17g} | {value['raw_directional']:.17g} | {value['original_endpoint_change']:.17g} | {value['raw_endpoint_fraction_of_original']:.12g} |")
report = r'''# 原八个 GN 方向的分族保护诊断：完整结果

状态：**一次冻结执行已完成；近似导数诊断，无新拟合、方向、候选或 future。**
数值源码 `93c6363a69ec80c03a2200e81763546d4b359c22`，packet `8289214`，
固定请求 `2a6004c`，原返回封存 `7ebc8a1`。执行原 job
`1a25654853c-e37d-1ce74` succeeded / exit 0，终态、stdout/stderr 均完整持久化。
这个成功表示预定诊断完整执行，不表示 H 学习机制通过采用门。

## 1. 对当前 blocker 的具体回答

原 GN/BCD 的实际结果已经反驳了“总 J 下降就足以保护全部任务族和 mesh”
这一采用规则。此次对**相同 K20 起点、相同八个已保存 GN 方向**的诊断进一步
给出两种不同的数值现象，不能用一个泛称“方向不好”掩盖。

- H 的 16 个 `view × family` 起点近似导数全部为负。`930823/860203/H`
  的两个 L 项在原 α=1 终点却增加：起点 raw slope 约 −1.15e−5，实际
  终点增量约 +2.52e−6。只看原方向的负斜率不能批准该有限步。
- 同一 H 配置的 mesh 起点 raw slope 是 +5.8195267341746654e−8，
  原终点 mesh 也上升。它与“一阶就存在保护冲突”的假说相容；本阶段
  没有导数误差证书，不能把相容性升级为严格证明。
- `930827/860203/H` 的五项保护导数全为负，但原 α=1 的 mesh
  仍增加 +2.687992332981511e−7，约为原 mesh 的 112.717% 增量。
  这个配置尤其说明，有限步需要逐项实际重算和拒绝门。
- 其余两个 H 点的五项 raw slope 与原有限端点变化均为下降。
  普通模型每点至少两个 L raw slope 为很小正值，且与对应端点上升
  同号。量级很小，本报告不称其统计显著，也不把 raw sign 当严格可行性证书。

原四个 H 配置只用一个后处理筛选规则时，仍是 2/4 原 α=1 端点满足
四个 view×family 与 mesh 全部不增；普通模型为 0/4。这个数字只是对
**原有限点的事后描述**，不是重新预注册、不是新的采用结果。
没有新 head、状态推进、teacher 标签、独立 cohort、D 结构发育或 E 自动改进算子。
`authority=UNANCHORED`，`adoption=HOLD`，`retention=NOT_ASSESSED`。

## 2. 精确读了什么，算了什么

完整冻结方案见 [GN_DIRECTION_PROTECTION_PROTOCOL.zh-CN.md](GN_DIRECTION_PROTECTION_PROTOCOL.zh-CN.md)。
每点从原 curvature/QR/GN initial/GN direction 的同一 checkpoint 链读取
Qa、r、Fh、Ch、Dh、原 d、原 q、原 u 共 8 个 FP64 数组。所有 32 个原
NPZ 先按完整 SHA 核验，共 48,806,968 B；从同一已核验缓冲区选择解码
64 个数组，共 21,996,992 B。没有解码完整原 TRAIN features/targets 或 future。
完整 32 个 NPZ 身份和 64 个数组描述符在 collection 中逐项保存。

固定收缩为

\[
\hat v=F_h d-(Q_a\otimes I_4)(C_h d+D_h^T d).
\]

其中 `Ch.reshape(104,75)` 使用原 C-order，`Dh` 保留完整 mixed residual
贡献。没有用总目标包络抵消来删去单族风险所需的 head 重拟合项。
前 512 行数据残差 r 已含 `1/sqrt(512)`；每视图每族的原平均风险因此是
`sum((q/u)^2 * r^2)`，不再额外除 512。mesh 保留原 weighted mesh 单位。
四风险、mesh、J 共 48 个 baseline 重建检查全部通过，最大绝对差为
**3.469446951953614e−18**，冻结门仍是 `2e−12 + 2e−11 * scale`。
该检查验证单位和 row-map，没有认证导数误差。

重建的 `2 r·v` 与原 cached-gradient·d 最大绝对差为
**2.6639389479055087e−15**。这仍不是对单族斜率的误差上界。
历史 β̂ 消元、原 r/Fh/Ch/Dh assembly、本次 FP64 收缩都可能带误差；
旧 QR 的 rho=0 条件估计和旧 600 个 UNRESOLVED 结论保持不变。

## 3. 全八点概览

四族符号顺序为 `view0_L, view0_N, view1_L, view1_N`。所有符号均是
**未认证 raw slope**。最后一列只描述原 α=1 端点；没有重新拟合该点。

| 数据 seed | 模型 seed | 底座 | 四个族 raw 符号 | mesh raw slope | raw 负但原端点上升项 | 原五项端点全部不增 |
| --- | --- | --- | --- | ---: | --- | --- |
''' + '\n'.join(summary) + r'''

所有八点总 J 的 raw directional 均为负；这与原总 J 接受门相容，
却不能替代五个保护项。两个 dt、四模型成员和轨迹内相关行不能转化成大 N 独立样本。

## 4. 全部新操作、监督访问与实耗

| 操作/原件 | 本轮实际 |
| --- | ---: |
| 原矩阵收缩 | 32 次，3,337,408 次标量乘法 |
| 其他 elementwise/dot 标量乘法，含六个导数乘 2 | 129,232 |
| 加减位置 / 单位除法 | 32,640 / 32 |
| baseline 与 slope 归约输入位置 | 112,768 |
| 原输入 / 新输出有限性检查位置 | 2,749,624 / 163,664 |
| 原残差 J 二次归约 / J 导数归约 | 8 / 8 |
| metadata 标量公式计费 | 1,160，冻结上限 1,600 |
| 原输入数组 / 全部保留输入与中间数组 | 64 / 240 |
| 新增中间数组 raw bytes / 全 checkpoint raw bytes | 1,309,312 / 23,306,304 |
| 新拟合 / 新分解 / 新 solve / 新方向 / 新候选 | 0 / 0 / 0 / 0 / 0 |
| 新模型 forward / teacher / future / cohort | 0 / 0 / 0 / 0 |

本轮解码了 16,384 个含原 TRAIN 标签的 data residual 重复位置，另有
15,424 个其他 residual 位置和 2,717,816 个历史监督缓存位置。
原两个目标 seed 共 2,048 个独特原 scalar 位置，配对两个 dt 是 4,096
个 residual 方程。重复读取不增加样本量。本轮不是 0-label computation。

唯一 ROG Python3.14.4/NumPy2.3.5、单 BLAS 运行：外层到原回执
**1.2119767289841548 s**；child+日志 fsync **1.1879245070158504 s**。
内部 driver 包括结果写入 **1.1237676460295916 s / CPU 0.948881653 s**，
max RSS 102,632 KiB。全部收缩计算与自身捕获/计费所在 diagnosis 区间合计
0.005243908963166177 s；矩阵调用合计 0.0009929498191922903 s。
压缩 checkpoint、完整 SHA、文件写入和回读是已付工作，不从成本中删除。
内部计时嵌套，**不能再加到外层时间上**。

独立归档仅做标准库 byte/hash/header 校验，没有 FP64 运算重跑：
0.7592878779978491 s / CPU 0.588129028 s；核了全部 240 个 NPY payload。
归档逻辑完整读计数 95,186,407 B、SHA 输入 142,482,713 B，属于说明过的
逻辑完整读取/哈希计数，不伪称实际硬盘总线 I/O 或硬件 FLOPs。
JSON-only collection 另用 0.02033388300333172 s；本报告渲染另有 receipt。

冻结准备、静态编译、packet、launch、原块保存、metadata 恢复与归档的
已记录 sidecar 合计 **0.9333014429939794 s**，其中已包含上述归档，
不重复相加。source manifest 的 2 次读取、14 次源文件哈希、100 次旧
metadata 读取、32 次旧 NPZ 哈希、每点原数组回查和全部 journal 费用
在 `original_driver_cost_including_summary` 原样保留。

原 GN/BCD 完整费用继续由
[GN_BCD_COLLECTION.json](GN_BCD_COLLECTION.json) SHA
`b8b834338e8a9aeed528c448a3cfd366c3ef7d39c04760f267221a246954dbd6` 绑定。
它包含 GN 专属 curvature 成本、共享 QR/原 K20/上游基底搜索及全部
8 个原 BCD 端点；原 BCD branch wall 0.8367934779380448 s 仍保留。
命名分支累计 predictive fits 仍为 **792**，block fits 仍为 **384**。
旧 32 次独立 rank-SVD API 和 56 次 fits 内部 LAPACK 数值成本仍按原记录保留。

下表只按预冻每点份额分摊费用，不是额外运行，也不是同预算方法支配比较。
当前八方向诊断只属于 GN；不给未执行的新 BCD 诊断造费用，也不抹去其既有费用。

| 点 | 本次 outer 分摊秒 | 原 GN conditional 全部已列秒 | 原 GN + 本次 + sidecar 分摊秒 |
| --- | ---: | ---: | ---: |
''' + '\n'.join(allocation) + r'''

分摊后 H 本次 0.5802086050098296 s，普通本次 0.6317681239743251 s；
包含原已列条件费用后分别 3.2940744027437177 s 与 3.3386584767431486 s。
这些包含不同历史起点/训练结果，不能据此宣称同预算净收益。
保留原 retired TRAIN 执行/成本 UNKNOWN、旧 K3 step timing MISSING、
旧 clock 5 observed + 1 UNKNOWN；传输/排队/推导时间未完整测量。
云原状态查询与 owned worktree 搬运另外有原件，不是免费计算，也不属于新矩阵试验。

## 5. 资源与完整性

2026-12-08 10:28（America/New_York）同原 key 观察：Colab
`ALLOCATION_NOT_OBSERVED_NO_RESUBMIT`、allocation_unknown、runtime submit 1、
kernel submit 0、ownership 未确认；Kaggle 原 `kernels.get` 仍 403。
没有重发 allocation/kernel、换账号或擅自 release。原请求及完整脱敏
公开回执见 [GN_CLOUD_OBSERVATION_UPDATE.zh-CN.md](GN_CLOUD_OBSERVATION_UPDATE.zh-CN.md)。
本次小 CPU 诊断因此使用 ROG，CPU quota 200%、内存上限 2 GiB。

| 持久原件 | 大小 / 成员 | SHA256 |
| --- | --- | --- |
| ROG 完整新数组/源/原日志 archive | 22,660,893 B / 61 | `d4838ae06b88416cc29483f265b3eb34a9086579eee74ff33e9a7db8177a190b` |
| 完整 INDEX | 60条成员记录；INDEX自身另由外部SHA绑定 | `da05aa6bfc9a2fd82d3bca28c0e886c46018f3f1a647a3986fd0852efaa4910a` |
| 已本地回读 metadata archive | 202,030 B / 54 | `9041ea5242c51030d99c3d96188e4cee99119d6c8796970d3b7265918574e856` |
| 原执行 stdout | 40,381 B / 连续3页 | `5de5ccc00c4811173786b80ba65db48b2b5ce9597a4cebdb78e7f7430beb7ffd` |
| 完整 JSON collection | 257,251 B | `9ed173688e62c6475e96d3e18b90992bb1ffab417cde82d306f0b11960f168ed` |

完整新 archive 位于
`/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2/functional_K20_GN_protection_directions_complete_v1/FULL_ARTIFACT.tar.gz`。
原 32 个源 NPZ 保持在原三阶段 archive/工作路径中，引用其完整 SHA，不再复制48MB。
本地 `gn_protection_evidence_v1/` 已回读54个 metadata成员，其中52个由
INDEX直接逐字节核对，INDEX自身按外部原SHA核，COMPLETE由metadata总SHA绑定。
8个新 NPZ、240数组已在 ROG 逐成员核验；**没有声称本地全量下载这些数组**。

完整数值、计时、每个 checkpoint SHA 和全部32/64输入身份见
[GN_PROTECTION_COLLECTION.json](GN_PROTECTION_COLLECTION.json)；逐点原始
`RECORD.json` 与 `RESULTS.json` 均在 [gn_protection_evidence_v1](gn_protection_evidence_v1/)。
MCP原text块保留原整数bytes；不是经过JavaScript number重编码后的指纹。
stdout原双换行原样保存，格式检查没有改写原件以消除空白提示。

## 6. 下一步边界

现在可以预注册一个联合有限步门：总J实际下降、四个族风险和mesh逐项不增，
任何一项违反都拒绝该候选并保留已付计算。原 raw positive 只提示何处需要
特别检查；没有认证导数时不能用它自动证明“所有小步都不可行”。
原五项 raw negative 也不能批准 α=1，更不能保证有限网格内一定存在合格点。

后续只先作数学推导和协议，具体 source/预算审定前不启动额外 fits、方向、
搜索或 future。即使新的 TRAIN 联合门通过，也仅说明本次固定训练点的数值
约束成立，仍需独立下一任务、旧能力保持、总成本与真实 native owner采用门。

## 附录：全部 48 个原始标量对照

`endpoint change` 使用原 α=1 真实结果减原 K20 baseline。最后一列是该增量
除原baseline；不存在新finite trial。raw slope的完整精度来自原JSON。

| 点 | 项 | 原baseline | raw slope，未认证 | 原endpoint change | change / baseline |
| --- | --- | ---: | ---: | ---: | ---: |
''' + '\n'.join(details) + '\n'
output = base / 'GN_PROTECTION_RESULTS.zh-CN.md'
with output.open('x') as stream:
    stream.write(report)
receipt = {'path': output.name, 'bytes': len(report.encode()), 'sha256': hashlib.sha256(report.encode()).hexdigest(),
    'collection_sha256': hashlib.sha256(raw).hexdigest(), 'render_source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    'wall_seconds_before_receipt': time.perf_counter() - began, 'CPU_seconds_before_receipt': time.process_time() - cpu,
    'NPZ_opened': 0, 'new_array_arithmetic_fits_or_directions': 0, 'new_future_queries': 0}
with (base / 'GN_PROTECTION_REPORT_RECEIPT.json').open('x') as stream:
    json.dump(receipt, stream, indent=2)
    stream.write('\n')
print(json.dumps(receipt))

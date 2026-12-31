# 精确物理先验 host 层：q40 唯一一次实际资格

本次按已审 R1 协议完成一次有界执行：exit 0、PROCESS_REAPED、未超时，20 个源文件和协议的两端 SHA 均相同。本文件更新冻结 README / SOURCE_MANIFEST / MANIFEST 中“小资格尚未执行”的历史状态；原冻结字节保留。

## 实际核验

固定合成 B64×40、A16×40，物理行分成两批32行，坐标按16/16/8分组，全部交叉项保留。非零先验p和偏移d先分别按F64原值转成精确dyadic再作差。已知精确驻点具有正的最小目标值。

| 核验 | 实际结果 |
|---|---:|
| 原source-check记录 | 19/19 |
| 已观察 / 已flush记录 | 19/19 |
| 独立Fraction oracle标量 | 3282，精确相等 |
| 必要拒绝 | 16/16 |
| cache/source残差 | 精确相等 |
| Gershgorin正下界μ | 64017/65536 |
| 独立增广QR调用 | 1 |
| QR与精确驻点最大绝对差 | 2.220446049250313e−16 |
| 实际B / 真实先验批次 / 物理worker | 0/0/0 |
| 模型加载 / 前向 / SVD | 0/0/0 |

19条为6条数据、12条q40先验和1条小零先验记录。零先验保留精确g=c=0；非正μ返回界不可用。没有制造外部科学completion成功许可。16项拒绝包括三类无许可transport、改字节、旧magic、缺/重复批次、错行区间、λ、图和候选、漏cross、重复prior、分子超限、UNKNOWN原data回执及未准入completion。

## 成本与运行边界

入口CPU3.054847773秒，wall3.241882448秒，峰值RSS33,800,192 bytes。OS child user/system CPU分别3.313378/0.187447秒，合计3.500825秒；监督器wall3.733280858秒。这些计量边界分别报告。

实际128次Typed操作，算术558,242，hash输入1,280,476 bytes，validation700,241，wire250,961 bytes。账本71条已flush事件、41,249 bytes，SHA256 936f7cf02d44be3b99e2c55290245a642c8f177640e79841b2fd20df68f14a6b。

Python3.12.16、NumPy2.3.5、threadpoolctl3.6.0；OpenBLAS实际1线程。外部CPU30/35秒、wall60秒、AS512MiB、1核、nice15、单文件2MiB；内部CPU25/wall50秒。生命周期保留PDEATHSIG、owned-unreaped身份、受控组清理及唯一reap。

## 身份与归档

协议9801 bytes，SHA256 84207786b1797755a44d6bbd639ecae3a9b7c41bae4a86c49a48fb8ea1243db7。

私有RESULT4154 bytes，SHA256 a28eefecbb997e5e97e72e2aa6d75afc8d465413670b0ee236c690d28b7bf41a。公开JSON仅移除安装路径并加入终态投影，不冒充私有原字节。

完整实际ZIP：PFT_Exact_Physical_Prior_Host_Qualification_20261231_R1.private.zip，76,886 bytes，SHA256 2bda244410426c6e0aac5255324ea59c7bf85fc5a0ebd2932469a575af7a06e3。含20个冻结源码、协议、result、process start/status、完整ledger、stdout/stderr；已存Library/V8并实际回读本地SHA和版本属性。原R0未执行版本及R1冻结源包保留。

## 未闭合范围

真实两父768×224的四批M组成仍执行0次，旧data-only未完成来源回执不能当成全缓存。本资格只闭合跨32维、非正交B、非零p/d、完整cross的host工程与残差必要路径。

每父512/256行核心make+source-check算术112,258,048/56,129,024，两父共336,774,144；其他验证、hash、编码、host组合和实测wall另计。四真实批次需各自冻结身份、资源与终态，不能由本次q40结果自行准入。

残差界只针对存储A/B的无约束坐标目标，不声称KᵀB精确为零，也未通过原物理球、margin、质量或F32部署门。根线程对原硬保护soft-L2目标的source-only收益上界独立保留；M求解精度不等同该固定目标存在显著能力收益。

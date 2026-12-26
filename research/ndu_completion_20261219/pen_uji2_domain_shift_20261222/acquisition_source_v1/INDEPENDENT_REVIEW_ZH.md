# UJI 外部域取得包：独立源码审阅

## 结论

限定审阅 `df56388fd68c64998cc50cb692622c0a60c7921b`（6170 B / SHA256 `e60e1b05d8a38bba81a4909ef124d430dc0f09b12f0cf8ec6cb66b287a0ad9e5`）。9 payload / 65834 B 已完整读取并核同。335行取得脚本、245行转换器及相关合同/12例源码已读；未执行代码、下载 UJI 原件、读取测试样本、调用模型或更改 ref。

**取得阶段未见确定正常路径阻断；不要求改其冻结源码。后续 fixed48 科学比较不能直接按旧 risk-actor 预注册放行。** 后者是必须另行绑定的实际接口差异，不是取得脚本执行过或失败过。

## 1. 取得边界与身份

`acquire_uji2.py` blob `23daff3afff021811ec4f46e0375d3cbcfa76596`。

- 第107–157、159–194行：一次固定 UCI177 HTML GET，保存完整页面后，仅选择该页唯一 Download 锚点。ZIP 必须同 HTTPS host、同 /static/public/177/ 目录、单个受限ASCII basename，无 query/fragment/认证信息/port。禁 proxy、redirect、retry；若实际页面布局不符合，保留失败而不换地址。
- 第196–249行：先核有界 EOCD/中央目录及恰好两项，再以 ZipFile 读 `uji2.names`、`ujipenchars2.txt`。只接受固定名、普通未加密 stored/deflated 成员、受限尺寸和不重叠payload，逐成员核 size/CRC/EOF、记录完整SHA；不落盘提取、不解释字符或选样。
- 第251–296行：expected archive pin 保持未知，observed pin 来自实际取得字节。TLS与官方页面链是这次身份观察的来源；没有独立预存ZIP SHA可供比较。该阶段始终 evaluation_authorized=false，converter/model/fit均0。
- 第49–101、264–335行：固定source首末全读，O_NOFOLLOW/O_EXCL，0700新目录/0600白名单文件，完整写后readback和fsync；原件不覆盖、不自动清理。网络及转换前失败可保留完整已返回的原始前缀。结果写出或close晚失败由最外层返回H1/late_error；单个先前JSON passed不替代H终态和全原件核收。

读写身份是源码明列的7字段stamp，不宣称持有全祖先dirfd或namespace CAS。TLS/CA/模块/内核内部IO不在应用计数内，Python路径本身不证明当前解释器字节；Root前置仍须绑定真实当前解释器和执行请求。

## 2. 父差分与预算

父 `85f85160326ecf60bd37c488dfe272c910553264`（8663 B）至新脚本，patch `5f93d2828e769613079dd19ae333ad98befc11ba` 为1 hunk、+335/−147。独立零模糊正向和反向重构，均与完整原字节相等；它是显式整文件后继，不把小范围复用夸为原实现未变。

请求与PLAN完全一致：H/work/final=120/100/115秒、MemoryMax256MiB、CPU100、socket10秒。这是有限上限，非已实测足够。独立重算：

| 项目 | 正常上界 | 晚期保留一个前缀的上界/总帽 |
|---|---:|---:|
| 本地完整读次数 | 5 | 6，cap8 |
| 本地请求字节 | 9600911 | 17989521，cap33554432 |
| 文件写字节 | 9568256 | 17956865，cap20971520 |
| 文件写次数 | 3 | 4 |
| fsync调用 | 8 | 10 |
| 网络返回字节 | 9437186 | 包括两响应各1个越界观察字节 |
| 网络read次数 | 320 | page64 + ZIP256 |
| 成员展开字节 | 16842752 | 请求字节16842756，含size+1与EOF |

正常输出只有官方HTML、完整ZIP和RESULT。晚期文件部分写出时按固定白名单核收；H0、完整stdout、RESULT、源首末、三个正常输出及无cleanup错误共同构成取得接受，不能据原源审阅填actual成功。

## 3. 400条／20作者及转换合同

原域索引 `b6378e05a1a490acb705bef524b3d34a23217bf0`（5880 B / SHA256 `a5420e3742086d35d8a407c1a35c5eb520d361478cd3af5ae17cb740f5d5c551`）。
转换源码 `920ed0069c1c890adb8d58677a50b3503e0cca71` 的第172–242行：

1. 先锁定完整文本bytes/SHA；遍历全11640记录、60作者、每作者2次、每session同97字符词表。固定站点/分区人数为 trn UJI11/UPV29、tst UJI5/UPV15。
2. 仅转换tst的字面数字0–9，拒绝重复session字符；强制40个session、400数字。每session的10条按固定domain/session/source-ordinal SHA排序，相邻成5对，最终200对。这个排序不调用预测/风险/质量结果，label不直接进入排序键。
3. 推理返回只有200×2×16的坐标；标签和writer/session/ordinal身份分开。原文本字符字段仍在数据准备中被读取用于资格筛选和词表核验，不能称“从未见标签”。
4. 每个选中样本必须可转换；退化样本或整表不符令整次准备失败，不删除补样。

第99–169行的profile为 `UJI2-PEN8-D80-YUP-DRAWN-ARC-V1`：全字形bbox，统一最大跨度缩放，显式Y翻转；只用笔画内正边弧长，不插值pen-up间隙，重复点不增加弧长，单点笔画仍影响bbox。D80/round-half-even、顺序sqrt/累加、8位置、边界归前段、0..100拒绝而非饱和均明示。它是新确定profile，不证明旧Pendigits预处理逐字相等。完整bbox/弧长使用已给完整轨迹，不是外部点流的因果采集时钟。

12固定数据例源码仅核几何/语法；本审未运行。它们不检验实际11640记录、碰撞、运行时或模型准确率。原prepare的成功必须以正常返回和完整receipt为准，不单独使用可变work中的complete标志。

## 4. 必须保留的曝光与科学接线差异

旧 PREREGISTRATION `2cbcd9f6bf4a8624cf9ea94ae3b464a4ff28c39b` 明确：
候选是唯一 PNPS risk actor + 三停止头，且旧cal门必须通过；否则park，不在UJI选另一规则。旧未来预算是两臂×200对，400 portfolio、400新F64头、200 risk调用。

当前Root锁定的 fixed48 左新右旧不属于该旧actor。**不可把已失败的旧cal门改为通过，也不可直接沿用其HEADS/RISK/调用数作为 fixed48 的完整合同。** 在任何外部模型结果被用于决策前，应仅对新的固定候选/原件和具体调用作显式后继绑定，保留原旧合同与不利结果。此次审阅没有选择、拟合或改动候选。

原数据合同的逐字碰撞审计尚需薄接：记录UJI内部原始/归一化重复，以及对原全部10992 PEN payload的匹配和原split成员。不能按碰撞结果删样替换。20作者的200对有簇结构，另域来源不自动证明作者不交叠、统计独立、全局未曝光或iid置信区间。

原同μ质量门对n=200应采用 μ_i=(511/512)U_200+(1/512)δ_i。同一指标差的非严格顶点门等价于 511Σd_j+200d_i≤0，严格joint moment使用<0；不得移用512行系数或比较两个独立worst。fixed48的故障/交付及完整费用须继续按原anchor合同另核，不能由取得/转换成功推出。

## 5. 最小 Root 接线项

**此次取得前：**真实Python身份与固定源字节；已发布/核读的唯一request和权限；ROOT/source材料化身份及acquired_v1/acquisition_run_v1均absent。没有新增普通AUTH文件的源码接口；本阶段以原Root的精确request/source SHA授权，不能假称脚本自身核过HEADS或model权限。

**取得后、转换前：**接受同一原H终态/双EOF与完整页面、ZIP、两个member观察pin；保留observed而非伪装expected的来源记录；将这些pin连同固定Decimal/runtime、data-only资格结果、完整roster转换及碰撞结果接到原data-only入口。没有一个现成科学outer已经完成这些步骤。

**模型比较前：**把Root已有的真实冻结HEADS、固定模型、trained native parity、实际评估输入receipt和未来fixed48调用/预算/失败门写入小型独立comparison后继；训练header继续是原PEN数据身份，外部UJI身份另列。保留200对顺序、原标签隔离、固定η/μ/左右风险门，不因UJI结果调整参数、规则或样本。原risk-actor的prior-cal通过槽不能作为新候选准入。

以上只是必要字段和阶段接合，不新增Owner、模拟器、下载请求、模型运行或测试家族。

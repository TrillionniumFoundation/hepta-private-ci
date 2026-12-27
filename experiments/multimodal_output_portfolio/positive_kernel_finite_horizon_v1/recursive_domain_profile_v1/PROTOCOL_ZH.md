# 新递归域 exact-real 准入 profile V1

## 1. 实现范围

本包实现独立的 `ndu.b2.recursive-domain.normalized-exact-real.v1`。不修改旧 `ModalNativeAdapter`、旧 `(-.35,1.)`、原价或任何原实际结果。四个新 Python 模块提供纯有理准入、原 B2 公开字到合同的转换、一次资格和独立 typed 原件读回；两份旧 IO/runner 原字继承。

当前只准备源码、AST/不执行的 compile；候选导入、函数、数值案例、原模型/native/评分/目标、H/Git/远端调用均为 0。资格须由根代理审核后唯一启动。本包不求 C0 根，不调用 exp/log/tanh/CE，不提供共享网络梯度，也未接入生产 native 或 HIA ABI。

## 2. 两个显式域

`admit_node(node, interpretation=...)` 必须显式选择：

- `nominal-rational-minus-two-fifths`：名义实数盒 `[-2/5,1]`。
- `exact-real-of-binary64-bfd999999999999a`：盒 `[-3602879701896397/9007199254740992,1]`，仅解释原字，不声称 IEEE 图外包。

两个下界相差 `1/45035996273704960`。不会将原字改写成 −2/5，也不把接受第二种实数域当作已支持旧/新机器 adapter。资格特意令一个 child 等于该原字：名义盒应拒绝、word-real 盒可接受。两域共同保持 `visible_count<=26357`，不因 word-real 盒略宽自动增加上限。

## 3. 完整节点合同与类型

`domain_profile.py` 只接受三个精确 dataclass：

| 类型 | 必需内容 |
|---|---|
| FeeSchedule | static_total[16]、terminal[4]、current[4]、dynamic_root、critic、原 policy/fee-source SHA、hardware_time_calibrated |
| ActionWords | modality=0..3，原 raw weight 两词、increment 两词、实际 child 两词、rho/kappa/A 三词及系数来源 |
| NodeContract | 节点/来源 SHA、visible_count、完整 FeeSchedule、Stop gross 闭区间、四模态各 (−,+) 的八个 terminal gross 闭区间、四个 ActionWords、五个固定 finite action log 词、gross 来源范围 |

Fraction 必须为精确类型，拒绝 float/int 替代和大于 4096-bit 的公开有理输入。词为16位小写十六进制 big-endian binary64，拒绝 NaN/无穷；原 ±0 字另存，实数解释均为零。只允许固定 tuple，不能缺 modality 或以 list 混入。格式/类型问题抛出拒绝；完整格式中的数学门失败返回 `admitted=false` 与所有 gate/margin，不悄悄裁剪或补值。

节点 SHA 只绑定声明身份，不由这个谓词反推生产 owner。返回 `contract_sha256` 绑定完整 typed 合同；未来端口必须同时认证实际 source/owner/request 和该 digest，不能只根据传入 node_identity 字符串授权。`declared-mathematical-intervals` 是调用方的明示前提；`saved-hard-exact-points` 仅由本包对固定完整 B2 原件的适配使用。整个未来递归图的可达性/覆盖保持未验证。

## 4. 数学准入与费用位置

每个 action 要求原正 raw weights、x−<0<x+，精确归一化的 p/q 均在 `[1/16,15/16]`，并核 `64w−x−²>=49w+`、`64w+x+²>=49w−`。再直接核 K=min(p,q)(x+−x−)²>=49/60 和实际 `K−2A(1+b)>0`。不会强设 covariance=1，也不换 Gaussian law。

实现有意保留原偏好系数盒的较强限制：rho∈[1/20,1/8]、kappa∈[1/50,1/16]、A∈[1/10,1/4]。这是 v2 证明充分条件的一个子域，不借新理论放宽旧偏好参数。固定 h=1 是模型参考，不是物理 QVI 时钟或微秒量化。

名义盒统一 score margin=7/60，lambda=20/21；每个 continuation 的全部后置费必须为原 `current[m]+dynamic_root+critic`，且 c_m<=b/21。逐模态核四个 current，不能只检查第一个。下/上界分别为 `−lambda*b−c_m`、`lambda−c_m`，两侧都落在选定盒才接受。

原价完整逐项匹配：P=1/2000，emit/refine/extra 为原固定 F64 词的精确分数，common=1/1024+V/2^24+extra；static[m]=6P+emit+common+popcount(m)P，terminal[m]=emit+P，current[m]=refine，dynamic_root=11P+common，critic=P。policy SHA及旧费用来源 SHA 也固定。均不是硬件成本测量。

Stop 使用 `gross−static_total[15]−critic`；terminal 使用 `gross−terminal[m]`。除了费用幅度，必须检查完整 gross 区间在 `[0,1]` 且完整净区间在所选盒。另检查每个实际 child 字的精确实数也在盒内；canonical terminal 净值与实际 child 字不被强称相同。这补足旧成本 v2 结果明确没有验证的完整 gross 范围。

current/dynamic 不移入逆 F；critic 保留在 action CE 后。范围证明可把同一 critic 平移到所有 action 端点，仅因为规范化 CE 的现金平移等式，而不是 C0 的现金平移。固定规范化 context 没有新增费用，范围保持且 sup-norm 系数为1，不能再加一个 lambda。

## 5. Raw / IEEE 范围

本版只准入固定 log 词所定义的规范化实数指数 law，以及固定规范化零附加费 context。原 B2 缺失的机器 context log 词不重建。输出 raw_mass_admission、IEEE_admission 均明确 `admitted=false`，独立 downward/upward allowance 均为 `None`；绝不以零填未知。

本版不接受 supplied allowance 后自动放行机器路径：未来若加入独立两侧误差证据，应另版验证 continuation、Stop、terminal、context 各自余量和费用位置。当前 `normalized_exact_real_admitted=true` 不蕴含 raw CE、IEEE、native/生产准入。即使所有单节点通过，也不能推导未枚举未来节点或整图覆盖。

## 6. B2 已保存原字适配

`b2_bridge.build_b2_contracts(raw)` 要求 1,311,551 B / SHA `1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a` 的完整已发表 RESULT，返回 baseline/shared 各两行，共四个合同。不会新读目标或重打分。

law/increment/child 取原六个 native input words。系数公开 JSON float 重编码为词并显式注明来源，不冒充原 typed capture。action routing 从完整 `<f8` descriptor 原字取出，验证 bytes/SHA。原硬 gross 只从 exact external net 加回原位置费用恢复；Stop 加 static15+critic，terminal 加 terminal/current/dynamic/critic，原 external 顺序保持。

调用方可将四个完整合同分别交 `admit_node` 两域，得到八份条件报告。这只认证这些保存点及明示数学域；来源成功不能证明新生成器、未来状态或完整机器误差。

## 7. 固定资格与原件

QUALIFICATION_MATRIX 冻结七组，预期39个外部边界请求、33完整返回、6预期格式/不支持域异常，78份请求/返回或异常原件，50个固定判断。数学门失败作为完整正常返回另列；不把39当所有内部 Python helper 调用数。还有一次独立只读 typed parser，逐字核全部78记录、三个 dataclass 字段集、Fraction/tuple/bytes标签，不重调准入函数。原件先保存再断言，失败保留首错和完整前缀。

独立 oracle 包括名义/字边界的精确整数比、已封 v2 成本报告的 cap 与 cap+1、两行原成本；故不只是将候选公式再抄一次。具体 gate mutation 见矩阵。资格不求根、不算 CE，也不重放旧 B2 科学。

继承 once runner 为 child wall55s、CPU40/45s、AS512MiB；child保全单文件8MiB、合计32MiB，外层归档/逐字CRC/SHA回验明确在 child wall 外。输出目录与 ZIP create-only，不自动重试。源码/输入前后原件、全部两流/terminal、返回前缀与失败均保留。文件 fsync/readback 不被扩称目录级掉电 ACK；OS hard kill 只能保留已落盘前缀，不能伪称 child 完整终结。源码准备不保证实际完成速度。

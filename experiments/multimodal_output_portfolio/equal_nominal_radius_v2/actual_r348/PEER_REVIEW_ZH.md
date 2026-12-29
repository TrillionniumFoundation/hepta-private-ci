# Equal-radius V2：完整原件恢复与独立保存数据审阅

## 结论与精确范围

本轮恢复与保存数据审阅完成。原科学任务 `rog/1a2c35b3395-49c7-1985f` 和原只读 collector `rog/1a2c35ed1b9-49c7-198ed` 均为 H0，stdout/stderr 完整、durable、双 EOF。未启动新的 H 进程，未导入候选、Torch 或模型，未调用 forward、backward、优化器、求解器或区间根程序。局部审计只读取已保存字节，计算散列、精确 Fraction 几何、区间端点差和完整控制域的线性 support 上界。

固定 16 个候选、64 个端点的保存点比较自洽。joint 相对 omitted-denominator 的 32 条 context 比较与 16 条 split 比较，其 saved-policy 和 optimized-value 差的严格下界全部大于零。64 条相对原 initial 的 context 比较、32 条相对原 initial 的 split 比较也全部严格为正。16 条 train 接纳记录与原两个 train context 的严格整数判断完全相同，没有选半径或采用参数的实际动作。

**这不是严格相等的实际位移长度实验。** 8 对候选的名义半径词一致，但逐字读取 80 个 binary64 参数后得到的精确 dyadic 位移平方长度，8 对均不相等。候选没有作长度校正，原记录也没有隐瞒这一点。joint 减 ablation 的实际长度差约在 `−2.764e−17` 至 `+1.621e−17`；完整有理数区间另存。当前实验应称“共同名义半径、实际 dyadic 长度差完整记录的方向对照”。没有证明该微小差异对真实共享网络值的影响，也不能用其数值很小替代这个证明。

## 完整运输与原始身份

| 原件 | 字节 | SHA256 |
|---|---:|---|
| EQUAL_RADIUS_V2_COMPLETE.tar.gz | 4,692,896 | a12c224d1cf22bedc67af3b96153bd27ce701a37da56655baa5af343cdf64646 |
| COLLECTION_RECEIPT.json | 740,257 | 3180e61101f02a05b7d49dbd321794017536b23cf2ab686858ef8b2cbe7e4169 |
| BOOTSTRAP.json | 245,655 | 406521bc13e1780aecb2c4ff041425edb66b9a9755d3af6cca16f58e084c72b2 |
| output/RESULT.json | 2,724,375 | a065a883e412c057d0a331e17170d576f6f99041d7e9d8ef4cb1f709e4a47719 |

复用已有 receipt 0–9 页和 archive 0–2 页；只补 receipt 10–11 与 archive 3–71，共 71 次固定 version 的分页读取。完整 receipt 为 12 页，archive 为 72 页。每页原请求、完整工具对象和原文本立即落盘；本代理新增读取没有运输错误。完成后的两次 file_info 与原 version、整文件 SHA/size 一致。没有重采集或重跑 collector。

gzip 单 member 的 CRC 为 `f6859a57`；解压 tar 为 29,132,800 B。341 个普通成员、总内容 28,870,439 B，路径集合与原 allowlist 完全相同，无多余项、链接、重复名或越界路径。逐件 whole hash、原 9 项 metadata、collector 两遍读取及 tar roundtrip 均接合。collector 的 682 条源读取为 `2 × 341`，源读取量为 57,740,878 B，所有原字段和计量范围保留。

Root 原 async 缓存读取失败、两次局部读循环中止及原工具错误均保留在 `partial_download/TRANSPORT_CONTEXT.json`。它们是结果运输记录，不是科学失败，也没有触发科学进程取消。新完整回收不覆写旧错误。

## V1 失败与 V2 继任接合

V1 首错仍为 `ValueError: fixed vector shape`。它已经完成 16 个候选记录及首个 encoder F / control solve，但区间入口因 tuple/list ABI 不相容失败：1 次区间 attempt、0 次返回、0 个完成根。这个失败没有被改成成功。

V2 只在规范 JSON 边界将 tuple 容器变成 list。对保存的全部解文件，本审计独立检查 663,162 个 binary64 词、960,268 个 JSON 节点、有限性、负零、规范序列化与有序词 SHA。原运行报告的 2,709 次 tuple 转换属于原内存观察；从 JSON 无法重新观察原 tuple 类型，因此没有将它冒充独立重新测得的计数。数值、根求解顺序及旧源码包保持其冻结身份。

84 个旧原件身份全接合；34 个复制文件全字节相同：16 份 640 B 参数、16 份候选记录、原 PROPOSAL_INDEX 和首个 solve。首个 V2 case 的 z、alpha、profile、完整 solve、encoder identity 和 same-forward identity 均逐项等于原 V1 记录。其旧 path/metadata 仍作为历史来源保留，新的物理副本另有正确身份，没有把旧 metadata 说成新 inode。

其余 63 个端点是真实新增 F / solve；首个端点只执行此前未完成的规范化与 P160 包围。旧 8 个 initial interval 仅复用，0 次新 initial forward / interval。原 parent 40 端点、200 根原件与 8 个选定 initial 文件均全文、整 hash、完整 aggregate body 接合。

## 同 forward、完整 law 与控制域

64 个 case 的原 intent、实际 case、aggregate RESULT、solve 文件、interval 文件和所有 physical pins 全部相接。每个 encoder content ID 包含完整 case、实际候选参数 SHA、原 observation、z/alpha 词和 profile；same-forward ID 再绑定原完整 solve file、profile 和 final body。首个 case 使用原实际 identity，未伪造新 forward。

控制器只收到 `public_observation` 的 3 个数。四个 context 的 ID/split 是记账标签，不进入网络特征。固定 law/fee/clock/targets 与原公开输入一致；完整 8 事件 law 使用整数 weights/20，全部权重为正。没有按 outcome 或私有目标筛选样本后再归一化。

每个保存 q 为完整 5×4 控制：4 个 early 与四行各 4 个 late。用原 binary64 的精确 Fraction 检查了非负性、early 总和不超过 1、四条 carry slack 非负；不截断不可行点。保存的 control gradient 为全 20 维，不替换成 reduced proxy。

每个 interval 返回 late_0…late_3、outer 共 5 个原根记录。独立核保存中心的 exact P160 转换、residual/正全局 slope 下界对 radius 的向外除法，以及 center±radius 与非正域交集。这个检查只验证已保存根证书的代数接合，没有重算 exp/log、没有重新找根。数值内核的超越函数包围语义继承已审原四模块，不能将本审计称作第二次独立根算法运行。

另用保存梯度区间和 exact q 重算全域 support 所需上界。对这个特定可行域，support 是四个 early 顶点与四个 late simplex 乘积顶点的最大值：`max(max_i g_early[i], sum_j max(0, max_i g_late[j,i]))`。对 interval 取相应上端，再减 exact q 与梯度下端的内积，原 Γ 上端覆盖这个界。没有对称 u 假设，没有去掉交叉风险、四行 carry 或完整协方差。

64 个保存 F64 value 都落入其返回的 value interval，但根中心参与构造，故这不是一个独立的精度实验证据。完整网络输出实数包围和 80 参数真梯度误差仍为 false。

## 独立重算的比较含义

记旧、新固定保存控制的真实值包围分别为 `[L_o,U_o]`、`[L_n,U_n]`，完整控制域的有效 gap 上界为 `Γ_o,Γ_n`。保存策略差包围为 `[L_n−U_o,U_n−L_o]`。在已接受的固定 profile 凹性条件下，对各 context 的最优值差使用：

\[
[L_n-U_o-\Gamma_o,\;U_n+\Gamma_n-L_o].
\]

严格接纳条件只有 `L_n > U_o + Γ_o`，P160 整数比较，不用实验后选定的浮点容差。split 是原两个 context 的等权平均；下端向下、上端与 gap 向上舍入。它是两个 context 各自最优值的均值，不是共享 80 参数网络的全局最优解。

本审计逐条从原 interval 端点独立重算：

| 比较 | 原条数 | saved-policy 严格正 | optimized-value 严格正 |
|---|---:|---:|---:|
| joint − omitted，逐 context | 32 | 32 | 32 |
| joint − omitted，逐 split | 16 | 16 | 16 |
| 所有候选 − 原 initial，逐 context | 64 | 64 | 64 |
| 所有候选 − 原 initial，逐 split | 32 | 32 | 32 |

本固定菜单没有负值或 unresolved 区间，但程序没有要求正 gain 才保留结果。16 条 train admission 完全由 `public_0/public_1` 的上述条件产生；eval 仅报告，没有用 eval 选择半径、arm 或权重。实际 `selection_or_parameter_update_performed=false`，`training_updates=0`。

旧训练四个 arm 的全部 signed gains 原样保留。尤其原四步训练的 omitted-denominator 在两 seed 的 train/eval 记录中都比 joint 的记录 gain 更大；本轮共同名义半径的初始方向比较没有改写那个旧结论。parent 的 80 条 context / 40 条 split 原比较也保留：其中 24 / 12 条严格负，方向为 z-only 减 joint、alpha-only 减 joint、alpha-only 减 z-only；完整方向和符号都在历史账，不倒转负号来展示“全部成功”。

## 实际工作量与运行边界

| 原实际项 | 计数 |
|---|---:|
| 新 model initialization / manual seed | 2 / 2 |
| 原始候选复用 / 逐候选参数装载 | 16 / 16 |
| 新 encoder F / solver attempt / solver accepted | 63 / 63 / 63 |
| 原首个 F / solve 复用 | 1 / 1 |
| 新 normalization / interval 返回 | 64 / 64 |
| 根记录 / q / z / alpha partial intervals | 320 / 1280 / 256 / 256 |
| linear forward calls / weight MAC / bias additions | 189 / 4158 / 882 |
| tanh / sigmoid elements | 378 / 504 |
| 新 BP / FD / proposal arithmetic / training update | 0 / 0 / 0 / 0 |
| 原 P160 显式 Work / 最大 bigint bits | 1,412,272 / 327 |
| 成功科学输出 / 完整收集成员 | 300 / 341 |

530 条 TRACE 顺序连续；逐 event 得到的 63/64/16/2 次数与最终 counters 相符。P160 Work 分项之和等于总数，保持原 2,000,000 operations / 4096 bits 限额。Work 是源码显式检查点计数，不是所有 CPU 指令或宿主 bigint 成本的完备计量。

原 stdout 墙钟为 26.39572575999773 s。V2 owner 在同一受监督 H 进程中调用一次原 entry，`new_child_processes=0`；本审计不会将其误称另起一个科学 child。原固定 900 s H / 780 s 科学 / 840 s 收口 / 880 s outer 边界与身份保留。原 40 项 source、101 项输入前后 metadata+SHA 全同，308 条源读取 same-fd/完整读量记录通过。运行环境只对明确命名依赖有完整内容身份，`complete_transitive_byte_closure=false`；不能提升为整个 Torch 动态依赖闭包资格。

## 仍不能据此声称的事项

1. 四个 context 是原固定研究输入；原 eval 已经观察，不能重命名为全新 holdout 或真实生成质量验证。
2. 原 initial 的网络计算使用 batch 2，本轮端点是 batch 1。相同初始 80 词已核，但真实浮点 batch 路径并未作实数网络输出包围。本轮结论限于各自实际保存的 dyadic `(z,alpha)`。
3. 初始 joint 与错误分母梯度来自旧浮点近似及同一次训练点；本轮没有完整 80 参数梯度的实数误差证书，也没有网络 Jacobian 上界。
4. 正比较依赖固定 law/clock/fee/target 的同一数学 objective。没有校准外部生成器、条件矩、真实时钟或收益，也没有多模态真实媒体入口。
5. 候选参数确实被装载供前向验证，但没有训练更新或最终采用决定。train-only gain 记录与部署选择是两件不同的实际事件。

## 审计自身记录与交付

保存数据审计共 680,335 项通过，其中 663,162 项是逐 binary64 有限性检查；不能用这个总数暗示几十万个独立科学试验。主要接合为 archive 4,465、完整记录 673,788、精确几何/历史 529、support/H 收据 1,553。全部检查账、源码和原始输出在交付包内。

审计器本地前两次运行发现的是自身 schema 假设错误：把同进程 owner 误按一个 child 核对；把向外取整的 radius interval 误要求退化成单点。两次失败输出与当时脚本原件保留，按原源码改正后第三次保存数据检查完整通过。它们没有修改候选、原结果或接受阈值，也没有触发科学重试。局部 schema 探查的 KeyError/TypeError 和截断显示同样不作原科学错误归因。

完整原件路径为 `/dev/shm/ndu_r348_equal_v2_actual_282018_v1/peer_recovery_v1/originals/`；完整压缩原包位于同根 `artifacts/EQUAL_RADIUS_V2_COMPLETE.tar.gz`。运输每页 raw 工具对象、Root 原失败与所有审计中间稿留在私有恢复根。后续普通 ref / Library 发布由 Root 决定，本代理未写普通 ref。

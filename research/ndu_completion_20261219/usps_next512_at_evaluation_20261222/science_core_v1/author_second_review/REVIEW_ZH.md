# USPS 64×8 科学核心：作者第二次对抗性复核

## 范围与结论

固定交付索引 f5047ee8ecbff9cd5ce8f8c667678d2def0a273d（9696 B / 4a792f653c0a460f5f467f0a0b7d4f959e2a20f7e392afe6c24f8b4da2dd5f26）。这是原作者重新逐支检查，不能登记为独立 peer。Root 已独立审阅；runtime_hia 对 storage/restore/study 的另行完整阅读不由本文替代。

本轮全文语义阅读 9 个新/修订 Python，1619 行、91153 B；原依赖只复读与接合直接有关的函数，其他部分仅做原字与 import 闭包核对。完整来源、依赖、父源和索引 47 对象 437860 B 首末全文相等；32 个科学模块 298661 B 与 map 一一对应，load_order 无重名且覆盖内部依赖。两个原 collector 的 8 hunk +30/−9 正反逐字重构成立。

限定源码范围未发现新的确定正常路径阻断。16 个新案例未执行，512 三臂未执行；本文没有调用候选、exp、模型、训练或 H。另行委托的 prep v2 数据 H 已完整成功，只能关闭 cohort 转换与已知精确去重，不能充当本包 16 例或云数值资格。

## 真实正支持与奖励来源

single_law_complete.enumerate_law 的新增 at_control 仅允许 mean600 的 keep_at/omit_at。原正前沿仍由每次真正 generate 返回的各节点计数展开；每个完整正叶恰有实际返回，完整 320 位置的整数质量和为 2^208，零质量叶 image/call 为 None。fixed at 的 soft probability/compiler 不伪作实际 law：keep 另存原神经诊断；omit 不制造 feature、概率或 compiler；上游节点与实际 ctx_t 保持原字门。

holdout_at_reward 先核三臂节点、输出和费用，再引用 target/label。支持并集的 anchor 规则明确：old 正质量时用 old 实际输出；old 为零而新正时用 keep 实际输出；三臂均零时没有 anchor 或 exp。新正 TI 叶不会借用不存在的 old 输出。old/keep/omit 中实际存在的同叶图像逐字相等后，才共享图像存储和认证指数。

每个并集正叶至多一个基准 exp，完整 argument 包含真实输出字、target、label 和原 linear MAC；keep 不另算。omit 在 T/TI 实际费用恰少 288 MAC、全部其他操作差已核后，才乘共同 exp(-5 fee·288) 外包。其余路线不乘因子。共享因子全系列只生成一次、单独保存与恢复，最多 163840 个 anchor exp 加 1 因子，76800 次向外区间乘法。没有从 old=0 推出新=0，也没有生成一个新支持叶后仍沿用旧概率。

## 同一 mu 与工作账

三个评分臂使用同一 512 原 ID 顺序。每个指标先作 new−old，再对 mu_i=(511/512)u+(1/512)e_i 的全部 512 顶点折叠。moment 端点方向是候选上端−参考下端；quality/pixel/rawMAC 为精确有理差；normalized 与 raw 两门单列，并核 normalized=raw/18000。CE 用同顶点 moment ratio 的界，不把两个独立最坏值相减；无新 log。对相关指数逐行先包围可能较宽，但方向保守，不会把未决或失败改成通过。

逐 context old/keep/omit 最大正叶为 320/270/270；对应 linear MAC 上界 4029760/3304960/3261760，合 10596480，全 512 为 5425397760。全局调用上界 440320。每次 context 首次模型前一次预约 960 个原 PATH_CAPS，预模型 MAC 总帽 7125073920；原单路径全部算子仍计，不只计 MAC。原 Aux word 帽 160000 保留，ctx_t 与固定节点检查另列额度。

七个奖励 Account 的实际合计预约重算为每 context：1928 blocks、104992 record units、6918144 integer-expression units、20544 word decodes、20480 pixel terms、320 exp、520 input-hash bytes。原局部门未增大；这些是有限表达式/块额度，不是 CPU 指令或耗时。完整两臂比较另预约 12591104 表达式单位。失败的 active call、已开始/已返回 exp、未汇总工作与第一错误保留，失败成本不能自动清零。

## 保存与恢复的严格范围

begin_context 预约后、首次 forward 前，原 owner 必须独占创建并持久读回 INTENT。三真实 law 完整后写 AUDIT、SCORE，最后写 COMMIT；只有其严格 {bytes,sha256} 回执匹配后才推进 committed。AUDIT 对实际相等图像作无损共享，保留三个原 group 的序列化 pin；零质量叶仍为 None。一次只驻留一个 context 的叶图，最终只读取 SCORE 归约，不重新模型或量化。

restore_complete_prefix 是认证后纯读入函数：原始 canonical JSON、连续 ID/group、previous_commit、source/input/epoch/参数/buffer、累计预算与 actual 守恒均核。它不能替外层认证旧 H，也不能把 output_namespace 字符串当作目录排他证明。已有下一 INTENT 但无 COMMIT 的 context 不可在新云目录自动重做；COMMIT 后原 H 最终 source/epoch 门失败也不能自动升级。未持久化成功的 factor 或 active 部分必须保留外层费用，不能只恢复成功向量而隐藏既有失败。

固定 16 例覆盖旧零新正 anchor、全零、输出字不一致、omit 成本错、固定 mode 与旧 soft law 区分、partial resume、重复 begin、跨 namespace、重复 JSON key、无损 audit、错误 writer 回执与 512 合成同 mu 等边界。它们不覆盖实际文件所有权、云数值环境或完整失败下载；没有用已通过的 prep 8 或旧 27 替代。

## 云外层仍须实际接合

科学逻辑输出上限重算：每 context 8503296 B；8 行加固定报告额度 97714176 B，小于 96 MiB 仅余 2949120 B；64 个独立 8 MiB 外层报告加一次失败时，系列上界 4928372736 B。该加法不证明 Colab 单文件和 artifact 数量合同可容纳。runtime_hia 报告其已安装 private600 路线另有 4 MiB 单文件、16 private inputs/8 MiB 合计、最多 32 artifact 名限制；这些安装证据本审未独立读取。必须由该外层按真实条款做透明保真分片/打包、完整 readback 和容量预验。8 MiB AUDIT、16 MiB failure 与完整 COMMIT 前缀不能直接上传后假定成功；额外 failed H 库存照留。

云数字资格仍须绑定当前解释器/算子/加载对象、原始 word 对照和首末身份。ROG Epoch、相同权重 SHA 或账号 readiness 均不能替代。完整前缀与下一段须使用同一经批准的数值身份；actual 时间、内存、physical root、transport 和 selector/加载/非线性定价仍待原 owner 明确。本文没有扩大原预算，也没有修改冻结科学源。

数据边界保持：USPS 全 7291 行已被解码，已知模型暴露为原首 512，其他预训练/私有历史没有全域证明；固定新块仍标 real_holdout_qualified=false。所谓下一外域块不等于已证 writer-disjoint 或绝对未见 holdout。真实 512 结果未知，保留任何负结果。

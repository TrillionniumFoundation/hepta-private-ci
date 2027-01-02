# 有限终端效用参数场：源码与资格方法独立审阅

本次只读审阅未导入候选，未执行模型、参考求解、HIA、GPU 或自然任务。全文审阅的不可变 Git blobs 如下：

| 对象 | Git blob |
|---|---|
| field.py | d4db5e894663be5151ae8b1c3e6ef187658d2488 |
| oracle.py | f97ae55a6f7549aceb0dd1537ee77da31a848120 |
| rejections.py | 5a0b5fe5c9af171872a46acdfcd4076714571f52 |
| qualify.py | 984b2d0903ce1440664eb6de202bac8761b37626 |
| PROTOCOL.json | 4342df3cd91ccc812e9b31b387a7d53c9b66f129 |

结论：没有发现需要修正的具体数学、身份、解析或资格方法缺陷；支持在协议指定的单 CPU、2 GiB、180 秒边界内执行一次。失败须保留完整已完成前缀，不自动重跑。本审阅不是该新模块已经通过数值资格的声明。

## 数学与保存权重

continuation_envelope 精确求所有 (R0-u0)q+(R1-u1)(1-q)>c 的交集。正斜率更新下界，负斜率更新上界，常量不满足严格门则判空。它统一覆盖单动作、逐态支配、重复负效用及最高信息价值等于费用。所有 observe Q 使用真实邻点的最优值或终止值，未把 F-c 的上界冒充该权重。

Grid 保存完整有限内部轨道、相邻终止边界及可能额外的外部初态；空格点跳跃分支也有固定例覆盖。策略求值是连续 observe 块的精确三对角方程。全 stop 起点、严格 continue 门和单调断言与 N+1 次求值界一致，预算不足明确拒绝。

LoadedHead 读取完整持久 payload，验证源码/运行时、Task、Profile、完整轨道、每行 G<=V<=F 和 Bellman 文档的逐字节一致性。加载会做精确验证代数，但不调用策略求解。forward 只读已存 Q tuple，observe 只沿已存 child 迁移。State 身份要求 exact str，row/observation 要求 exact int；状态恢复只是结构验证，不是外部事件或历史真实性证明。

已通过 AST 定位后逐字节比较确认 strict_json、parse_ratio、canonical、ratio、require 与此前任意先验冻结源完全相同；没有再次执行解析矩阵。ASCII 解码、同编码限深、整数词长、重复键、float/nonfinite、规范 JSON 与分数宽度门因此不是未经查看的文字继承。

## 直接目标编辑

transform_objective 先完整准入父 payload，将新效用和费用交给新 Task 验证，再对每个已保存 Q 写入 alpha*Q+v(q)，最后完整准入子 payload。alpha>0 使 D'=alpha*D 和 c'=alpha*c，原包络、最优动作与 child 保持。代码实际核对新旧 Task/head 不同、action/child 不变；超输入或结果位宽拒绝。

每次成功变换包含两个 LoadedHead 准入、三个 strict_json 入口以及相应的 Profile/Task 重建；并非零计算。两个变换都用入口计数证明 solve 与 policy_evaluate 未增加。不同费用或效用是目标变化，不是同目标收益改善。

## 独立参考

oracle 不导入候选，不复用候选三对角算法。它按独立赔率表达形成先验轨道，遍历 2^N 个 stop/observe 策略，用通用 Fraction 高斯消元求解。终止动作无需再穷举，因为每状态直接取所有终端效用中的最大值逐点支配其余停止选择。

独立包络验证在非空情形检查两端 D=c、严格内部点 D>c；凹性使这足以定位开区间。空包络检查所有终端仿射交点和两端，包含分段线性最大值候选。固定格点区间两侧还核对越过完整包络。

60 个新系统为 32+8+2+16+2，两个仿射编辑各复用同一份八策略的已保存解，并在目标系统上逐一验证精确残差。因此另计 16 次残差核验、0 新求解。每次 A/rhs 在求解前留存，解在残差比较前留存；异常时保留消元 work。

## 预算与保留

十五个头中十三次编译、两次直接编辑，共 44 行、166 个保存 Q 数。所有行有 44 次 forward 与 88 次 observe 尝试；终止拒绝也计入尝试，不跳过不利分支。十五次 save/restore 是同进程结构核验，协议正确标为 0 真正 cold。

逐入口计数经独立手工复核：

| 入口 | 正例 | 全程 |
|---|---:|---:|
| Task | 34 | 61 |
| Profile | 53 | 79 |
| compile | 13 | 17 |
| grid | 32 | 46 |
| solve | 13 | 14 |
| document | 32 | 40 |
| load | 19 | 34 |
| forward | 44 | 46 |
| observe | 88 | 88 |
| state_check | 162 | 164 |
| strict_json | 36 | 53 |
| transform | 2 | 14 |
| reference_solve | 60 | 60 |

genesis/save/restore 各 15；policy_evaluate 是正例实际 trace 总数加唯一预算拒绝中的一次已返回求值。正例上界 19。41 个独立拒绝由 11 个效用输入、4 个资源、12 个 payload、12 个目标变换和 2 个父子状态身份组成；四个资源例预期 BudgetExceeded，其余 ValueError。每个拒绝后比较全部已存头与状态未变。

构造、加载、forward、observe 和所有拒绝返回都在比较前落盘；原始 stdout/stderr/EXIT 与唯一 RUN_INTENT 由外层负责。仍需按冻结门实际核对运行环境、全源和协议身份，不能用这份静态审阅替代执行记录或外部资源测量。

## 不扩大的结论

域仍为已知静态二元隐藏态、一个已校准条件 IID 观察律和有限有理终端效用。不包含未知 encoder 校准、多个继续动作、通用多模态、设备行为或生产费用。新 schema/source/runtime 不继承旧 HIA/Cell 资格；结构 State 也不提供反回退或来源认证。

# 三角色最终F32参数的严格实数law验收合同

状态：源码与身份准备，尚未执行。本包只由ROOT完整审源后唯一启动。原shared90 v2已有真实exit0与全部10产物；数值proposal不是本包的严格结论。

## 1. 固定角色与原训练事实

| 角色 | 原head | offset / bytes | 最终460字节SHA256 |
|---|---:|---:|---|
| A：mean目标建议 | 2 | 920 / 460 | 50a39d1f0b7b0027041b435026a26abb3e0d8f0270db1a810b9811dbc6c0dbda |
| B：原mean全菜单中保存数值NDU最高可行项 | 2 | 920 / 460 | 50a39d1f0b7b0027041b435026a26abb3e0d8f0270db1a810b9811dbc6c0dbda |
| C：原implicit目标建议 | 15 | 6900 / 460 | b2bf17cd52a8b8485a992f4dd801e64cfdde25cd020ac933c1aee6962091cb08 |

HEADS.f32le共12420B，SHA851c54499a4f94058f3624672fa49e20799000da82a03514597caab6f2da7600。A=B仍重复解码、lift/RNE检查、72节点和全三profile，保持三个角色。没有新候选、λ、restart、SLSQP或profile缩减。

两次SLSQP均nit80/status9/iteration limit，不能写收敛或global optimal。三者来自原保存的参数λ=1/2端点；程序准确验证seed90+λ(target90−seed90)，包括共同index3初值与原修复target。seed是0.6196145336001708的原index3数值参考，不是旧已证0.6269311477944751的v3策略，也不是Hamilton16 incumbent。

程序从原全部27记录重核保存的numeric flag及选择排序；这只确认原选择身份，不声明B在所有mean-head实数law上已证最优。任何后继真实比较均使用新有理区间。

## 2. 完整的依赖及身份链

INPUT绑定自身之外27件：正常kernel、原ZIP、shared90及两份interval理论、原proposal source/INPUT/ROOT_NORMAL和10产物、functional source/ROOT_NORMAL和5产物、既有upper/lower ROOT_NORMAL与RESULT。所有件全字SHA256/Git blob先验，正常完成前再次比对。ROOT功能验收4ac811已exit0，全5件51813B、45例、40exp与28inverse；本包只复用其已正常的相同kernel，不重跑功能例。

原ZIP16个member及各自合同SHA、完整目录、八context、72物理node、584叶、56公开group都重核。原模态顺序为text/image/audio/video。原h的1152个F32词按整数解码，逐项准确|h|≤1；原budget和mask逐字匹配。原32κ、Q32 payoff和四模态质量支持不修改。

## 3. 最终115词与共享语义

每个角色解码115个实际F32词并核box4。原舍入前90→115 midpoint lift逐动作准确重建，RNE通过相邻F32值的中点单元与最低有效位偶数独立验证；不依赖producer的RNE实现。零、subnormal、负号及精确tie均按相同规则。所有量均为准确有理数，不经binary64中间舍入。

真正的法则由最终115词对全部原22-feature行准确仿射计算，形成每角色72×5个t；全部|t|≤88。最终115→90投影也重新核，不沿用舍入前theta。64个独特public key中的8次重复alias逐角色核一致，保留共享策略和原公开条件混合。保存的NumPy预测只用于记录差值，不作为实数法则证明输入。

这证明固定原catalog上的实数共享类成员身份。它不等价于原Torch F32逐操作输出，不等价于Hamilton16/fine64执行law，也不是完整checkpoint部署。

## 4. 原约束和三个递归profile

δ固定为7737125245533627/77371252455336267181195264；γ固定为原τ/16。源码准确复核原ADMISSION三者，禁止调阈值。每角色全部32原κ和24guard分别给pass/fail/unresolved；constant text行为准确0。

使用已正常的Q128/32项/8和1平方/Q80内核。原七组inner+root完整保留；mean、recursive_mean_variance、implicit_cubic_q8over9分别评价，context只取1/8平均。不对三个profile再平均。

无论某角色质量是否通过，都执行其全部三profile。只有本角色32κ和24guard全pass才可贡献新的real-class lower；unresolved不是pass，也不是数学不可行证明。全菜单正常完成可保留某角色失败的事实，不删角色宣布通过。

## 5. 固定工作

主要内核计数为3head、216node、3240exp、103680 Taylor项、10800平方、24物理context/1752叶、96原quality/72guard、9profile cohort/576local aggregate、384端点逆/30720 midpoint/768端点符号。negative reciprocal按实际符号记录且≤2160，不预填科学结果。

外层固定1152 feature词、90原seed binary64词、270已选端点系数恒等式、345最终F32词、345 rounding cells、15 lift actions、1080共享仿射值、24 public alias重复核、27新旧candidate区间比较、3个C对A、3个A=B、3个profile gap更新。它们是具名步骤，不冒充所有整数运算总数。没有新增solver、模型、Torch、H或原项目import。

## 6. lower、upper与公平对照

保留每个profile原三个实数candidate区间及已正常证明的upper。新旧严格排序须用差区间分离；C−A<0时明确记录mean control更强，不能隐藏。A=B虽分别执行，结果须完全相同。

新lower只取旧已证lower与可行新head各下端的最大值；原upper不变。不再扣inner或root variance，不新LP。最优gap仅[0,U−best_lower]；U−某candidate区间另报，绝不当成最优gap的正下界。所有旧候选、旧lower/upper继续有效。

## 7. 资源和实际接收

工作25CPU/40wall；封装28CPU/43wall；硬CPU30/31、alarm45；单核nice≥15、线程1；512MiB；单件≤1MiB、总≤4MiB；8192-bit有理数、stdin≤16KiB。原精度和候选菜单不因失败扩充。仅导入固定kernel源码，禁止pyc，其他项目源码只读字节。

正常八件：ADMISSION.json、ROLE_A.json、ROLE_B.json、ROLE_C.json、COMPARISONS.json、RESULT.json、RECEIPT.json、MANIFEST.json。必须全新目录。ROOT须实际exit0、状态COMPLETE_THREE_ROLE_EXACT_REAL_INTERVAL_ASSESSMENT、全8件完整回读与manifest核验，再建立ROOT_NORMAL；准备或RESULT前缀均不能更新lower。任何资源、接纳、输出问题保留未知前缀，不自动重跑。

当前没有本包科学运行结果。不能预填新分数、质量pass、lower或gap；现有0.6269311477944751及原upper仍保持。

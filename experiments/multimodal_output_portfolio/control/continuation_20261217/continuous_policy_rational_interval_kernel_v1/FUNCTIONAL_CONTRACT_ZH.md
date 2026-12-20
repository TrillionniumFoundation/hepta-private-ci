# 固定功能验证合同：有理区间内核

供ROOT全文审阅后唯一启动。本件不是运行报告。只导入本包已固定字节的标准库内核；不导入原项目训练代码，不加载实际HEADS/模型，不求解LP/SLSQP，不运行H，不写Git ref。

## 1. 全45记录

| 组 | 数量 | 已知事实 |
|---|---:|---|
| Q128向外舍入 | 8 | 0、±1、正负半格点和1/2两侧；expected为准确预填端点 |
| 指数 | 5 | 两种exp0含1；exp176解析粗界；exp±3/2倒数恒等与符号 |
| softmax | 2 | 相同logit给p=q=1/5；严格递增logit给严格递增q |
| bounded node | 1 | t=(-88,-1,0,1,88)，奇对称、零点、正下界和q顺序 |
| Q80 inverse | 4 | rhs=(0,1,289/512,1/2)；准确格点根也固定80比较 |
| local R | 12 | 四种输入各三profile，确定Bernoulli、constant二阶矩、uncertain children/weights |
| 物理law | 1 | 九节点uniform q：STOP=1/5、child STOP=1/50、refine=1/100 |
| quality/guard | 1 | 准确pass/fail/unresolved及中心化guard；toy阈值明确标记 |
| 两层递归 | 3 | 非STOP payoff1、STOP0：mean=4/5、MV=19/25、implicit保留两层inverse和root variance |
| 拒绝入口 | 8 | 超域exp/tanh、四logit、零权重、负rhs、float、倒序区间 |

所有例子是功能数据，不是新原catalog或真实候选。检查通过不表示模型目标提高。

## 2. 独立期望

Q128 expected不调用同一舍入函数生成。constant payoff=1/2时s必须=1/4、variance=0，直接检测二阶矩支持错误。

rhs=0及289/512的inverse准确根为0及1/2；要求输出低端恰是该点，高端恰多1/Q80。计数和端点一起检测早停或更换格点。

两层mean/MV有闭式4/5、19/25。implicit令v=h^(-1)(1)，完整目标是h^(-1)(4v/5−v²/25)，测试通过独立h多项式在最终两端检查；不是去掉root variance。

quality例的真实margin为0、1/20、−1/20、0，raw状态须为pass、pass、fail、unresolved。δ=1/1000、γ=1/100仅为功能例；三个guard准确39/1000、−61/1000、−11/1000，不替代实际输入阈值。

非法入口必须在菜单计数增加前抛出KernelRejected，资源耗尽不能冒充预期拒绝。解析证明及源码审仍是全输入包围正确性的依据；功能测试不是自动全域证明。

## 3. 固定工作表

| 名称 | 正常完成时固定数 |
|---|---:|
| head_evaluations / head_nodes / softmax_nodes | 0 / 1 / 3 |
| tanh_calls | 5 |
| exp_menus / taylor_terms / squarings | 40 / 1280 / 89 |
| negative_reciprocals | 9 |
| physical_contexts / physical_leaves | 1 / 73 |
| quality_rows / guard_rows | 4 / 3 |
| recursive_contexts / profile_cohorts | 3 / 0 |
| local_aggregates / implicit_aggregates | 36 / 12 |
| inverse_endpoints / inverse_midpoints / inverse_bracket_checks | 28 / 2240 / 56 |

失败保存实际前缀，预期表不冒充observed。45条和全部计数均相同才可通过。

## 4. 资源和产物

CPython3.12.16、单CPU、nice≥15、线程环境1。工作25CPU/40wall；封装28CPU/43wall；硬CPU30/31、alarm45；512MiB；单件≤1MiB、总≤4MiB；8192-bit有理上限。不因失败增加精度、菜单、额度或重跑。

INPUT绑定runner和kernel的绝对路径、字节、SHA256、Git blob。导入前核完整字节，正常结束前再核；-I -B -u及sys.dont_write_bytecode禁止候选pyc写入。必须使用全新输出目录，失败不能写入已存在目录。

正常仅五件：FUNCTION_CASES.json、COUNTS.json、RESULT.json、RECEIPT.json、MANIFEST.json。MANIFEST不含自身。ROOT须实际exit0、正常终态、五件全字并独立核验，才记录通过。RESULT前缀或准备记录不是成功终态。封装失败为UNKNOWN_PUBLICATION_PREFIX；不预造ROOT_NORMAL。

## 5. 未随之关闭的门

功能通过不更新已有0.6269311477944751的lower，不缩小gap，不证明实际HEADS/F32共享仿射身份，不证明Torch/Hamilton16/fine64 law或global optimal。shared90各版本按自己的完整实际终态记录；真实三角色参数认证仍单独绑定和冻结。

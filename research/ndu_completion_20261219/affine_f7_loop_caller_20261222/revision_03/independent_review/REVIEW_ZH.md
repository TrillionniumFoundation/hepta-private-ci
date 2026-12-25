# F7 R3 固定声明 kind 映射独立静态审阅

结论：在本报告列出的源码与差分范围内，未发现确定阻断。R3 修复已发生的 ITE 内部名 `if` 与 SMT-LIB `ite` 错配，未改变原模型、循环界、七个义务、负例或资源上限。本次没有 import、AST 构造、parser、SMT、H、Native、模型、编译器、provider 或 Git 执行；静态结论不能替代 R3 实际资格。

## 1. 实际审阅范围与身份

本轮全文取得 R3 的 22 件源码/合同/清单，共 184731 B；另完整读取固定安装的 `z3consts.py` 8062 B。23 个不同文件共 192793 B 均在审阅末再次全文读取，首末文本、长度、SHA256 全部相同。清单与逐项阅读身份保存在 READ_IDENTITIES.json。
R3 根为 `/home/qian-qi/.cache/ndu-affine-f7-loop-caller-source-282018167c22-v1/revision_03`。
旧 R2 模型/入口的审阅沿用同独审根 `revision_02` 的完整报告；本轮没有重新运行旧资格，也没有重新声明旧失败为通过。

| 原件 | 字节 | SHA256 |
| --- | ---: | --- |
| SOURCE_MANIFEST.json | 2941 | ad3997ed5f9858918142a8dc04282e07f764f5c9e285dc092dfc1b9dfa1a6d60 |
| source/hia_affine_f7_dag.py | 9927 | 55789a360da361fc6fc016eca4ecaded906a54388552e5cee4bf009a0d6913e3 |
| source/run_f7.py | 15521 | a0f6f4d283c7c44b95cdd686e6968b9ce365f767074e8ea41300db8c734cf038 |
| OPERATOR_KINDS.json | 2740 | 57ef29bdea9a45a6238ae26ddf295b1583439bd29b394b4adbb4b923956b9eac |
| REVISION_03.patch | 26132 | 29b7f480e02440c2cfc344ef38a45c1dcb58e9788e6b37f607632d487b81cd01 |
| SOURCE_FREEZE.json | 2708 | c73b91fc284f6759079fc7006476d6e0eb128d33c1036c2ef838407ef4a325f9 |
| 固定 z3/z3consts.py | 8062 | 59737a55612e9bddb33f7ec4a27db9fbc880a92053fa8a88919fcc934e1f7573 |

固定常量源路径为 `/home/qian-qi/.cache/ndu-hia-z3-fixed-wheel-materialization-282018167c22-v3/run_v1/site/z3/z3consts.py`。本次只读其源码，没有导入 Z3。

## 2. 真实失败与最小差分

Root 已确认 R2 原 H `1a2a973f058-d253-1f6b0` exit1，首错 `f7 DAG unsupported operator:if`，发生于 f6 Core 公式的 inventory，parser/check 均为 0；本轮读取的 SOURCE_BINDINGS 与计划原样保留该失败及三件原结果 pin。本次没有重新查询或运行该 H。
对 REVISION_03.patch 的全部 7 个目标逐 hunk 做纯文本严格重建：14 hunks、103 增行/27 删行，全部结果等于实际新全文；不是只比较作者给出的 hash。两 Python 合计 4 hunks、20 增/17 删：dag 改 kind 选头与 profile，run 仅将 source_revision 2 改为 3。
其余 8 Python（binding/decode/reference/summary/machine/proof/receipt/qualification_cases）与先前完整读取的 R2 字节完全相同。BYTE_CHECKS.json 保存每个差分与原/新身份。这些行数是源补丁计数，不冒充未来 Git numstat。

## 3. 操作符语义与参数保留

SIMPLE 的 30 个整数键与 OPERATOR_KINDS 的 30 行逐项相同；4 个参数化 kind 也与固定常量源逐项相同。ITE 为 260，输出唯一 SMT-LIB 头 `ite`；`declaration.name()` 不再决定非原子操作语义。
有符号/无符号比较的 1041–1048 映射没有互换；按位、移位、concat、select/store 的固定值与安装 enum 相符。未列 kind 仍抛错；此表不是对任意 Z3 公式的通用打印器。
extract 仍要求两个 int 参数、0≤lo≤hi<64、单孩子；zero/sign extend 保留原 int 参数与单孩子门；const-array 仍使用原结果 Array sort。没有修改原 Bool/BV1..64/Array(BV64,BV8) 白名单、原子词、自由名字冲突门、子节点顺序或 sort 检查。
自由常量仍来自原 AST 原名字与原 sort，额外 UF/自由变量没有增加。对于参数或 sort 的任何不支持情况，程序须拒绝而非改义务。固定 enum 映射依赖原 Z3 4.15.4 binding/library 身份与 API 语义，不是对任意安装版本的保证。

## 4. 原断言与实际检查的连通性

新 helper 除选头分支与版本外的字节保持原样：同一 context、有序根、拓扑宏、fresh 名空间、原结构摘要及逐根 reconstructed.eq(original) 均保留。parse 输入不含 check-sat；保存脚本才附唯一末尾 check-sat。
未改 proof 从 helper 导入当前 SERIALIZATION_PROFILE；只有完整 parse 数量/逐根 AST 相等之后才保存脚本，再将这些 parsed AST 加到 Solver，且要求 solver.assertions() 再逐根等于原根，之后才标 started 并调用一次 check。
未改 receipt 同样导入当前 profile 和 limits，要求 parser_calls=1、parser_returned、complete、等根数量、solver_assertions_equal、原 query 长度/SHA 与保存结果。没有遗留硬编码 v2 profile 导致正常 v3 返回必拒。
这些门能拒绝错误序列化，不能凭源审证明 parser 一定返回或求解一定完成；任何不支持 kind、错参数、字节/时间/AST 门失败仍是 incomplete。

## 5. 原预算与结果边界

每查询 64 根、65536 节点、262144 边、8192 arity、256 自由常量、4096 观测深度、393280 遍历 pop、32 MiB 结构摘要输入、1 MiB 完整脚本、最多 1 parser/0 隐藏 check 均未改。query 每 token 写入前仍含末尾 check-sat 做容量门。
parse 前后 deadline 保留；没有声称 parser 内部可强制中断。原主证明 60 秒、四负例合计 40 秒、总合作截止 160 秒、H180 秒/512 MiB/CPU100、11 个 check、最终32 MiB/64文件保持。
七主查询与四负对照、成功计划 16 cases/11 queries/25 输出文件均不改；实际运行之前不能把这些计划数写成返回数或 PASS。
SOURCE_FREEZE 实际列 18 payload、176929 B，入口读取实际列表，且全部在≤32 件/单件≤65536 B 门内；冻结清单自身及发布材料使整个源码包为22件。QUALIFICATION_PLAN 的 complete_source_payload_files=18 与此相同。
PROTOCOL §7 沿用了“17件payload”一句，是非执行性说明残留；本报告按实际18件计数。入口未用17硬编码，不需为此改变冻结运行字节或放宽任何集合门。
新请求的源根、cwd、freeze SHA 和 -v3 key 一致，仍使用原固定 Python/selection。旧 V1/V2 输出不改，F8 V1/V2 不能仅换 transport 宣称已消费 R3。

## 6. 限定结论

R3 对这次真实 operator-name 拒绝作了明确且受固定 enum 约束的源修正；本轮未发现其破坏 AST 同一性、原检查顺序、实际费用/失败保存或最终 H 门。
所有真实结果仍须由 Root 的唯一资格 H 产生并完整收尾。源码修复、旧 f6 事实或此独审均不能证明 F7 已通过，更不能证明 whole-affine、公共 lowering_refinement、硬件语义或 production adoption。

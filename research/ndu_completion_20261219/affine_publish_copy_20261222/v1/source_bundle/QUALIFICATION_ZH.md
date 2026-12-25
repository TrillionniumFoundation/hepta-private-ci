# 同一实际 image 的复制窗口有限资格
## 1. 固定范围
入口为 source/run_publish_copy.py，输出仅新建本根 qualification_run_v1。
原 encoder0 affine 的六份实际输入逐字固定；不重新编译、不运行 Native、模型、旧叶子资格或旧调用资格。
只研究 f0/bPublish 的 [7959,8160) 201 字节、40 条固定指令，以及正常 REP MOVSB 的 256 字节归纳。
Core 前六个操作、四个入口槽、五个私有帧写入、三组常量和四个容量拒绝分支均核对。
本阶段不证明 caller 可达 PC 7959，不证明此前累加循环、成功标志尾部或整个 f0/affine。
条件含 immutable text、有效且与数据分离的私有帧、真实无回绕且互不重叠的两完整缓冲区、权限、无 fault/interrupt/concurrency。
这些是明确 caller/loader 前提；文件 SHA 不能证明机器映射或权限。
M 是五次私有帧写入之后、REP 之前的内存，不把私有帧写入隐去而称整个窗口内存只改 dst。
## 2. 十二个实际查询和四个有限检查
CASE_PLAN.json 完整列出 16 项及手推预期。
P01 是合法域非空的 SAT；P02–P08 是七个 UNSAT 义务；P09–P12 是四个 SAT 反例。
四反例依次去 CLD、少复制一字节、漏 source offset、明确移除原 nonalias 假设。
P12 的弱化域只用于负对照，不向正向查询添加假设或删合法输入。
P06 对自由观察地址的 Store 等式结合两点归纳假设和 256-k 秩证明全 Array；不是抽样检查。
归纳使用普通顺序 MOVSB 语义；不把 REP 视为原子发布，也不声称已验证物理 ISA。
P13 独立读取 12 个完整 SMT-LIB 脚本及 12 个结果 JSON，核完整 SHA、字节、同名、同序及 proof 逐字段相等。
P14–P16 仅在新 bytes/bytearray 上变更原 201 字节输入；实际 image 不写入。
所有期望是固定源约束和前述等式的具体结论，不把 producer 的 passed 字段当独立 oracle。
SAT model printer 文本仅诊断；manual_length_truncated 只表示自定 16384 字符截断，不保证 Z3 打印完整 valuation。
## 3. 薄入口与来源
复用原 revision_02/source/qualify_affine_leaves.py 的有界 IO、1080 文件 compiler_snapshot 和最终库存。
以新模块对象载入原 IO，设置该对象 RUN/STARTED；原 helper 文件不改，不运行其 main。
旧六个叶子模块按固定顺序加载，只复用绑定、Source API 和 QueryFiles/solver identity。
不调用任何旧叶子的 validate；新模块共 binding/model/proof/receipt 四件，另两件入口与有限案例。
新 freeze 全字节首末读；七件继承源码首末读；1080 个实际 d3 编译器文件首末完整 SHA；六实际输入首末读。
现有 Z3 4.15.4 的 selection 仅来自原实际身份；本请求不下载、不安装、不探测新的 solver。
Python 标准库、Z3 本身和被明确建模的指令语义属于可信计算基，不伪称已证明它们。
## 4. 固定预算与计量
H 计划单次 180 秒、512 MiB、CPU 100；单进程，无新增 owner、子进程或进程组。
外层所有正常收尾和 stdout 后均须通过原 160 秒 checkpoint；总 proof 60 秒，每 query 最多 20000 毫秒且受剩余总时间约束。
proof 的绑定、前后 source/solver 身份、模型构造、序列化和实际查询全在同一 60 秒区间内。
每个脚本/独立结果最多 1 MiB；原 QueryFiles 保持最多 40 件、18 MiB。成功本次只写 24 件。
每份顶层 metadata 最多 2 MiB；全输出保持最多 64 件、32 MiB。成功还要求精确 27 件，无额外文件。
outer tracked read 的原累计 256 MiB 不变；1080 compiler 每遍最多 80 MiB，两遍 160 MiB。
solver/source identity 使用原独立 bounded_read：source 每遍至多 5 MiB、binding 每遍至多 4 MiB、library 每遍至多 128 MiB，两遍至多 274 MiB。
该独立上界不冒称已纳入 outer 的 256 MiB 计数；Python/Z3 的正常导入和 OS 内存读取不被这些显式文件计数覆盖。
prefix 明确帽 16 state、256 instruction step、4096 私有 stack 字节；实际完成应为 6 state/40 step/12 frame load/5 frame store。
256 是归纳所证正常复制次数，copy_native_iterations_executed 始终为 0。
源码处理与最多 12 次 Solver.check 单列；没有隐藏 parser/solver tactic/check，也没有数值数组或 Native 调用。
## 5. 失败与最终验收
首个源码、绑定、时间、IO、求解 unknown 或预期不符均停止后续案例；当前已返回的 query、独立结果及 partial proof 保留。
普通失败仍保存 RESULT/PUBLISH_PROOF 和可形成的完整库存；没有获得结果的项保持 incomplete/not_run。
close/save/最终身份错误留 cleanup_errors，不能把先前首错覆盖成成功。
IO bootstrap 失败仅尝试原限额内紧急 RESULT；不将不完整库存称为完整。
最终 RESULT 与 OUTPUT_MANIFEST 之后实际扫描计数/字节，成功要求精确 27 件，并在 stdout flush 后再检查 160 秒门。
若末端写盘或截止再次失败，实际 H 必须非零；文件中的早先 passed 不能替代 Root 的实际 H0、双 EOF 与完整终态核收。
完整 H0 也只支持本固定窗口条件模型与归纳；whole f0、whole affine、hardware、atomic publication、生产准入全部保持 false。
## 6. 封存状态
本稿、源码及固定预期仅作审阅；未执行 import/AST/parser/SMT/H/Native/Git。
原 A/B 不变，原 d3/4e0225/installed/Final Native/此前实际资格均未修改或重跑。

# 固定 f10 完整循环模型：限定独立静态审阅

## 结论与范围

本轮在所列九件完整源码/正文范围内未发现确定阻断。
该结论是对固定 f10 模型、循环边界与证明义务的静态审阅，不是 Solver.check 的实际返回，也不替代其余入口、owner、资格例或整个 x86 语义库的独审。
审阅者没有 import、AST、SMT、Native、模型、H 进程或 Git 操作；仅完整文件读取、文字审查及本报告创建。
源目录：/home/qian-qi/.cache/ndu-affine-f10-loop-checker-source-282018167c22-v1。
清单 SOURCE_MANIFEST.json：3359 B，SHA256 0c4e9856a08f7e9d108053ca7fa31ed9b23b6ee6b1d5f2941704789566dae46f。
所审九件均完整首末读回，大小、SHA256、全文逐字相同，并与清单对应项相符。
清单列出二十个 payload；未把读取清单等同于其余十一件全部已审。

## 主体与完整性绑定

绑定固定 35798 B image 的局部区间 [19648,20076)，完整 f10 为 428 B：
43f285762ec5c7a88889f60e91fca897709f56cf6e79f17453dcea4eea873668。
其固定源函数 SHA 为 9446be229d91807674b1a0953fe12de82f153f94b552e78729cc6cd0e20cf83b。
本轮核的是代码对这些字节身份的消费，没有重新读取或执行原 image。

binding 核一个 u64 参数/返回、四个 Core block、六个操作、固定边和唯一循环状态。
frame=784 来自实际 first-encounter 变量顺序；头部 x、n 在 RBP−64、RBP−80。
变量顺序中的 v10/v11/v12 位于 v9 前，源码没有以数字排序替代实际槽布局。
decode 完整消费 428 B，分支必须指向已解码边界；仅移除 400→114 后图才须为 DAG。
固定六处分支、UD2=308、RET=427 都另行精确核对。
任何额外循环、逃出范围、未支持指令或条件都拒绝；没有为了使循环有界而删去原字节。

## 循环引理与实际模型接线

令 x0 为任意 u64。第 k 次到循环头时，目标不变量是：
x=LShR(x0,k)，n=k，0≤k≤64。
初始化 k=0；继续守卫 x≠0 蕴含 k<64，因为 LShR(x0,64)=0。
循环体移位常数 1 满足 checked count<64；更新 x'=LShR(x0,k+1)、n'=k+1≤64。
因此该加法在此路径上不发生 u64 回绕，秩 64−k 严格下降，返回值为 bit_length(x0)，含 x0=0 时返回 0。

reference 在每个 b1 保存 path 与不变量否定的合取，而不是把不变量放入假设。
machine 在 PC114 从实际两个栈槽读取 x、n，也保存对应违例公式。
这些额外观测读在 report 中单列，不冒充原机器指令。
machine 的 visited 键为 (k,PC)；仅实际 PC400→114 增加 k，迭代内其他重访仍拒绝。
分支 fork 与 fallthrough 都保存；只能删除 Z3 已化简为 false 的路径。

Core 若欲产生第 65 次回边，保留 guard 为 cutoff。
machine 在已完成 64 次回边后再次到 PC400，也保留整个当前路径为 cutoff。
cutoff 不是 return、abort 或假定不可达；它同时进入完整覆盖和循环不变量两项待证义务。
因此达到枚举上限本身不能构成成功。
本轮未执行 63 次截断负对照，也没有把其计划 SAT 写成实际结果。

## 机器语义、ABI 与七个义务

新解释器继续使用原 LeafExecutor 的内存、整数 ALU 与 CF/ZF 方法。
源码中的 D3 count 按低六位解释，count=0 保留原 flags；实际 checked-shift 分支及 UD2 路径仍解释。
RET 核返回地址、RSP、六个 callee-saved register，并读取八个 result 字节。
不允许将 private stack 的恢复问题仅以结果 word 正确替代。
本次没有重新证明被继承的通用内存/ALU/State 库；这些仍是明示可信模型依赖。

七项实际查询计划依次是：前提 SAT、内存违例 UNSAT、ABI 违例 UNSAT、完整覆盖/无 cutoff UNSAT、
Core/机器可观察差异 UNSAT、头部不变量/无 cutoff UNSAT、无 abort 且等于独立 bit_length 规格 UNSAT。
bit_length 规格由全部 64 个移位条件构成，未复用被证循环作为答案。
覆盖单独成立后，再将终态 word/abort/调用者可观察字节比较用于完整 f10。
两套模型的头部不变量并未被用作 solver assumptions；违反它们会产生必须排除的反例。

源码对每项查询先保存 SMT 字节，再记录 started/returned/result/elapsed。
unknown、超时、未返回或答案不符都会进入失败分支；成功标志仅在七项全部满足、源/solver 首末身份相同及 deadline 检查之后写入。
SAT 的 u64 witness_hex 是精确字值；diagnostic_model_text 明示可能截短，未宣称完整赋值。
receipt 核顺序、固定名字、每个 SMT 大小/SHA、七项真实返回字段、主体与否定升格字段。
receipt 是 custody 检查，不重放 solver，也不是授权凭证；它不独立证明不可信调用者自行伪造的 solver 结果。
完整成功必须仍来自已准入实际 run 及其原件绑定，不能仅提交一个序列化 report。

## 资源与尚未覆盖的范围

模型保持 Core 512 block/2048 op、machine 256 popped path/16384 step、64 backedge、4096 B 栈；
decoder 最多 128 指令，七项总 deadline 60 s，每个 query 最多 1 MiB。
这些是源码预声明拒绝门，不能写成实际已发生的计数。
本轮未读完整 run_f10、qualification_cases、原 QueryFiles/owner 的全部实现；不扩大为其真实输入/输出预算已执行通过。
未审资格入口中的所有负例，未执行任何 case，也未重做旧 18/19 查询；此前 call-capsule 结果不能代替本 f10 结果。

实际代码不可变、与可写 result/stack 分离、有效不相交存储、正确私有入口、无并发写/异步故障仍是前提。
代码哈希仅绑定解释对象，不证明真实加载页的这些前提。
该结果最多支持固定 f10 在所列 Python 模型下的完整摘要；f12 调用点组合、其余函数、整个 affine、
真实硬件 ISA、公共 lowering_refinement 和生产采用仍未由此闭合。
LOOP_INVARIANT 与 SUBJECT 中“后续机器批”是早期分批说明；当前 FULL_F10_MODEL 和六个模块已包含机器/证明源码。
它们均没有声称实际 SMT 已完成，不要求为这一历史文字再运行任何计算。

## 文件身份

完整路径、字节和 SHA256 见同目录 READ_IDENTITIES.json。
本报告、身份清单及其 manifest 可作为一个小于 499 行的独立发布组。

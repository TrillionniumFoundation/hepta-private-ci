# f12 固定有限资格与薄入口

## 唯一范围

本入口复用 R2 的原字节 IO、编译器来源快照和 QueryFiles，不创建新 owner、子进程、编译器执行或 Native 运行。仅在 Root 审阅、正常发布及实际授权后运行一次。当前状态 SOURCE ONLY，0 import/AST/SMT/Native；已冻结 A/B/C 不修改。

## 14 个固定案例

|编号|实际操作与独立预期|
|---|---|
|F01|同一 35798 字节映像与完整 f12/四调用窗口绑定；所有来源与结构门满足。|
|F02|完整 f12 条件模型五义务：地址可满足 SAT；内存、ABI、覆盖、返回/abort/外部字节差异各 UNSAT。|
|F03|逐读五条 SMT-LIB 和五个独立结果 JSON，核实际答案、完整 callee 来源和条件回执。|
|F04|完整 image 改一字节，必须在原整体 SHA 门拒绝。|
|F05|第一 E8 的 rel32 加一；原完整 decoder 必须拒绝目标不在固定四调用表。|
|F06|删除原 f10 一条查询，完整 23 件原库存门必须拒绝。|
|F07|原 f10 一条查询改变一字节，原 manifest 的逐件 SHA 门必须拒绝。|
|F08|删除新五义务中的最后一项，完整五项门必须拒绝。|
|F09|删去 immutable/disjoint 条件，回执必须拒绝。|
|F10|将 whole-affine 字段改为 true，回执必须拒绝。|
|F11|仅内存中的错误机器模型把首个 f10 参数槽从 v2 改读 v1；任意一致 callee 函数允许两输入不同，差异查询必须实际 SAT。|
|F12|仅错误模型将 E8 返回字翻转最低位；正常调用路径存在，精确 continuation ABI 查询必须实际 SAT。|
|F13|仅错误模型在 abort 时翻转外部结果首字节；原 Core abort 不写该字节，差异查询必须实际 SAT。|
|F14|仅错误模型在 callee 正常结果写入时翻转 RBX 最低位；保留寄存器 ABI 查询必须实际 SAT。|

四反例改变的是各自新实例/列表，不改任何生产模块或文件，也不执行错误 image。预期来自明确被破坏的语义条件；不能用 producer 的 passed 作为 oracle。UF 的任意性是条件组合证明的量词，不是声称 f10 可以真实任意返回。完整成功恰 9 次新 Solver.check：5 SAT、4 UNSAT；原叶子与 f10 的 25 次查询重跑数为零。

## 固定资源与实际账本

H 请求 180 秒、512 MiB、CPU 100%；唯一主证明总 60 秒，四错误模型共享 20 秒，其余原入口 160 秒含最终 stdout 后检查。H 的硬停止/终态/两流由 Root 读取。没有延长、改 key 重试或自动重跑。

每次模型沿固定上限：Core 1024 展开块/8192 操作、机器 512 路径状态/65536 指令步、summary 1024 应用。1 主模型+4反例最多五组，逐组保存实际计数，失败前没有构造出的计数保留 null。反例 mutation 次数另列，不能算作原机器指令。subject 四静态调用不等同于符号路径的动态应用次数。

每个 query/result 文件 1 MiB；主五对加反例四对最多 18 MiB，F12_PROOF/RESULT/MANIFEST 各 2 MiB，所以实际可写上界 24 MiB，小于保留的 32 MiB 输出门。成功最终集合恰 21 件，含所有元数据；失败保留已写原件及 partial，不强补成功集合。现有 QueryFiles 每目录 40 件/18 MiB 的局部门仍保留。

原 read 统一累计上限 256 MiB：1080 compiler 源两遍各不超过 80 MiB；新源最多 32×64 KiB 两遍、九继承源两遍、六输入两遍、56 旧证据两遍、实际 query custody 与最终两遍库存都计入。完整库存两遍最多 48 MiB；正常闭合理论预留小于 256 MiB。源身份函数另最多 2×5 MiB，solver 身份 3×(4+128) MiB，bootstrap 19059 B，独立读取上限总计小于 663 MiB；这些不同计量域明确分列，不伪称全在 read 账本。

## 结束与权限

首错不被后续保存/首末检查错误覆盖；后者追加 cleanup_errors，并取消 passed。退出前检查真实最终库存，stdout flush 后再次检查截止。预结果 elapsed 与 io 是较早快照；最终 stdout 单列较晚窗口，不相加。任何普通 H 非零、未完整流、未确认终态都不能用 RESULT.passed 代替。

入口不更新原 hia_safe_core 的公开 profile，不签发 lowering_refinement，不验证 loader/hardware 代码隔离，也不证明 public caller 可达性、f8/f13 或完整 affine。所有旧文件与已发布结果保持原字节。

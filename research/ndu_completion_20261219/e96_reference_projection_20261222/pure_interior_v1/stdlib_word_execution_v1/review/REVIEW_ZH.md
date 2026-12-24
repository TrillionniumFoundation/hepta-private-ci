# 纯内点标准库字值入口：独立源码复核

## 结论和实际范围

未在本次限定源码范围内发现确定阻断。新入口明确更换为独立的 158 文件标准库运行合同，未把 /usr/bin/python3.14 代入旧 venv/NumPy 门并宣称环境相同；原数学、四业务模块和纯内点字值选择规则保持。
当前候选 16 件 / 91,790 B 全文已读；另全文读取旧 entry/MF/四业务模块、旧输出器、Book/gate 与固定 runtime profile 共 10 件。本轮共 26 件 / 199,316 B 首末各完整读取，size/SHA256/text/EOF 全同。
本审没有执行候选/import/AST/矩阵解析/字值形成/资格/H/Git/安装/模型/AD/LP/exp-log，没有读取 .hepta 控制载荷，也未实际逐项检查 158 个系统文件或查询旧 H 状态。固定 profile 的内容已读，不等于新运行环境已通过。
候选根：/home/qian-qi/.cache/ndu-e96-pure-interior-source-282018167c22-v1/stdlib_word_execution_review_v1
SOURCE_MANIFEST.json：2207 B / a369067f7f610db0bb1b61c3d5d9f1e93fb459beb5554cbc61b6ade2a92984ee。

## 1. 真实差分与业务不变

SOURCE_DELTA.patch 从已读原件精确重建两源：entry 11 hunks、+39/−34；e96_io 3 hunks、+3/−7。全部上下文、位置、hunk 行数和最终全文一致。
新 word_stdlib_runtime.py 为明确新增模块。旧四模块 word_saved_calls / word_lineage / vertex_matrix_io / word_matrix_study 本轮也全文回读，均与前次独审 pins 相同；旧 pure/dyadic/word/strict_slots 数学核沿用此前限定审阅，没有重新计算。
新 entry 的改变集中在独立 ROOT/key/AUTH、标准库 profile、import 路径、Runtime 前后检查及结果 schema；仍读取原 19 输入，三份原 interior 提案与原 numeric H/完整产品谱系不换。
新 alpha=0 三检查、先保存并读回再消费、最多 6 prepare+24 form+24独立 verify 保持；不把旧 mixed-check 作为 alpha=0 有效证明。非正或未认证的参考检查仍使该 seed 的八槽 not_run；异常、位帽、截止时间或保存失败仍 incomplete。
完成状态仍按实际 positive_seed_count=n 给 3+18n API、12+18n 个完整输出，0≤n≤3；57 API/66 件只是最大完整路径，file cap 仍 68。字值阶段完成不能冒充实际模型五门、鲁棒目标或全局优化通过。
原 12 outcome / 19 API 资格 H/RESULT 仍严格读取、核固定身份与原 source；返回 scope 明确只覆盖不变数学核，不称新 stdlib 调用器已经过该资格。

## 2. source flatten 到模块白名单

source() 对十个固定根逐个读 manifest，做精确业务文件集合/允许的零字节控制名称元数据检查，再将每个实际完整字节 pin 以绝对路径放入 business_files；直接依赖同样全读加入。未知业务文件、未知目录和未列控制名称仍拒绝。
Runtime 接收的确是 before["business_files"]，allowed 只由固定 runtime["files"] 与该字典中 .py 路径组成；没有把整个可写目录或任意 sys.path 当白名单。
新 sys.path 明确包含新 ROOT、固定旧四业务源根、原数学/辅助根和 /usr/lib/python3.14、lib-dynload；旧 site-packages 和旧 driver 输出目录从可导入路径移除。旧 e96_io.py 仅作为固定字节来源被读，不经其 NumPy import。
模块检查核 sys.path 精确相同、无 sitecustomize/usercustomize，并逐个将实际 __file__（含 pyc 对应源码）正规化到上述逐文件集合。NumPy、Torch、模型及 numeric_vertex_proposal/work 明确禁止。
入口 bootstrap 仍从已核字节 compile 两个固定 helper；本审全文读 gate，确认新路径只调用 publication，不调用旧 runtime()/modules()。它的顶层无 NumPy import，未 monkeypatch 旧 gate。

## 3. 显式 158 文件运行合同

固定 RUNTIME_BINDINGS.json 为 27,507 B / 990268d3a715d13303127cdc29367a21e3afb6831ece3e76ae5635d16defd50e，实际清单 158 项、单遍 30,395,828 B，最大单件 7,477,160 B，均低于新 snapshot 的单件 16 MiB 读取限额。
Runtime 要求 CPython 3.14.4、/usr/bin/python3.14 本身规范路径、little endian、-I -S -B、无优化、精确新 pycache prefix 且开始时不存在。新 AUTH 独立绑定该 profile；没有宣称原 venv/NumPy 身份仍成立。
每次 snapshot 全读并核 158 项 size/SHA，再核实际已加载模块；文件映射单独从 /proc/self/maps 有界完整读到 EOF，拒绝 deleted、未知或无法正规化的绝对文件映射。返回的文件身份用于前后相等门，模块/映射记录另外保存，不伪称两个运行时观察集合天然相同。
maps 每遍累计请求≤1 MiB+1、返回≤1 MiB，逐块 checkpoint，严格 UTF-8、末尾换行和明确 EOF。读返回后立即登记实际字节；close 独立记录，既有主错不被 close 错覆盖。
构造 Runtime 时从原 Book 512 MiB/4000 预留两文件读取及 2,097,154 B；普通读取因此是 534,773,758 B/3998，maps 分账在相同总帽内。没有把失败读字节抹去，也没有提升原资源上限。
此合同在新真实执行中可能因任何未列模块/映射或系统字节变化拒绝；源审并未把当前尚未观察的运行库覆盖写成成功。

## 4. 输出、预算和失败保存

e96_io 的 Sink、JSON/gzip append、flush/fsync、close、压缩/未压缩上限和错误锁存全部逐字保持。唯一 NumPy 用途原为 arrays；新源删除该 import，ARRAY_BYTES=0，arrays 无条件抛出 NPZ_output_forbidden_in_stdlib_word_stage 并锁存错误。
沿已审 WordCalls/Calls/LPOutput 调用链，这个阶段只写 JSON/gzip；即使错误调用 arrays 也拒绝，不能静默生成或跳过 NPZ。没有新增压缩算法、参数、rounding 或模型求值。
输入 ReadSet 保持 19 件、首末 38 读、124,797,928 B、128 MiB 帽；十个 gzip replay、逐流数据与 EOF 费用、原 Fraction/direct integer 32768 返回位帽和 API cap 不变。新系统读取两遍合计 60,791,656 B，属于 Book 分账。
新 entry 保持工作 840 秒、收尾 880 秒、H 模板 900 秒/4 GiB/CPU100；输出 192 MiB/68 文件、metadata 8 MiB，原 close 错误及 primary/cleanup 分离、原输入/源/运行库末核、全输出完整读回、最终库存、stdout flush 后 deadline 均保留。
stdout.explicit_read_bytes 依原范围只计 Book+ReadSet；文档明确 bootstrap 与 maps 在 RESULT.bootstrap/stdlib_runtime_audit 分列。评估总 I/O 必须合并，不能把 stdout 单字段称作全部读取。压缩内部/导入等范围也未冒称注册标量工作。
若收尾失败，已保存 RESULT 的 passed 快照不能替代原 actual_H_terminal_required=true 门；最终成功仍需真实 H 和完整 EOF/持久终态，本审无实际执行结果。

## 5. 发布/授权和历史边界

AUTH 模板的实际发布字段及授权布尔仍为占位/false，不能直接当准入成功；新入口要求 Root 给新源、旧业务源、数学源及 stdlib 来源的真实 publication 绑定和精确 AUTH SHA。
请求固定新结果根/新 key，采用 /usr/bin/python3.14 -I -S -B -X pycache_prefix=新根/pycache；原缺失 venv 的 H127/key 不重放。
SOURCE_BINDINGS 仅按 Root 报告保留 ENOENT/127 与原观测；未取得的 output_complete/output_durable 为 null。本审没有独立查询它们，亦未从 0B 流推得程序执行成功。
三个发布组完整文本分别 485/299/223 行，各小于 500；16 件清单 size/SHA/行数与本轮完整读取一致。没有任何 Git 写入。
本新 stdlib 结果只适用于保存字值流程，不放行尚缺的模型 Torch/NumPy 环境、未来端点或 F8。详细读取身份及精确差分记录见 READ_IDENTITIES.json。

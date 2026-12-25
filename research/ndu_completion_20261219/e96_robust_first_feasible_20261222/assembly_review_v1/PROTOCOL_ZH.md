# 鲁棒 first-feasible：固定字节装配与实际派发接线
## 当前范围
本包仅保存源码、固定来源映射和待派发请求。它没有运行装配、metadata、32 例资格、科学子进程或模型。Root 是唯一实际派发和 Git 发布者。
MATERIALIZATION_MAP.json 逐项固定 133 个 canonical relative、来源绝对路径、长度和完整 SHA-256；合计 1048491 B，5 个目录。原来源、旧失败、原 10 槽结果和已闭合诊断均保持原件。
metadata 后生成 execution/RUNTIME_EXTRA.json 与 SOURCE_FREEZE.json，完整冻结树为 135 件；SOURCE_FREEZE.files 应为另外 134 件。不得复制旧 runtime-extra 充当当前 metadata 观察。
## 装配入口与不变身份
唯一新入口 assemble_successor.py 以已核原 5778 B metadata byte helper 的完整字节载入 Book/inventory；没有 scientific source 导入、数组解码、候选函数调用或 AST 资格。
source_AST_calls=0 表示没有调用 AST 资格/解析入口；这个字节装配器仍以 Python compile/exec 载入固定 metadata helper，不声称解释器无需解析代码。
入口要求 -I -S -B、未优化，以及全新的 frozen、assembly 输出和 SOURCE_PLAN 路径。来源文件、全部新拷贝、map、入口、旧 freeze 与 helper 都按固定字节核对；最后再次逐源/逐拷贝回读。
源 SOURCE_BINDINGS.json 仍为原实际模型输入绑定。full_contract_v1/SOURCE_BINDINGS.json 是交付说明，不能覆盖该 canonical 文件。
映射只把同一来源身份复制到 canonical relative；Git 路径复用与完整 normal-ref/blob 验证由 Root 记录，映射不会声称未来提交已存在。
## 有限费用与失败
Book 完整成功路径 407 次读取，上界 4332793 B，固定帽 768 次/32 MiB。初始固定 helper 读取与最终两 artifact 全文回读另列，不冒充已计入 Book。
写入完整源、最多 1 MiB SOURCE_PLAN、最多 4 MiB 两结果的总上界 6291371 B，仍受原定 8 MiB 字节装配帽；普通文件、单链接、O_EXCL/O_NOFOLLOW、完整写入、fsync 与 close 失败门保留。
每次实际 os.write 返回字节均先登记；读写异常保留主错误和独立清理失败。45 秒研究/55 秒最终返回门、H 60 秒/256 MiB/CPU100；没有续预算或自动重试。
RESULT 的读写账本明确在 RESULT/MANIFEST 写入前取快照；最终 stdout 给全部写入字节和尝试数。两个 artifact 在保存后逐字回读，并在 stdout flush 后再核期限。
最终保存/回读/期限失败时 H 必须非零，即使更早保存的 RESULT.passed 为 true，也不能作为成功。Root 必须核实际 H、完整 stdout/stderr 与两 EOF。
## metadata、资格与 publication
后续仍用固定 prepare_identity、bootstrap、runtime/profile 和 owner；仅此前 full_contract 已审的新 135 件数量及鲁棒入口接线生效，旧物理 2400/2640/2990/3000 秒、2 GiB、CPU200、4 GiB 门不变。
metadata 是单独实际请求，不能把字节装配 H0 当 metadata H0；它对原 runtime/current runtime-extra、上游输入以及完整树作首末核对，且不导入 Torch/NumPy。
新 32 例必须在这次完整 SOURCE_FREEZE 下实际完成；旧 115/20/12、旧 10 例和已发布资格源码均不能替代该 H。资格包含合成替身，不能据此声称物理 RNG 非干扰或实际模型成功。
PUBLICATION.proposed.json 全部未来通过值为空或 false。Root 在正常 branch 完整 135 件 content/blob 回读后填 commit/files/freeze/actual_ref，并把新 32 例真实 RESULT pin 与精确八字段 H 投影写入 robust_qualification。
H 投影仅 job_id、request_digest、整数 exit_code、complete、durable、terminal_confirmed、stdout_eof、stderr_eof。任一未闭合不得伪填；输出字节数和无 timeout/cancel 仍由 Root 保存完整实际 H 原件。
新预检与 science 均消费同一实际 publication receipt 的完整 SHA。receipt 在冻结树外，不能靠改冻源填未来 H。
## 实际出口
旧 10 槽只消费原数值/原五门/诊断，仍按其原 k-major 位置进入新九门选择；原 cheap 失败的 CE/鲁棒 root 保留 None。最多只计算原未运行的 14 槽，实际九门全部 true 才停止对应 seed。
三个外部 origin 必须完整来源/参数与 buffer/状态/联合行/26 数组/历史 RNG/可达调用闭包核实后进入 ready；不允许失败后新起 baseline 重算。当前每 hit 的复制、读盘、行计算与必要 CE 均重新计费。
原五门、均匀 root Armijo full96 p/4 和新同污染权重四门分别保存；没有把条件 CE 均值换成 root，没有把旧均值接受当鲁棒接受。
父端仍独立重折叠完整保存值、外部 origin、逐字模型恢复和新增四门；零新反向、零新 LP、零 USPS、零自动采用。
REQUESTS.proposed.json 给精确 argv 和 Root 待填字段；所有 future placeholder 都是阻断值。不得用上一次 output/key 或失败目录替换新路径。

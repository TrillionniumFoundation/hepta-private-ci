# 可离线运行的事实子体与 HIA 物理改权

本目录给出一份**可以直接加载的子体权重** [guard.weights.json](guard.weights.json)，以及[原版](house.weights.json)。无需准备问答数据就能对给定事实进行英文查询、用限定句式做中文查询、增加事务、撤回、分裂与保留不同答案。输出始终为假设或拒绝。父版和子版均不授予设备权限。查询仅处理有更新参与的二至四跳关系。七轨闹钟、表格与运动指令经相同 JSON 入口分派给已有的 seed 进程。

## 直接运行

使用 Linux x86-64、Python 3.12、NumPy、GNU ld。含 seed 的完整复验另需 SciPy、Pillow、cc、时区库。先从 [原生依赖说明](../action_native/README_ZH.md) 准备 75 项固定依赖；若已有对应目录可复用。假设在本目录且有完整研究检出及固定的 Q24 HIA 三文件，执行以下命令。准备依赖之后均可离线运行。

~~~sh
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
w=$(mktemp -d)
python3 -I -B ../action_native/prepare.py "$w/deps"
python3 -I -B pack_port.py "$w/house" "$w/deps" guard.weights.json
python3 -I -B check.py "$w/house" | cmp - INTERFACE.json
(
 cd "$w/house"
 unset HEPTA_REPO_ROOT PYTHONPATH
 python3 -I -B engine/fact_port/serve.py deps model.json e9125f85a5cb03d66be634afcf169c990a112ceefd2df8b5f86d7c8fc576dc01 <<'END'
{"op":"query","lane":"parent","text":"「青禾手册」的作者的雇主的首席执行官是谁？"}
{"op":"query","lane":"parent","text":"Who is the CEO of Arin Field?"}
{"op":"query","lane":"parent","text":"Which currency is used in the country of the headquarters of the developer of Cloud Recorder?"}
{"op":"seed","input":{"text":"jump after walk twice"}}
{"op":"cue","input":{"text":"设置闹钟 2028-02-29 08:16","timezone":"UTC"}}
END
)
~~~

前三问的预期结果为宁知松、拒答、Silver Mark。第二个问题没有提到雇主，原版却会自行补出这一跳。第四个输出为先走两次再跳。最后一问返回七个轨道摘要，op 换成 tracks 可取 base64 载荷。轨道只表达设定草稿。没有真正设置闹钟。

[进程测试](check.py)完成 149 次 JSON 请求。两个后代初始共享父版。在子体内给同一地址追加不同目标时出现冲突，撤掉原事务后能读出新目标。分出下一代，子体再撤回两次，父子回到原始权重，下一代仍记住新目标。另有 12 组自拟新名称和双语问题，都在写入后答对，撤销后不可答，旁支不受影响。最后撤光一个旁支的七组事务，再逆向恢复，序号增加 14，权重逐字节相同。两轮对话摘要和各个轨道均相同，详见 [INTERFACE.json](INTERFACE.json)。这些是构造性例子，没有评估开放语言的准确性。

## 协议和限制

- [入口](serve.py)按行接收 UTF-8 JSON，每行不超过 1 MiB，最多 8,192 行。state 携带 lane。fork 还需 name 和 expected。查询用 query、text 和可选的 expected。add 传 group，例如一到四个 [主体, P关系号, 目标] 三元组组成的数组。drop 传从零开始的当前事务 index。undo 回退本分支上次写入。写操作必须带请求目标分支的当前 expected，对应 state 返回的完整 id 和 epoch 对象。parent 在接口内只读。标识和序号用于同一个进程内的比较，不能证明请求来源。
- 词法由[已有提示](../fact_path/cues.txt)及[关系约束](../fact_scope/clauses.txt)确定。中文仅接受「主体」和 2 到 4 项“的关系”加结尾问法，支持[固定的 11 类词](kernel.py)。中文先编译成英文关系提示，再逐项核对程序及原主体。没有泛用翻译或任意中文分词。英语仍可能误配。一个输入最多 96 个词元、8 个定位点，另有路径和枚举上限。无更新时整路失效。按完全相同的关系程序能到达不同终点时拒绝，这仍未解决含糊问法和缺少真正目标的问题。
- 事务是候选修改组，同组共同生效，不能把不同候选任意拼在一起。去掉某个事务会改变余下编号。64 位列交集、边读取和语言匹配用原生 HIA。宿主负责查词、构图、路径搜索与版本管理。修改时重构词典和图，能改变旧名称的遮挡、别名与规范显示，无法保证所有旧答保持。历史上限为每分支 32 次未回退更新，最多 8 个分支。不同生存期之间不会迁移日志。此入口供受控本机运行，没有为外部高并发服务做资源保证。
- [打包器](pack_port.py)将 193 件固定输入另加清单写入新目录。模型以 UTF-8 名称向量、数值 COO 先验、事务内数值列和一个 base64 原始 F32 矩阵表示。模型本身不包含问句、答案索引、原始证据链或评分回执。包内为兼容上游导入关系带有若干数据读取及计分函数定义，不带评测数据，也不在推理时调用这些函数。已在独立目录和进程测试，不是文件系统权限隔离。模型 id 仅标识数值和词表内容，程序及依赖另核 manifest。示例模型 11,590 字节，含 22 个词、13 个先验地址、7 个候选组。
- [手工样例](house.json)完全虚构。可按该结构替换。输入是 prior 数组和 groups 数组，每组非空且最多四个不同地址。关系表示为 P 跟正十进制数，与现有关系词典匹配。使用 build.py 编译，再用 project.py 调整头，使用打印的 deployed 摘要启动。自定义关系编号如无查词提示就不会具备相应语言理解。

## 物理改权及撤销

用 [HIA v9 编辑器](project.py)读取已提交的 8,192 字节浮点矩阵。从两个事件定义 16 行、128 列。首拍行号最低位表示完整写入见证，次拍列号的第 2 位（最低为第 0 位）表示出现了互不重叠、覆盖所有跳的词面提示。旧头的正值仅在两位都为一时保留。每列将其他正值的位作为异或差量传给 HIA，程序重算浮点系数。改写 34 列、260 个二元决定、2,176 个物理字节。四版各重算 2,048 个决定并抽查真实双拍读出，原版和撤销版相同，再编辑与首次改写相同。另一个库未变化。最终 [kernel.py](kernel.py) 用两拍物理读出判断，不再用宿主的布尔公式直接决定拒答。

~~~sh
python3 -I -B build.py house.json "$w/base"
cmp "$w/base" house.weights.json
python3 -I -B project.py "$w/deps" "$w/base" "$w/child" | cmp - HOUSE.json
cmp "$w/child" guard.weights.json
~~~

## 还原公开时间题的研究版本

[名称实验](../fact_names/README_ZH.md)原结果已知。补写和改门都属于事后研究。用之前的 channels、time_raw、names 作准备。只在编译时从公开问句提取名称，每次推理仅读入一条问题和同一模型。按名称假设的权重可能出错，不做真实个人属性或当前事实服务。为避免直接再发布这些关联，提供确定性编译和数值摘要。首轮入口发现 32 个问题首尾带空格，实际按既有分词前先去首尾空白。没有删题。

~~~sh
python3 -I -B build.py "$w/channels" "$w/p"
python3 -I -B project.py "$w/deps" "$w/p" "$w/c" | cmp - NAMES.json
tool="$PWD"
for lane in p c
do
 python3 -I -B pack_port.py "$w/build_$lane" "$w/deps" "$w/$lane"
 hash=$(sha256sum "$w/$lane" | cut -d' ' -f1)
 (cd "$w/build_$lane" && unset HEPTA_REPO_ROOT PYTHONPATH && python3 -I -B "$tool/trace.py" "$hash" < "$w/channels/questions.json") > "$w/$lane.trace"
done
python3 -I -B grade.py "$w/time_raw" "$w/names" "$w/p.trace" "$w/c.trace" | cmp - RESULTS.json
~~~

这两个版本各 152,185 字节，4,138 个词和实体、5,114 个先验地址，含 96 个更新组。每个版本只有 59 种不同事件对被问到，按事件对缓存第一次实际 F32 读出。两轮各自组包并核对整条输出流。程序重建原版全部 5,604 个问题的答复或拒绝，逐项与上轮相同。改权前 2,618 对、383 错，改后 2,530 对、240 错。净效用从 1,086 升至 1,570，仍低于只加国别关系的 1,791。组内冲突检查对本面板没有新增影响。这个结果和上轮 span 在本批同分，未证明在新来源也能获益。问题未见、角色长期复用、读出完整性与外部动作需要分别评测。

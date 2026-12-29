# 固定8组纯资格与后续接线边界

## 当前状态

仅源码/静态准备；实际请求0、运行0、目标/媒体/embedding新读0、codec/model/native/encoder调用0、optimizer0、H/Git0。不要把下面的expected写成actual。新包不覆盖任何已发表source、原SSE/Direct结果、N7或N4。

## A. 根可唯一启动的下一小实验

入口：`source/run_once.py ROOT EXPECTED_SOURCE_MANIFEST_SHA OUTPUT_ABSOLUTE`。输出目录必须不存在，父目录已存在；root负责环境/目录/唯一启动。整个实验仅导入`qualify_lower`与`lower_math`和标准库，不导入NumPy、旧模型、codec、native或任何target reader。

固定8个语义组、33个命名请求、25个完整成功返回、8个预期拒绝。它们是同一次资格的语义组，不是8次模型实验。

|组|固定目的|命名请求数|
|---|---|---:|
|Q01|两missing字节、完整94类；精确分支VJP与有理中心差分、Levenshtein替换上界|3|
|Q02|下界严格提高但错误winner/硬文本质量不动的反例|2|
|Q03|硬argmax tie可不影响surrogate普通导数；competitor tie与hinge0明确拒绝VJP|5|
|Q04|RGB半格、PCM目标−32768、video半格的原整数误差上界|3|
|Q05|数值二次界精确梯度与有理中心差分|3|
|Q06|原joint min权重、min tie、合法严格负raw截断、floor0拒绝|6|
|Q07|same-extent绑定；拒绝长度/visible/非ASCII错配和float代替Fraction|5|
|Q08|完整四模态下界与独立整数nearest-even/byte Levenshtein参考的关系|6|

所有请求先create-only写入/fsync/完整读回。候选return或failure先保存，再检查。每组的完整输入和观察/检查值先保存再assert。第一非预期失败即停，不换尺度、节点、方向或输入，也不重跑。`RESULT.passed`包含最终计数门；归档返回失败时最终receipt不能写passed。实际归档、全部成员EOF/CRC/字节比较和sources-after会由此runner留存，根仍须独立读回。

资源上限：单进程CPU soft40/hard45秒，AS256MiB；数学wall40秒，封口wall15秒；单记录2MiB、总raw16MiB、ZIP24MiB，总预留48MiB，启动时实际空闲磁盘至少64MiB。stdout仅一次小JSON，不超过2048B。root的外层正常作业可给60秒，但不能降低源码里的门以适应当前磁盘。当前作者环境空闲空间不足该门，且未试运行。资源上限不是实际耗时保证。

语义JSON显式保留Fraction、tuple、bytes与binary64位字；JSON list不冒充原tuple。资格中唯一UTF8处理/编辑距离都是合成短字符串的标准库/整数运算。没有真实音频生成或读取。Q08数值reference自行固定原N/D/a/b常数，不调用待检numeric bound内部公式；其原码舍入是exact rational nearest-even，IEEE表达式误差另由源码与理论证明。

## B. 本包已经实现的live接口

1. `lower_binding.build_bindings`消费旧完整baseline及已经释放的development return，原table/corruption/emission检查仍在；新标签是全部input-only缺失位置，冻结一次。
2. `LowerTerminal.evaluate/provider`返回原ABI的4个完整output arrays cotangent及exact Fraction value。每次5个内部math调用（text、3numeric、joint）分别request/return durable；最终完整provider return由原live/Direct入口保存，再检查kind。boundary kind必须拒绝。
3. `lower_live_port.joint_one_step`复用原full forward/reverse和原block-normalized step1/16；8LINEARIZE+8VJP、18terminal provider，9个terminal/row。
4. `direct_one_step`复用原固定mask15 forward/reverse；2terminal provider、8actuator reverse、0native。它独立计算8块梯度，3控制块原字冻结。
5. `admit_direct_export`将joint已冻结的下界definition接到Direct。Direct仍先完成其128payload seal，再通过原已准入cache复用旧development目标；新definition与这个target return逐字/结构核对，不重拟合。old SSE terminal export仍作为原来源证据，不伪称新目标是旧目标。

这些函数不启动进程、打开新目标、自动选择模型或接管外层retention。原依赖的完整source/normal/归档/环境准入必须由原有正常执行wrapper兑现。DEPENDENCIES记录确切源，不能在import路径上换入同名改写模块。

## C. 固定的后续单步development比较设计（本轮不启动）

新source/profile需另立outer manifest和实际binding；不直接修改旧`run_supervised_once.py`或`run_direct_once.py`。两臂都从B2 shared BEFORE同58数组/同新11词开始，固定两development输入、原费用、旧23/kernel、eta4/beta及原support。

Joint：新before硬表192payload→冻结新lower定义→一次full lower VJP→一次原1/16 proposal→完整after硬表192payload→after lower forward。Direct：自己的before硬表128payload→同一冻结lower定义→自己的static15 VJP/一次1/16 proposal→自己的after硬表128payload→after lower forward。两者不共享after权重或梯度。原输入准入8个public decode也必须计数，不能写整个任务decode0。新的私有目标源读取为0只能在旧目标export/cache完整准入成立后说；历史已发生目标读取不被抹去。

不加新的参数FD大矩阵来重复旧17点vector资格。本新小实验检查终端精确分支VJP；保留已有native/vector/全11块资格作为条件依赖。若首轮live遇branch拒绝、全零方向、old fee不一致、实际rho/kappa/A或条件law词变化，则保存负结果并结束，不能自动切另一目标、加步数或换FD方向。若根另要求一次新的全参数FD，须在START前另封完整预算；本轮没有把它虚列为已经运行。

上述最小两臂总hard payload640（Joint384+Direct256），全是训练目标已曝光后的development输出。Joint hard before/after各8LINEARIZE、lower before/after各8LINEARIZE，共32LINEARIZE+8VJP；Direct为0native。Lower provider共40次（Joint36+Direct4），内部bound调用200次，内部请求/返回400个durable事件，另完整provider原返回40个。这些是数学路径计数；outer/full model named calls、native握手、原input decode、targets cache、完整typed大图/归档另计，不能以这张表替代实际returned/durable账。

旧单臂1100秒work、1150/1200CPU、2GiBAS、raw8GiB/ZIP2GiB的上限不能自动认证新增Fraction return后的两臂资源。本包没有完成新的live outer total-byte/资源/正常启动闭包，因此 **下一可直接启动的入口仅A节纯资格**；B/C是已实现的live callable与固定后续实验合同。封新的live outer时须累计新增保全成本，不能拿pure压缩比或旧运行时间直接认定云CPU600/art96MiB可用。

## D. 更新验收

主验收仍是原实际hard before/after完整评分。报告lower、hard recursive NDU、external CE、fixedstatic15 Direct和posthoc16mask诊断各自身份，不把不同指标相减称同目标gain。新hard输出不变或目标不升时也保留为成功执行但负收益，不自动adopt。任何严格正gain结论需要同reference/fee/law/box及可信数值误差；lower改善本身不构成验收。

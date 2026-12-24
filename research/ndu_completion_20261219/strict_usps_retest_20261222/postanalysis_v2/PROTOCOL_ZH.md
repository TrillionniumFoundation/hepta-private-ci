# 固定三个严格候选的 USPS 根级区间后分析

## 当前身份

本包为 SOURCE ONLY。四个新模块尚未 import、执行或资格测试；未执行任何新 exp/log、模型、梯度、LP或USPS解码。
原科学来源仍为严格训练 H `1a2a69c1e46-d253-18aff` 的失败记录与独立 retained H `1a2a6c99788-d253-190fa` 的成功闭合记录。
固定候选为7103/k4、8207/k5、9301/k4；全部三个都必须消费全部2007行。
新CPU恢复metadata已经由Root实际通过，SOURCE_FREEZE为8087字节/`50f4e9a44b1223f3f48e6ccac1e3e788924bddd677adad4be711dc2a79176f7c`，49条payload加自身共50件。
本包仍需要新的外部分布科学H0、实际普通ref发布回执和完整401件输出manifest；INPUT_BINDINGS.template.json保留pending。
所有执行与Git操作仍由Root负责，不重放旧模型或旧端点。

## 最小接线

|文件|责任|
|---|---|
|post_saved.py|绑定新实际H、请求、source50、owner收尾、395科学输出及401完整外层输出的保存证明|
|post_io.py|有界完整读取、单成员gzip、2007行顺序、原计数器逐次预留、create-only输出与最终全文件读回|
|post_runtime.py|固定Python/libpython/config与已保存703项stdlib/RNG字节前后核；不导入Torch或NumPy|
|post_once.py|只装载已核原始字节，顺序连接上述模块与两个原数学模块；无子进程或新owner|

固定复用两个已发表原件：7826字节 interval_math.py 和10055字节 usps_root_core.py，完整SHA与路径在SOURCE_BINDINGS.json。
四个新模块不会改写这两个文件，不重新定义它们的算术、舍入图、exp/log级数或门。
加载使用 exec(compile(已核raw,原路径,"exec"),module.__dict__)；保留真实__file__，不再次隐式读取不同源码。
实际INPUT_BINDINGS放在与冻结源码分离的postanalysis_control_v1目录；不得向冻结源码树加入运行时控制文件。

## 完整来源检查

post_saved首先核48项实际装配计划、49项冻结payload及自身共50项source，原严格候选三来源pin和旧legacy字节保持。
当前完整普通ref回执必须含相同50件、SOURCE_FREEZE SHA、全部内容/blob相等与实际normal-ref退出0。
新H必须是真实collector入口，固定venv/参数、1500秒/2GiB/CPU200，实际退出0、三终态旗标、stdout/stderr双EOF。
H的stdout完整字节长度与SHA一致；它必须报告实际child0和完整401输出数量、总字节与原final截止门。ACTUAL_H.template.json明示所需真实request/status/双流字段，不能用只有exit0的简略投影代替。
外层/子driver的before/after身份须一致；其中source严格等于完整wrapper：files为当前50件、publication为同一提交、receipt为同一回执bytes/SHA。child0、无timeout/first_error/errors、完整ECHILD及空后代观测继续要求。
原科学SOURCE输入/数组首末、计划、6021pair、189volume及完整工作折叠继续由保存的成功父检查结果绑定。
395科学文件与五个基本外层文件逐集合组成400项manifest，加manifest自身为401；不以单个accepted字段代替成功收尾。
本后分析只重新读取CE、SUMMARY和身份元数据，不解压/重算原数组；原成功父检查负责完整数组与原逐叶数值复核。
三个SUMMARY原文均写入新输出，保留所有negative_rows及negative_counts；核心分类不筛掉训练失败或外部分布失败。

## 根目标与分类

每行保存的条件CE区间在同一风险参数5下转成 exp(-5 CE) 的向外区间，按物理权重1/2007求和，再计算根CE。
该步骤给根目标的包围，不声称恢复了原始moment的同一舍入图，也不把平均条件CE当作根CE。
原平均条件CE三门与新四门分类同时保留。新四门是根CE严格增加、mean quality非减、mean pixel error非增、mean路径MAC非增。
根增量下界>0才为true；上界<=0为false；跨0为None。任一false即rejected，全部true才accepted，其余为unresolved_root_interval。
没有外部梯度或Armijo门，没有候选重选、重新训练、rho调整、部署或总体分布改善结论。
USPS域早已曝光，因此这里仍是固定外部分布复测，不能称新holdout。

## 有限操作及资源

H上限300秒/512MiB/CPU100；本体240秒，收尾280秒；启动保留512MiB空闲、过程中保留256MiB。
总读取上限512MiB、最多4096次完整读；写入上限32MiB、最多16文件。每次完整读额外预留1字节供EOF/growth探针。
输入JSON单件16MiB，CE gzip单件8MiB、解压16MiB、单行16384字节、每seed恰2007行。多gzip成员、尾随内容和非有限JSON拒绝。
这些是新后分析的明确上限，不更改原模型运行预算；超限保留失败和部分输出，不被计为三个候选全拒。
703项已保存runtime文件合计26937531字节；加Python、venv配置和libpython的每遍实际声明读取量42662104字节，前后两遍85324208字节。
runtime每遍另有96MiB声明上限；该核不宣称所有Torch依赖闭合，Torch/NumPy在此阶段均禁止import。
6021行总调用12042次exp_interval、6次CE_interval；三seed总计60个checked Fraction返回，每个最多16384位。
每个exp最多215个原tick，每行439；每seed finish最多2103，classify另2；共享log2最多516。
因此完整原tick上界为6021×439+3×2105+516=2650050；保守覆盖2700000，明示静态余量49950。
实际逐tick预留上限仍为原核心3000000：仅将初始化为空的COUNTS容器换成计数接收器，在原tick写入前检查；不减少或改名原计数。
此操作数推导来自固定源码循环，未运行级数或真实记录；实际COUNTS、被拒预留、墙钟/CPU/完整IO单独记录。
原外部模型forward账与本次根级区间计算费用分列，不把后分析计算声称为推理成本节省。

## 收尾与派发要求

先读取真实SOURCE_PLAN/freeze/普通ref回执和新外部H0，Root据此写实际控制文件并将pending置false。
请求模板仅待最终本包manifest SHA、实际控制文件SHA，以及控制文件中尚未知的科学结果/发布回执身份。
原输入首次完整读入后最终全部重读；运行库前后完整核；输出gzip全部关闭，RESULT/MANIFEST之后再次全输出字节核。
最终stdout报告实际完整收尾IO、输出件数/字节、CPU/墙钟，并在flush后再次检查期限。
数值analysis_complete和候选的四门只是内部科学字段；实际作业成功还要求RESULT.passed、完整输出及新实际H0共同成立。
任何所需CE计算、来源、runtime、输出关闭或最终字节核失败均为incomplete，保留错误，不采用候选、删负项或自动重跑。

本revision_02修正了v1把完整source包装误比为扁平files的静态schema错误；v1未执行且原文件树保留。

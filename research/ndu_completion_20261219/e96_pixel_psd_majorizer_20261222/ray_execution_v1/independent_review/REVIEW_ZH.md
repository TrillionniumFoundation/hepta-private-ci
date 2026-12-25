# PSD 射线薄入口独立源码审阅

## 结论与范围

限定已冻结源码与接口范围内，未发现新的确定阻断。新入口可以交由 Root 按原 REQUESTS 做一次 26 例资格；这不是已运行或已通过的声明，old/sharp 的真实阶段仍必须消费该新资格的完整八原件与真实 H。本审未导入、编译、AST 解析或执行候选，没有 H 调度、模型、AD、LP、NPZ、exp/log 或 Git ref 写入。

审阅主体为 execution_review_v1 的 28 件 242,808 B，以及其完整 33 件外部源码/合同依赖 271,478 B，合计 61 件 514,286 B。另完整读取两个交付索引、原 T 输入计划和 t_study.py 共四件 53,229 B。全部 65 件 567,515 B 首末全文相同；其中五件原生只读文件的版本字符串也首末相同。明细和渠道见 READ_IDENTITIES.json。

原 core9 与九件数学依赖复用本代理已经完成的独审；本轮再次将其逐字接入完整 61 件闭包，不把既有核心审查称作新数值执行。本轮未重新读取原 T 六个 gzip、原矩阵或模型参数正文，也未独立产生任何新的实际结果。

主清单：SOURCE_MANIFEST.json，3,968 B，SHA256 0c52f6acea09bc9a90e625ac3e902d892b47b1d7ed84a15919313b700fbfcd6a，blob 7126d78c0acc15a1db34e2f1f2de2d2bcc88525c。
交付索引：blob 2fafffac49337762a43d514fc48356d8d2bfc836，14,293 B，SHA256 83f939a3f55d8c2b53b732e13f563e6a0f598e559e47e09b868adf070e60d972。
源码根：/home/qian-qi/.cache/ndu-e96-pixel-psd-ray-source-282018167c22-v1/execution_review_v1。

## 精确父版本接线

六份补丁全部零模糊反构为实际完整读取的固定父源码，合计 21 个 hunk、401 行新增、363 行删除。未运行补丁工具或 Python。

| 补丁 | hunk | 新增/删除 | 固定父文件 |
| --- | ---: | ---: | --- |
| ENTRY_DELTA.patch | 5 | 166/137 | run_T.py |
| MATRIX_IO_DELTA.patch | 6 | 17/7 | vertex_matrix_io.py |
| ENTRY_IO_DELTA.patch | 2 | 2/2 | pixel_entry_io.py |
| SAVED_CALLS_DELTA.patch | 3 | 32/11 | word_saved_calls.py |
| STUDY_DELTA.patch | 3 | 182/112 | word_matrix_study.py |
| ORIGIN_EXTRACTION.patch | 2 | 2/94 | vertex_matrix_study.py |

ray_matrix_origin 保留原 saved-MAC H/RESULT/MF、完整 512 ID 顺序、三 seed、旧64梯度/叶/moment 及2048行来源门，只去掉未调用的新 LP 入口和相关导入。原 8,917 B word 输入计划在新 INPUT_PLAN 中完整嵌入，逐字段与固定原件相同。

## 来源、模块与运行时

1. run_ray 从固定有界 bootstrap 加载原 Book，先完整核 source manifest 和 external pins，再按显式 25 模块顺序加载。所有模块路径均在这 61 件闭包内；新 ray_entry_io 和 bootstrap 也被 source 首末覆盖。未见新入口依赖旧已删 venv、NumPy、Torch 或未声明的业务模块。
2. 原 158 文件 profile 为 27,507 B / 990268d3a715d13303127cdc29367a21e3afb6831ece3e76ae5635d16defd50e。固定解释器 /usr/bin/python3.14 的 7,477,160 B / 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41 和 Python 3.14.4 条件保持。
3. REQUESTS 三个完整 argv 都包含 -I -S -B 和各自 -X pycache_prefix。Runtime 要求这个精确值，因此调用方不能省略 flags。Runtime 返回的稳定 snapshot 不含不同 run 的 pycache 路径或动态 maps 集合；资格与实际 snapshot 的完整相等门不会仅因阶段目录不同而必拒。
4. Runtime 在原 Book 512 MiB/4000 调用中预留两次 maps。实际模块和映射分别检查包含于固定集合；没有把初末动态模块列表必须相同伪装成前提。本审核 profile 与代码，不等同重新独立哈希全部158运行库。
5. source_pass 只核声明业务文件，不声称目录对象库存闭合；未读取任何工具控制侧件。

## 原数值与 T 的完整连接

原 19 word 数据和 17 件已闭合 T 原件组成 36 个 ReadSet 输入。列表精确合计单遍 69,987,384 B、两遍 139,974,768 B。原 numeric 的三个额外 metadata 仍由 Book 读取及末读，不偷换到另一账本。

未改 word_lineage 消费原 numeric H、完整 RESULT/MF、三个 interior proposal、独立检查及 6432 条 products；新阶段不选择 primary，不求新 LP。pure_interior_witness 仍以 primary=None 对原 I 做完整新检查。旧“混合 alpha=0”与本阶段新射线 alpha 字段不同，代码未混用。

ray_T_lineage 对完整17件 MF 的成员表、原 SOURCE/RUNTIME 首末字节、T 原 H/授权、16例已完成记录、原64输入首末和各 seed W/STEP600 身份逐项接合。新计划的64个 T_input_pins 与实际读取的原 T_INPUT_PLAN.json 的 pin 投影完整相同。t_study.py 产生的 study、summary、checkpoint_W、artifacts、records_written 与新消费者访问字段一致，未见正常路径 schema 缺键。

三个 T_ROWS gzip 只完整哈希、不解码；三个 T_VERTICES gzip 每 seed 构造/独立核验各重新解512行，并核 ID、seed、ORDER、160格、非负整数和完整 EOF。矩阵同样分别完整重解，随后从落盘并全文读回的 ray 再构造独立结果，比较全部 ray 字段。

每个 ray 构造/核验都写 2049 个原线性外包和512组精确 l/q/full-radius 值，共2561条。partial stream 标记保留；最终 gzip SHA 属整次输出 MF，不把中途 fsync 当作完整 gzip 交付。

## 显式 old/sharp 与有限网格

old 原样返回已准备 T；sharp 每个已验非负160格整数 q 执行 (q+3)//4，核 q≤4ceil(q/4)≤q+3 和新值≤q。两次准备都重新解析、变换、计费，原 T pin 和正文始终保留。没有静默改写旧结果、配置切换或失败 fallback。

SHARP_QUARTER_ZH 的有理宽界、Taylor 的 1/2 与保存值上取整相接；它要求原指定理想图的全段固定 W/skip/target/κ，未证明参考梯度等于理想梯度。零步额外宽度为零，正文显式保留该边界。

全部512 l/q、并列限制索引和20位向下网格保持。原 interior 未获证、cap=0、cap>0但网格alpha=0各自分类；对应八槽 not_run、qualified=null。只有正射线才形成并独立检查全部八个字值槽，没有根据结果重新挑方向或跳过未通过槽。

每槽仍从最终 F64 proposed−original 重建96维实际 s，保留原 RN-even/一次 inward、完整2048行、精确 p 和 p/4；再核512个对应顶点的名义二次条件。实际端点、δ、机器有限差界及实际九门没有在这里评估。stage passed 只表示预声明分类和保存过程完成；all_slots_qualified 用 qualified==24，零启动不会得到真。

## 26 例资格与实际阶段门

原 core24 名称和预期保持：14返回、10指定拒绝、28个 Work。新增 Q01 的八个 ceil 手算值及 old 对象身份，Q02 的2221位输入拒绝，形成26例、15返回、11拒绝、30个 Work。两例不声称执行整个512×96 sharp循环，也不覆盖真实 provenance 或物理端点。

ray_qualification_admit 只接本新 source freeze 的资格根、真实八字段 H 和八个完整原件；逐一核26名称/结果、原 Work 账、SOURCE/RUNTIME 首末及当前完整身份。资格实际H/result/MF模板仍需 Root 填真实值，源码发表或旧24/旧T16资格不能替代。

预期异常范围及标签固定，全局 checkpoint 不在预期异常捕获内。资格与实际各使用独立 Account，不把资格的30实例挪进真实最多60实例预算。

## 费用、期限与终态

最多63个保存 API=3原内点检查+6矩阵准备+6ray+48word。新 Account 最多60 Work=6T准备+6ray+48word；原矩阵、pure-interior 和 numeric lineage 账另列。实际计数按原正内点数及正射线数核等；未运行项不计费为已运行。

ReadSet 硬帽192 MiB/72次/单件32 MiB；最多16条解压流，正常10条128 MiB和6条32 MiB，另各1 B EOF。压缩文件返回字节与解压返回字节分开。旧 Book 保持512 MiB/4000次（其中预留maps），全显式返回门705 MiB包括Book、ReadSet、bootstrap和实际maps；这个新总体读门已在源码/协议明示，不冒称与父 T 的512 MiB总体界相同。

Output184 MiB加Metadata8 MiB，总192 MiB；单API8 MiB、全部API预约96 MiB，最终平面库存最多96件。成功资格恰8件；真实最多73件按实际分支核集合，不靠常数填成功。所有API写后读回、独立重读和最终完整哈希分别计费。

原新 Account 四帽60M scalar/16M iop/40M integer-check/100M Fraction-check、最多64 Work 保持。sharp 六次准备额外884736整数操作和检查在原帽内。原 directed shift/divmod、LCM、word调用和源模块常量范围单列；没有称为全部 CPU/GCD 费用。

资格 work45/final55/H60、512 MiB；old/sharp 各 work840/final880/H900、2 GiB，CPU100。final_checkpoint 切换仅出现在收尾，不继续算法。普通 need、I/O、算术与deadline首错锁存，close/save问题单列cleanup；已返回字节和失败 Work 保留。

RESULT 后仍核所有输出、API原pin、最终库存、deadline、stdout flush后的deadline。迟到失败保存TERMINAL_ERROR并非零，不把先前 RESULT.passed 当终态充分证据。Root 后续还须收真实 H 与双EOF。

## 留给实际执行的边界

本次结论不预测26例的真实运行结果、任一seed正alpha、字值合格、运行时资源充足或真实九门通过；没有使用新外部集来选择射线或 profile。T/4 只改善已明确条件化的曲率项。若δ/B仍未知，即使名义512行与原2048参考行全部通过，也不能提升为真实像素或整体方法保证。

原 core 独审清单 blob 587264ae16b765bdadd6cf0b0d4d2b906ccdc092；原24与本新26的范围分别保留。全部审阅证据以本报告、READ_IDENTITIES.json 和本次 MANIFEST.json 为准。

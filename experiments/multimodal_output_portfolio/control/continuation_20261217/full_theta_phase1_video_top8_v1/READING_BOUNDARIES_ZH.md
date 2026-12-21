# 完整源码、差分与阅读范围

本包目录名 full_theta_phase1_video_top8_v1；本轮只有一个系数几何扩充假设。所有程序以普通 Git blob 正常 create 后完整 fetch 逐字核对；作者没有本地可运行环境或科学执行回执。已有项目 Git 存储继续作为该源码交付的载体，未把文本放到未知本地路径。

## 新的科学来源

| 文件 | 新 blob | 直接前像 | 内容行数 |
| --- | --- | --- | ---: |
| solve_anchored_lp.py | b514efcdc2047c500930561bba2615b2ad1da4d9 | 147600cec2c1cc5e8715b62e00b661c53835643b | 853 |
| anchored_norm_matrix.py | 4bfbafa44a4554bb430ad4c7147e1828bf826837 | 261a52849f2c2caa0eebdec82b88da83e37fdea0 | 511 |
| run_anchored_restoration.py | 36b867586c2614941f0caee894985cfa49bfe7cf | 65751830ba03a057b4e270a43654d402091d8e9d | 1848 |
| verify_cold_endpoints.py | 64a56e64e59de545866ac020e0a4a07e8085556d | 4e3125b3c2c93ff5304b9a9964b9e57a318be47a | 1258 |

CHILD_DELTA、NORM_DELTA、PARENT_DELTA、COLD_DELTA 分别保存 36、7、9、5 个完整文本 hunk，并记录前向和反向逐字重建相等。文本重建是来源检查，不代替源码语义审阅，也不是 Python 语法执行测试。

新 child 明确使用 98 变量、244 行、23912 个原矩阵乘项、signed 48 词和精确向零 cleanup；父核对同一 GEOMETRY 与所有新维数、top8/平方和/96 原始 d、dbar。norm 模块保留真实 fresh native 读取、X/RREF、48 支持和全部 2304 收缩；仅改系数集合及相应支撑函数筛零/compose。旧可约半径内部 F(n,1024) 修复保留，外部严格规范有理数 parser 未改。

冷验的一个 PRODUCER_INPUT_PIN 常量同时由准入的完整 INPUT 与实际 RESULT.input_sha256 消费。该常量来自本包已冻结 INPUT，而不是手工猜旧摘要。cold 额外只核 basis/composition/parent-check 的 GEOMETRY 声明相同；不导入 norm、LP child 或 proxy，也不声称重证 VJP/Gram/weak dual。

## 复用边界

SOURCE_CLOSURE.json 列出完整 20 个 producer 源，544042 B；其中 17 个不可变 source 原字复用。原 model/codec/tree、质量 evaluator、joint F32-primal/F64-adjoint、RoundContext 及 video invariance helper 不重新实现。历史完整审阅/实际运行归属原包；本包保留精确 source pins、调用关系和新旧差分，不把一次 hash 比较扩写为重新全文读过全部历史版本。

cold 共有 12 源，308586 B，其中 11 个 helper 与 producer 相同。所有非选中 head3 词、zero-D 词及 14 个完整非 head3 块保持原字 copy，包含 −0；旧 F32 加零语义没有复活。当前 full93、quarter 和 θ0 的三个角色均在未改动的 RoundContext helper 中单独核对，只有 RoundContext 数据中本轮输入路径变化。

## 控制与失败历史

science/cold 两个 bootstrap 的完整正文与各 PROCESS 的 args[3] 逐字一致。BOOTSTRAP_DELTA 分开保存对上一实际同载体版本的差分；255 秒/155 秒外层和原内部科学限额保持。stage 仅做 stdlib 文件字节处理，不导入项目。

作者构造 stage 时曾冻结一个未执行草稿 2f1379e049f890cd9267c435391c2c1d194be4cb，完整人工读到继承的旧 INPUT schema 与两处旧 byte total 后在任何 dispatch 前纠正。有效 stager 是 8836408e8747b11e73f817a282883312163099bf；STATIC_METADATA 保留发现和旧稿身份。它不曾造成科学运行，也不能计成一次正常 stage。

224 项作者普通文本/hash/JSON 闭包检查已完成，覆盖 20 源、INPUT 依赖、stage 40 文件、冷验两个摘要消费者和两 bootstrap。其范围严格是元数据准入：0 AST、0 compile、0 import、0 model/solver/codec、0 H/ref。T 独立 peer 单独列入最终 DELIVERY，不循环改写科学源或 INPUT。

原 R4 首次科学 parser 失败、早期 cold 准入失败、后续 focused 回归和 cold-v3 成功均保留。它们没有被新 top8 命名空间重放、覆盖或改判。

# 固定字段的保存输入对称性审计 v1

本包尚未执行。原始 Stage A ZIP、384 TRAIN 和 354 条保护约束不改。只做保存数据审计；模型、filter、C.score、求解器、训练、RNG、F32 候选生成均为0。

实际 posterior24 是 q(h,z) 联合概率。每对和是随历史变化的 π_h，不能套每对和为1的13维简化。联合 q 仍可能使24坐标在镜像凸任务中退化到成对12域；参数数量不是已证明的函数rank或容量收益。

审计保存每一对原行的精确差异、每一条原保护行的对应关系和 affine 差异、RMS交换成本界、共同目标交换误差界。小误差不表示交换后可行。原NumPy双行F64点积在这里不重跑，也没有新的后端舍入资格。

## 入口

run_once.py 是正常 private60 fresh child 中的单次控制入口。先核6私有输入、原ZIP、source/review/admission、Python实际字节与正常private attestation，再加载4个冻结定义模块。单CPU、CPU20/22、AS512MiB，工作30秒；内部成功门40秒、CPython alarm45秒，真正外层界由正常60秒provider提供。无子进程。

source/symmetry_core.py 是唯一新数学审计；原 bounded_io.py 与 input_adapter.py 逐字复用。192个q pair、384个表示pair、708条guard、2个summary，共1286条，每条fsync。PROTOCOL.json锁定计数和边界；SYMMETRY_AND_FUNCTION_RANK_ZH.md与IMPLEMENTATION_BOUNDARIES_ZH.md一起给出证明范围。

全部384行（含354保护与30未保护）仍是TRAIN。标签只用于镜像关系和目标缺陷界；不评正确率、不生成字段、不对已暴露64流选参。不重新生成观测、运行encoder/filter或生成新标签。

## 结果分支

若所有精确条件通过，主比较缩为同12域同目标DIRECT/BP；24只可作为另行冻结的有限算法/数值负对照。若不通过，先保存真实缺陷和量词，Root再冻结下一设计。结果不自动授权训练。

逐行数据和原输入是私有材料，只进Library；公开Git只保存源/协议与后续脱敏聚合。每个有理数为精确十六进制分子/分母，bit equality与real equality分别报告。完成计数不冒充全部底层算术次数。

输出或资源上限失败保留原前缀；预算耗尽不是无解或无对称。硬退出可能没有ZIP，必须收原目录/stdio。不得自动重试、触碰tomas原UNKNOWN或换key续旧作业。本包只准备，无资源分配、H进程或ref变更。


## 控制修订 r3

runtime AFTER与明确差异在一致性门之前create-only保存；__main__不属于模块遍历，因此入口以最初绑定的entry_path独立读回，并保存after原字/差异后与entry_raw比较。原四数学模块和全部资源不变。

无ZIP时，当前normal collector只显式声明四张raw表及stdio；不能声称全部actual_once已收回。未另取回的INTENT、runtime、entry、terminal等控制件必须标缺失。普通失败会尝试封完整ZIP，但硬退出不保证ZIP存在；没有用新的收集声明冒充实际保全。以上限定覆盖前文任何泛称“收回原目录”的描述。

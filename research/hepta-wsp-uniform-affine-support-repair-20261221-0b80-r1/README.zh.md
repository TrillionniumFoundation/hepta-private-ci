# 统一仿射支持修正：未执行草案

本包准备了一个不需要拟合的确定性研究读出变换。父网格 T=m/2^23，候选 S=(1−7/2^23)T+2^-23·11ᵀ。候选每项可精确保存在 F64；理想图的所有 argmax 和并列均保持，因此不会把原历史 115/480 提高。原 class 0 零行变为常数 2^-23，8 个无限 NLL 行的理想 NLL 变为 23ln2，但仍分类错误。

当前只完成数学推导、正式服务契约只读发现、源码和测试夹具准备。HIA 导入/证明/emit/evaluate/native/adopt 均为 0；新的 F64 权重工件和概率读出均未执行。PROTOCOL_DRAFT.json 需要根审查后才能单独冻结；SAVED_OUTPUT_COMPARISON_DRAFT.json 只是下一次保存输入比较的要求，尚无执行源和启动授权。

source/word_transform.hia 使用 1 个 u32 参数、1 个 u64 返回值、1 block 和 33 个操作。为保持在已发现的独立 native checker 子集内，用 23 次加倍、3 次减法和 1 次加法构造分子，不使用不在该子集中的 shift/mul。非法 m>2^23 返回 sentinel 2^46。全 u32 范围的中间整数都小于 2^55，没有溢出。

workload.json 有 62 个固定用例：13 个边界和父矩阵全部 49 个参数，保留重复位置。期望值是独立闭式整数式的夹具；生成夹具不是运行 HIA。原矩阵 input copy 196B 逐字绑定既有 SHA。planned baseline/candidate Core 相同，未来一次双臂评价会有 124 次 VM 和 124 次 native 调用；只做功能资格，不比较优化器或声称速度收益。

MATHEMATICS_AND_NUMERIC_SCOPE.zh.md 给出全输入分类不变、概率/NLL 界、逐标签 Brier 锐界、绝对参数变化界，以及实际 F64 舍入、ACT 接线和原 552 FAILED 的边界。正式契约原文保存在 contracts/；输入和原完整 Library 包由 INPUT_DEPENDENCIES.json 绑定。

当前新草案的 Library 保存尚未执行；原科学完整 Library 包已经成功，身份在依赖清单中。Git 研究新增路径保存不改变任何生产模型、参数或运行配置。

# 仅参数读取：最小接口设计，尚未执行

## 输入与来源

设计 `bound_three_row_head(parent_rows_f32, candidate_rows_f32, gamma_f32, beta_f32, binding, trace)`，输入四份严格定长 little-endian F32 原字节，分别1536、1536、512、512 B，总4096 B；row IDs 另固定为 [0,2502,4797]。每份均绑定形状、dtype、顺序、完整 SHA，以及同一父模型、候选、LayerNorm、温度与不变 body/outside 语义。输入只读，拒绝非有限、未知布局和身份不符。

默认比较父 checkpoint→一份指定候选。旧 V3 和新 KL 是不同候选，必须先冻结其中一个身份，不混用或暗增计算。已知参数名/哈希见 `PARAMETER_BINDING_REQUIREMENTS_V1.json`；读取身份 JSON 不等于核验参数字节。

候选及父行可取已经 sealed 的 patch 参数成员；不需要 hidden、logits、旧 V3 NPZ、tokenizer、forward 或新求解。新 KL 行的实际 SHA 本轮未知，必须由未来 sealed KL_PATCH 与参数安装记录绑定，不填猜测值。原行需与既有 capsule 父行 SHA 对齐。

gamma/beta 的已知哈希是现有 capsule 记录的 promoted-F32 tensor 字节身份。本轮未读取它们。未来若从已存在 checkpoint 提取两项，先核全文件 SHA、有界 header、合法不重叠 tensor 区间和真实 dtype；若为 F16，须明确按位精确转换到 F32 后核 promoted hash，不依据 config 的 `torch_dtype` 猜测。F32 直接保留原字节，BF16/其他 dtype 拒绝。提取成本单列，不实例化或运行完整模型。

## 固定核心计算

逐位解码1024个F32标量；384次整数相减形成三条实际存储增量，附加零行。固定六个无序 pair、每对128坐标，用整数形成 u、u*b、u*g、(u*g)² 和三个累计和；以左移7实现乘d。每对一次 isqrt，核 q²≤C<(q+1)²，按完美平方分支取上下端点；分别取六对最大值，最后一次 U²。

所有结果均返回整数/布尔/字符串，不输出近似浮点 M。建议逐对保留 A、C、q、是否平方、上下分子，及全局 L/U、分母指数、KL 上界分子。M 的下界不能命名为 KL 下界。未来可把位值见证保存在 private 输出，公开仅必要身份、风险包围、范围与成本。

按各累计和从0起步、每对总是计算q+1及两个检查平方的明确循环，主要代数账本：

| 类别 | 固定次数 |
|---|---:|
| F32 解码 | 1024 |
| 两层行差与 C 减法 | 384+768+6=1158 |
| 坐标乘积/平方 | 3×6×128=2304 |
| S²、两个根区间检查平方、最后 U² | 6+12+1=19 |
| 大整数乘法合计 | 2323 |
| 三条累计、q+1、两个 pair 分子 | 2304+6+12=2322 次加法 |
| 乘d左移7 | 6 |
| isqrt | 6 |
| 两组六项最大值 | 10 次比较 |

这不是全部机器操作或实测时间。解码移位/掩码、范围门、hash、I/O、日志及 Python 分配均有成本。isqrt 内部整数算法可以按数据分支，但调用数固定且输入≤1126bits；没有自适应浮点精度循环。最高数学中间幅度位长1128bits。未来完整 child CPU/wall/RSS 必须计量，不能把参数核称为零计算。

## 未来一次有限任务的准入

本稿是设计，不授权执行。需要先固定 exact core/adapter 源、同一候选的参数原件与来源、各文件/数组字节 cap、读取及转换账本、operator预算与新输出路径。整个计算是只读参数分析，0新候选/0forward/0optimizer。本轮不新增通用资格框架或重放旧控制。

未来 trace 从入口记录 attempted；读取/解码/isqrt 分别记 attempted/returned，失败保留 partial 工作；只在全部条件和输出成功后 completed。固定输出包括 ideal-LayerNorm/exact-softmax 标识，native_eta_known=false 时不得出现 native_population_KL_guaranteed=true。全部源/输入前后 SHA 一致，原已冻结 science/auditor 保持独立。

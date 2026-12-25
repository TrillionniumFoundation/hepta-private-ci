# 已知暴露样本索引：固定原件核心（SOURCE ONLY）
本批只提供四个核心及来源合同；没有取得新 USPS train 全档，也没有生成索引、解压、导入或运行这些核心。薄入口另行固定，Root 唯一派发。
## 输入与来源
只允许 exposure_sources.py 的九个大小/SHA 组合；当前绝对位置另填，缺一件、错 pin、非普通独占文件、EOF 或首末不等均失败。
八个 NPZ 共 23 个 NPY 成员，外加原 USPS test 压缩档；全部成员、dtype、shape、有限浮点字都必须匹配。
原 digits 的 1078/359/360 共 1797 ID 完整覆盖；external 的 3823 ID 为 1000000 加原行；当前 512 ID 必须属于原 train。
原 external 公布的是容器 SHA；当前未定位原 inputs.npz/targets.npz。完整档仅有记录身份，无已认证可取路径；compact 不含这两件。
COHORT_MANIFEST 的 Python 3.12.16、NumPy 2.3.5 和 SeedSequence 只记录来源，不授权重新采噪；已保存原 x 才是本次输入。
来源清单中的 Git ref/blob 与原归档成员身份各自保留，不将历史目录字符串写成当前可读文件。
## Canonical 比较
原 F32 的 target64/public128 逐值精确上转 F64，再按 little-endian IEEE 字节哈希；不重新计算噪声、mask 或模型输出。
保存的 mask 必须为 0/1，未观测像素必须为数值零；原正负零的字节仍由保存值上转保留。
当前 512 与旧 train 的相同 ID 可有不同保存 payload；只记录差异，不删除任一种暴露样本。
旧 USPS test 只从已固定原压缩字节作既有确定性转换：原十进制有理像素、2×2 精确均值、一次 F64 舍入、32 点棋盘 mask。
旧 USPS 额外存原 16×16 有理像素的规范分子/分母字符串哈希；此域只有旧 USPS 有原像素键，其他域不是伪造空白 raw 样本。
标签不进入重复键。三类键是独立的集合：同目标、同实际公开输入、同 USPS 原像素，任一重复可由后继固定队列拒绝。
exact dedup 不是作者独立、语义独立、未披露历史或预训练未见的证明；输出这些声明始终为 false。
## IO 与成本
复用原 baseline_io.Reads 的预留、全部返回字节计费、单链接/no-follow、首末身份及 close 首错规则；仅 NPY 固定分支增加 <f4>。
九件原输入共 3036309 B；首末 18 次读取返回上限 6072618 B，计入每次 1 B EOF 预留的 cap 为 6072636 B。
八次 NPZ、23 次 NPY；全部选中解压量预留上限 4891227 B（含最大 header、prefix、每成员 1 B EOF）；原文件与解压账独立。
旧 USPS 一条 BZ2 完整流最多 32 MiB，加 1 B 拒绝探针；无尾随流。每像素十进制最多 32 字符、最多两位指数，Fraction 输入有界。
完整成功必须恰有 8139 行、1177344 个 F32 标量、16278 次 F64 行哈希/12501504 B、2007 次原像素行哈希。
USPS 显式计 513792 个像素 Fraction、128448 个 F64 目标；其确定性下采样还包含 128448 个 Fraction(0)、642240 次加法、128448 次除法，未混作模型工作。
每个原像素规范分数文本保守不超过 256 B，全部原行哈希文本不超过 132042537 B；该值是计算上界，不伪称实际费用。
校验、解压、转换、排序、JSON 与首末读都属于后继同进程的真实墙钟/内存，不能只报告零模型时间。
薄入口拟固定 work 240 s / final 280 s / H 300 s、512 MiB、CPU100；输出含 RESULT/MANIFEST 不超过 8 MiB，不能自动延长。
## 失败与输出接口
build_index(locations, reads, checkpoint, work) 要求新 work dict 与全零数据账；成功返回 index 和逐行 records，完整原输入再读后才设 complete。
work 由调用者在调用前持有；失败时保留首错、active_input、全部已发生 IO/解压/转换计量，调用者必须保存失败 RESULT 并非零退出。
源核未创建输出文件、owner 或子进程；入口必须保存完整记录、首末源身份并进行完整最终库存检查。
当前没有 actual index，也没有可供 cohort 消费的真实成功 pin；布尔模板不代替 Root 实际 H/原件/来源核验。
本批不改变 frozen_source_v2、raw-only v3、predicate_decimal_v3 或任何历史数据，不继承旧资格为本新分支资格。

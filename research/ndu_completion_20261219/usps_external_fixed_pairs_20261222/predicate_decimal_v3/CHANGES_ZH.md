# 外部固定候选谓词：接原 160-bit interval 字符串

原 frozen_source_v2 的 evaluated 分支要求 type(gain[lo/hi]) is int。
实际 staged_root.finish 调用 Interval.record；record 返回 str(self.lo)、str(self.hi)、denominator_power=160。
因此旧 v2 完整 CE 分支会误拒。这是源码发现，没有执行 CE、模型或声称实际失败。

本目录只新增 canonical decimal 读取，将两个字符串还原为同一整数后构造原 Fraction。
原160-bit分母、绝对bit_length<=16384、lo<=hi、root lo>0及其余均值/鲁棒/None/Armijo逻辑不变。
不接受JSON int/bool/float、指数、正号、空白、非ASCII数字、前导零或负零；producer str(int)符合此规范。

先核 exact str/长度，再核完整字符、符号和前导零。数字长度5462=ceil(16384/3)是由2^3<10得出的粗上包。
每段最多9位才交int，最多607段/端；不改全进程int字符限制。每段累加后核原16384-bit帽。
临时乘加至多16414 bit，最终返回仍至多16384 bit；两个端点最多1214段/bit检查。
not_evaluated分支不解析不存在的区间，也不补0。这些是codec上界，不是新增exp/log/模型成本。

手算预期：'0'→0、'1'→1、'-1'→−1；'-0'、'+1'、'01'、' 1'、'1e0'和整数1均拒绝。
5463位正数字在int前拒绝；2^16384的规范文本因16385-bit拒绝；2^16384−1的规范文本仍在原帽内。
上述仅边界设计，本次0 AST/import/函数调用/资格，不声明这些反例已执行。

原 paired_predicates.py：5783 B / bee50ae7a91d5836a8e5b89574c6d015f841f51c997455b07c2422464837000a。
原 interval_math.py：7826 B / d676ccf409997dc7ffd40c9490a79b242c38de478416eba20105a611b1fa017d。
原 staged_root.py：10833 B / 8467eeeb1a442c4796cabcc25a331fc36cbbe17ecccd0f39280fcc49ec777fa2。
三者已按原文件全文取得并固定；旧 frozen_source_v2 和 producer 不改。补丁只对新谓词模块重建。
后继child/parent必须显式绑定本模块；本包没有派发请求或科学入口。raw-only v3是独立获取修订。

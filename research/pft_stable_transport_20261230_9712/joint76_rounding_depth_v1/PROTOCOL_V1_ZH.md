# 固定h=8与直接深度商：V1协议

仅source准备，0新编译/0factory/0check。模块createJoint76RoundingDepthV8().check(packet,emptyTrace)，packet恰有bound_json与diagnostics_json两原UTF8文字。原62901B/03965178…、51695B/e1acaaf4…在源内完整pin；先两SHA共114596逻辑字节再parse。输入字符cap114596，完整输出UTF8 cap131072。

## 固定数学范围

n128、U2^24、T2^298、eta产品整数单位2^172，预先固定h8。已有SP/SC/R和旧h128分子各228，只解析共912个整数；无F32、base64、dot、RNE、solver、model、NPZ。源码核来源字段、相同edited rows/76列顺序、diagnostics单位与candidate/affine身份。

每项核新h128分子=128×旧分子；共同分母亦如此。原not_established、0/192保留。所有228项产生h8分子。192保护项先核S≥|R|，形成A/C，直接一次trunc /和%并作必要Euclid负余数修正，验证A=qC+r及0≤r<C；不扫描h。按正整数1..128取hmax，0表示无可准入正深度。检查hmax及域内后继、固定h8直接门/线性门/预算门一致。共同预算取192项min。

新增结果全部为条件性：两个实际点积都须符合每项最多8次舍入的合法FP32树。128独立F32乘积+七层平衡加和说明此理论深度如何实现，不证明当前Torch kernel如此。继承原456 overflow/noDAZ门，门不成立仅not_established。实际native、body、outside、argmax/EOS验证字段恒false；不修改teacher冻结器、不转移新margin。

## 账本与输出

结果整数cap2048bits，主要动作cap10000。完成路径动作4980+2×负余数调整数+域内后继数，最多5556。整数解析每类228；Euclid阶段192；旧分子核对228/分母1；h8保护192；继承overflow bool456。数值结果、商见证和完整trace原样保存，不能只留成功摘要。

主要动作并非全部机器操作。hash/JSON/解析/比较/字符串/分配和BigInt底层成本均有范围说明。CPU/RSS null，Date.now仅外层观察wall，输入/源验证及输出费用必须纳入外层记录。无OS硬cap声明；caller是可信串行同进程普通object，无恶意并发改写，不是安全沙箱。

普通失败保留caller trace/phase/错误，returned和validated为0；不得自动重试/调cap。输出超限失败也保留，不能省略witness使其伪成功。进程级终止不保证完整回执。Root终审后唯一实际调用；作者只交未引用Git tree，无ref修改。

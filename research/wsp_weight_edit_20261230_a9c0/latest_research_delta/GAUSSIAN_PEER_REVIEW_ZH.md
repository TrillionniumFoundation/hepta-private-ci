# Gaussian 最新目录只读核查

固定 hepta-private-ci 提交020b83f3208b06d1413e1da5642c6003ea6dd35f。读取两目录13份README/理论/协议/服务源/实际数值结果并逐份核验Git blob；本次0测试、0native、0生产变更，不将既有执行计入本轮新实验。

`tools/hcsn/hia_gaussian_20261230_r2` 已有有限binary64域|x|<=8的CDF/导数HIA原语，8段32次多项式，software binary64 Horner。SERVICE_BUILD给每原语54返回、5实际trap、0位型差异；README和保留的measurements区分服务后端与另一套本地编译身份。NATIVE_NUMERICS记录CDF/导数各8138调用，7项检查通过：各2084位型点、各846个100位Gaussian真值点、18个宿主域拒绝，以及27组隔离R11五输出/Jacobian和6组有限差分。CDF/导数真值最大误差8.75375e-17/3.74137e-17；R11最大值差7.95808e-13、尺度化Jacobian差3.10572e-10。

`tools/hcsn/hia_gaussian_fixed_20261230_r2` 是独立Q58输入/Q62系数版本，以128位分解乘积后截向零实现Horner，最后nearest-even编码binary64；不是直接复用软件浮点身份。构造域与解析界说明保留。NUMERICAL_EXECUTION记录ROG CPU实际执行成功，外层0.81599秒；NATIVE_NUMERICS内层0.56310秒，CDF/导数仍各8138调用、同7检查通过。各846真值点的最大误差5.56355e-17/2.72605e-17，声明统一界5.75227e-17/6.09623e-17。27组R11值差仍7.95808e-13，Jacobian最大1.29516e-9，均通过该原协议门槛。

范围：两版只在隔离R11副本中替换Phi/logPhi的值和切线；exp/log/sqrt、完整自由边界装配、solver、状态演化和参数/读出仍在host，源R11摘要未改。导数逼近光滑真Gaussian，不是分段量化映射处处的经典导数。它们不证明Laya/Pen权重已拥有完整Belief/Reset/Continuation/NDU语义，也不等于完整HIA训练或生产安装。

性能及证据边界：旧软件浮点有同进程9轮标量计时，CDF公共包装为SciPy的12.9866倍、导数为NumPy的12.1457倍，实际更慢。fixed目录在此提交有benchmark_paired.py，但未见成对性能结果文件；两份资格wall来自不同Python/SciPy环境，不得用2.7829/0.5631计算速度优势。fixed SERVICE_BUILD只提供59计划用例完成标志及build/evaluation回执摘要，没有旧目录同形的完整measurements文件；本次未把fixed全部非法输入原生trap的逐例原收据标为已复核。

本次原生投影/矩阵流程不依赖Gaussian原语。它们适合后续HCSN金融算子本体原生化，不能替代矩阵乘加、间隔投影或ridge求解的实际资格。

# Shared-Schur 单次精确比较协议 V1

身份hepta-p15-shared-schur-exact-d01ae8c518bc-v1；当前只实现和冻结，不执行。root最终源码/runtime/input pins审阅后，才启动一个create-only事件。

## 固定输入与算法
完整原SSE包PACKAGE_MANIFEST SHA8a44f2651088dad16db47c81368fb810fc4c12898d7c5e0941eb5e6ba106d581。四Cell4/5/6/7、原2560×23设计、y、floor和mask0..3全保留。原core的纯解码/整数缩放/Gram/LDL/solve/moment_loss函数按白名单提取原函数体，绝不调用旧main/launcher或写旧目录。

每Cell重新从NPZ构造K/q/c/24指数，并逐项比原INTEGER_MOMENTS；X/y继续与COLLOCATION原行逐位相同。Z直接读保存数据。
一次H=K_FF 21维LDL+三个RHS得到v/R，构造S/t和scaled floor。固定四mask解2维小系统，重建完整w/theta。
用完整moment_loss核rho/SSE及rho_G=t−Sg，核原KKT/dual；逐字段比旧RATIONAL_SOLUTION。
按旧规则转换全部16个f64向量并逐184B比较。核rounded rho/SSE/gain/hex/exact记录，原direct SSE仅在同输入/同系数/新moment相等后引用，不重复旧40960行残差评价。
原排序恢复3/3/2/3，输入/源/runtime前后全核；0native/0feature/0目标/0旧ridge或旧8维重拟合。

## 失败
H非正pivot、小系统非正分母、float转换失败独立保存。H失败四面标blocked；小系统失败仍保存其他既定可解面。零pivot未决定不能称全等，负pivot或数据/比较不变量错误为整体失败。无自动重试、换算法、pivot/nullspace补解、jitter或gain裁剪。未完成向量不填零。

## 主要门槛和输出
4套K/q/c/指数、16面完整有理解/rho/KKT/目标、16份f64原字及rounded记录、4个选面与向量全部精确一致。保存每Cell共同L/D、三个RHS和v/R、S/t/floors，每面完整状态/向量/全部比较与失败。保存COUNTS/CHECKS/ERRORS/REPORT、进度、前后输入、实际CPU/wall/RSS和完整输出清单。旧direct residual/display只引用旧包身份，不伪装为新输出。

## 计费和资源
完整预计4大factor+12长RHS；另外的二维求解、S/t构造、重建、验证、输入Gram和序列化分别计数与计时。输入整数积3072000不变；验证两套K·w各8464项。
CPU180秒/wall240秒，外层265秒，单CPU/AS512MiB；总输出16MiB、单文件4MiB、磁盘准入128MiB。独立授权主机目录，不复原退休target、不改资源profile。
metadata必须调用main共用parse_cli，固定真实全部stdlib/native依赖，保留native226 V1教训。

这是同一精确SSE问题的计算复用核验，不是新样本或BP比较。一次旧/新墙钟不能宣称稳定速度比；若候选字节相同则不再跑96前向。

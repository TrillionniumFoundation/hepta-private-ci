# 根代理读审：固定 MNIST 适配器有限资格

已逐段审阅 qualification_cases.py、qualify_adapter.py、PROTOCOL_ZH.md 与被测适配器合同。4 个成功 case、15 个精确拒绝 case，共 19 case /31 checks；read_pinned/area_targets/fixed_corruptions 计划调用分别13/3/4，成功污染调用只有2次。
几何参考先以 Fraction 计算再调用被测函数，覆盖完整640000个F32输出字；重复污染检验完整数组身份、布局和结构约束，不是PCG64随机分布或任意输入正确性的证明。
源闭包严格五文件；原适配器7780B/d7a976707cbd91ec660844786106c9ac33e02f29cebaf37ec2a64ed2296b2091保持原字节。源中RUNTIME_DRAFT不是可执行运行时；另绑定实际选定运行时文件表。
实际资源固定单进程120s、512MiB、CPU100%、nice10；内部110s门不能代替外部实际终态。通过须全部科学检查与身份首末一致、完整manifest、原H任务exit0及双EOF同时成立。
资格保存sigma向量；真实适配器prepare只保存sigma_identity。二者范围在原协议中已区分。
本读审没有启动科学调用或下载数据；先发布源码与实际运行时身份，再以唯一请求执行。原始失败不换key自动重跑。

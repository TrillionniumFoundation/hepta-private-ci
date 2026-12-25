# 条件集合核：隔离运行时恢复 v2

原 v1 作业 1a2a07610d4-d253-e064 在 Torch 导入阶段失败，0科学案例。失败发布8eb59eeb475d78667244d19a3488be0af2d2a3ed，保留不覆盖。本修订仅替换已损坏的环境路径并增加原生字节核验，原四源、配置和5e-12阈值不变。

新解释器为 /home/qian-qi/hepta-ndu-coupled-282018167c22/runtime_v2/venv/bin/python，实际恢复为CPython3.14.4、Torch2.14.0+cpu、NumPy2.3.5。根身份作业1a2a0a91d3e-d253-e514真实0、完整持久、双EOF；ENVIRONMENT_IDENTITY记录解释器、包入口、四个Torch库及Torch/NumPy原生入口，不代表所有OS依赖。

新owned目录 /home/qian-qi/.cache/hepta-ndu-cardinality-282018167c22-v2 排他创建；首末比较科学源及6个原生对象。科学publication仍a22f772fd89e29d03d4e64f2ea8d9c12fe3dc23f，freeze SHA11139f2e571b887d21a2f64f83144d1f40278c81143ace7e4aa5808714a07d80；执行器版本另记。执行器不安装依赖，原共享环境未改。

保持CPU100%、2GiB、H外层180秒、子进程150秒、TERM/KILL各5秒宽限、OMP/MKL/OpenBLAS各1线程、无重试。仅回收自己启动的子进程组，保存真实wait、最终ECHILD及所有观察到的额外子进程。模型调用/训练仍为0。源码先发布回读，新结果由真实执行判断。

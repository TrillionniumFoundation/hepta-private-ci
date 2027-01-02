# 连续包络 V3：Colab 实际未完成及原件回收

## 结论

V3 已在 HeptaRuntime 的 Colab CPU600 合同下真实执行。辅助检查 **398/398 通过**；完整面板在冻结的 120 秒 CPU 上限附近以 **SIGKILL（returncode -9）** 退出，没有形成最终风险区间。本结果不能设置 continuous_risk_verified，也不能用已保存的前半分区代替完整误差覆盖。

本次产生的 **20 件产物已全部回收并逐件核对大小及 SHA-256**；18 件科学原件保存在本目录，另两件带操作身份的 attestation 私下保全。科学 stdout/stderr 在 SCIENCE_STDOUT.txt 与 SCIENCE_STDERR.txt；外层 stdout/stderr 均为空且完整。原任务所属 runtime 和 kernel 的释放回执已确认。失败不等于产物遗失或资源状态未知。

## 冻结和实际工作

源提交：aa02b16a17c8f75f68bb6534c54924f524b9f596；绑定清单：194c3b7f8b64b5e1668139ec9e6324f9fb4268ed。读取原 FIELDS、INPUT 和 V2 RECONSTRUCTION 字节，没有重新拟合、重新计算 PDE 或采样路径。

| 项目 | 实际记录 |
|---|---:|
| 新 helper 功能检查 | 398/398，通过；wall 0.669137764 秒 |
| 面板退出码 | -9 |
| 面板 wall | 120.965078801 秒 |
| 累计子进程 CPU（含 helper） | 120.279698 秒 |
| 已持久化完整单元 | 1,368 / 2,584 |
| 已持久化时间段 | 18 / 34 |
| 原始 gzip cell 分块 | 9 / 17 |
| 最后已保存循环进度 | 86.962191857 秒 |
| 最终连续风险区间 | 未生成 |

最后的循环进度计时不包含此前的重构及接口处理。CPU 上限是面板自己设置的 120/120 秒，外层提供 550/560 秒；wrapper 的 240 秒单步墙钟限制没有触发。记录与 CPU 配额耗尽一致，但没有另外取得内核级终止原因跟踪，因此不把推断写成独立操作系统证据。

Python 3.13.18、NumPy 2.4.6。完整源与三个输入身份见 PANEL_SOURCE.json。V2 原重构 SHA-256 保持 ac13e48106ffbe72b9c47c796cb6aebda32d9f4c597e0eccbf78f694c767f688。

## 原件完整性与结论范围

PUBLIC_ORIGINALS_MANIFEST.json 记录全部18件公开科学原件。ROOT_READBACK.json 重新读取全部20件云回收文件；对9个gzip进行解码，核对已保存1368个索引唯一且完整覆盖前9个原时间格，以及动作区间、残差区间次序和参考质量的物理范围。该读取只审查已经落盘的部分，**不是新面板资格，也不是完整连续证明**。

外层 router 将 input_verification 记为 not_confirmed、compute_succeeded=false；wrapper 的独立输入身份核对为 true。两者分开保留，没有把科学失败包装为路由器成功资格。

下一版本将复用三次多项式精确限制、Bernstein 变换及端点残差中的重复计算，先验证和旧实现的有理系数、最终区间逐项相等。原分区、epsilon=.35、固定delta=1.2及120秒CPU预算保持。V3原失败与V2最后完整区间均保留。

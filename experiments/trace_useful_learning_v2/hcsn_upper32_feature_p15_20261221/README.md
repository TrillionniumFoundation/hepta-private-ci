# P15 特征增广、恢复复现与可观测性边界

四个 Cell 的 P15 无约束候选都满足精确比较 U_new<L_old，说明相对固定八维设计增加了表达能力；四个却都不满足原 gain floor，不能据此声称可安装改善。保持原 anchor、尺度、λ 和 gain floor 的 P15 ridge 候选都降低正则目标与 MSE，但没有一组达到 U_new<L_old；这也不证明全部合法 P15 模型都无法更好。[完整结果](package/README.md)保留全部候选及比较口径。

run-1 成功退出，但执行器重连后原科学输出未保留；run-2 是单独授权、相同数据和算法的恢复复现，不是原数组恢复或新的独立确认集。run-2 为 88/88 checks，44 个输出文件、12 个 NPZ、344 个数组经过读回。两次 launcher wall 合计 12.11366566700599 秒、child CPU 合计 11.471905 秒，回归与特征构造成本非零。见[恢复协议](package/RECOVERY_PROTOCOL_V2.md)、[原遗失事件](package/incident-run1/ORIGINAL_EXECUTION_AND_RETENTION_INCIDENT_V1.json)与[run-2 读回](package/READBACK_RUN2_RESULT.json)。

恢复包 112 个文件和独立 alias 审阅 11 个文件分别原字保留。[独审正文](independent-alias-review/P15_ALIAS_OBSERVABILITY_INDEPENDENT_REVIEW_20261221_ZH.md)限定：固定模型状态、同一观察 X 的确定性特征无法消除相同 X 组内的目标方差；合法新增可观测上下文可以细分分组，原下界不能直接套用到新观察域。它不是整个动力学不可实现的结论，也没有运行新上下文模型。

另附 root 的[原包与保存分数检查器](root/CHECK_P15_ORIGINAL_PACKAGE_AND_FRACTIONS_V1.py)及[原始结果](root/ROOT_P15_PACKAGE_AND_FRACTIONS_REVIEW_V1.json)：核对原 112 个归档成员、111 个内容文件和 16 份保存候选中的 196 项有理数算术、合法性与严格不等式一致性。该检查没有重新拟合、生成残差流或调用 native，不能算作再次完整科学复现。

本批没有新增自由前向安装、采用、任务 CE 或旧任务保护证据。发布只核清单、归档和字节，失败、恢复及路径绑定不变。主包原件见[PACKAGE_MANIFEST.json](package/PACKAGE_MANIFEST.json)，独审原件见[MANIFEST.json](independent-alias-review/MANIFEST.json)。

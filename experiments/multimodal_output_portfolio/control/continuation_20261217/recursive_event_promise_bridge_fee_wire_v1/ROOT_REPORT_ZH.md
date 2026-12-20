# 保存事件桥费用格式修复及真实运行结果

原 T 生成器在第二次 refinement 的 right_fee 字段保留单位分母并写出 [4,64]；旧 compiler 将该字段交给只接受已约分有理数的 parser。ROOT 将此字段改为检查原生成器的精确 wire words。全部通用 canonical rational 检查保持，原数据、数值费用、质量下界和物理 law 均保持。两处文字增量经完整正向及逆向源比较；INPUT 仅变化该 compiler 身份。

ROOT 使用原 driver 和独立新输出目录执行一次，正常退出 2，错误 shared_work_or_publication_budget。CPU 35.006338164 秒，wall 35.471907875 秒；达到原计算预算。此前 canonical_rational 错误未再发生。

已完成 hidden_J 下 p64/all_A 两个 catalog、declared_exact/unknown_preaction_error_rate 两种知识模式的 44 次回放、5,588 个事件及全部 768 次已进入聚合。第三个 catalog 进入而未完成。16 个实际文件共 2,825,248 B，命名空间验证完成；其中四个 gzip bulk 文件保存 17,161,598 B decoded 内容，均在 driver 中完成单成员 CRC 和全字回读。完整事前菜单要求 20 件、4 catalog、88 次回放、11,176 事件，所以本次仍为明确不完整的真实失败，不记全量完成。

原 canonical_rational 失败、此预算失败均保留。后续针对四次 catalog 重复解析/准备固定原图的工作优化；不会把部分结果改标成功或仅重复相同调用。没有执行新的模型、目标评分、entropy、优化器或 Colab job；没有采用新策略。

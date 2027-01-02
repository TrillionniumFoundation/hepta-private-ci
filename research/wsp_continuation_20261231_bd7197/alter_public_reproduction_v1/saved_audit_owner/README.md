# ALTER 保存输出独立审计：待 Root 派发

本包只消费 ROG 已保存的 80 份原件（609245 B）及固定 SHA 的 19 个合成 F64 数组。原作者脚本、梯度更新、RNG、矩阵求解和前向均不运行。四端点目标用保存值的精确二进有理数重新计算；两条 17 点历史只核保存的采样行，不声称恢复 512 次中间更新。

原科学在正常 Colab 完成，实际 H 外部任务 1a2d39df4a3-5600-2c68、子进程 exit0/reaped、4 个正常 CLI exit0、owned release confirmed。此处已经逐字阅读原源码与结果，但最终数组算术审计尚未执行，不能据此给 actual PASS。

源码已做单次本地 AST/compile-only（ee08bc exit0），函数调用、数组解码和 H 派发均为零。SOURCE_FREEZE 只绑定 4 份实际消费源/合同。STAGE_REQUEST.json 是 Root 可审的精确只物化请求；它写 5 个文件并 AST 检查，不读取原数组，也不创建真 admission。ROOT_ADMISSION.template.json 保持 false。Root 审查并得到真实物化回执后，另写 true admission 并将真实 SHA 填入 RUN_REQUEST.template.json，才可唯一执行 saved-only 审计。

独立数值核对使用预先固定的 1e-9 绝对 + 1e-9 相对容差，比较有理重算与原 F64 输出，不承诺跨后端逐位相等。已有 20 次随机扰动、秩、梯度范数、GE、O4、RegMean 和有限差分的原作者结论只作为保存的原执行证据，不再次运行。

全部记录逐行 fsync；失败保留整个 actual_once 前缀。最后 manifest/terminal 存在后还检查全树大小。TERMINAL 中 intended_exit_code=0 仍必须与真实外部 exit0 合用；若后续预算门失败，保留失败而非升级为成功。30 秒信号直接退出，H 外层 35 秒；20/21 CPU 秒、512 MiB 地址空间，1 核，根只读、输出 create-only。

原 80 文件完整包已经由 Root 保存 Library v0，本包不重复运输或替换它。Root 可在实际审计完成并核回后将新材料附加到同一个 Library 证据版本。不同起点和嵌套的原 worker、作者、wrapper、normal CLI 时长不相加。

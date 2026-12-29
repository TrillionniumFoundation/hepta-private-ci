# R349：参数清单和流水线回执的生产修复

## 修复结果

参数清单现在先检查 1–16 项数量和全体 artifact ID 唯一性，再排序并封存。原先只比较相邻 ID，未经 seal 的 A/B/A 顺序可以遗漏重复；构造路径还会在数量门之前排序。新验证覆盖所有位置，同时保留合法未排序原始清单的顺序和摘要。数量不合法的 seal 返回错误且不改变接收到的清单。

Abstained 和 SlowPath 回执现在同时要求最后一项 LearningRecorded 的结果为 Completed。正常流水线的学习失败仍产生 Failed；接收方拒绝把失败回执改标为上述分支后重新计算 trace 的输入。

生产差异为 7 行增加、5 行删除；新增 8 项语义回归。既有 pipeline 模块的两行验证位于原校验分支，保持局部修复，未为这两行移动现存大模块。

## 实际验证

- 固定源码基线：28cb55193e2fb9373c293635dd464d9910f3790b；隔离目录已含先前 owner 双错误修复。
- 源码阶段 H 作业：rog/1a2c3df8d81-49c7-1a925。
- 格式化 H 作业：rog/1a2c3e164b2-49c7-1a949，运行 just fmt。
- 测试 H 作业：rog/1a2c3e4d5c2-49c7-1a9c5。
- 命令：just test -p codex-hepta-learning-artifacts -p codex-hepta-intelligence --offline --locked。
- 304 项实际测试通过，2 个独立 worker fixture 跳过；其父进程集成测试通过。编译 28.54 秒，nextest 7.715 秒，包装进程总时长 36.5442005199875 秒。
- 四个源码全文与 Cargo.lock 在测试前后逐字身份一致。全文 stderr 为 48,634 字节，SHA256 43e41734d395017b1fb11b3f620fe07ea7c0db99b5147e1b1fcf9d206b4fb639，已完整取回。
- full_workspace_suite=false；上述结果对应两个 crate 的本次实际测试，不是 GitHub Actions 的结果。

六个生产修复目标文件在后续 main 0b3bc11bfca8ee32417a7e07a99586440f526db2 仍与固定基线的 before 原文一致；该身份核对不把固定基线测试改写为新 main 的整仓测试。

## 完整证据

ACTUAL.json 提供命令、输入输出身份及 8 条新增回归 PASS 行。COMPLETE_ORIGINAL.json 保存 SOURCE_ONLY 原包、格式化结果、测试原记录、完整 stderr，以及 H 作业的原始接收、状态和日志响应。

本次只修复收到的清单及回执的验证语义，不改变 NduCredit 权限、学习候选准入、schema、数量上限或运行时采用权。

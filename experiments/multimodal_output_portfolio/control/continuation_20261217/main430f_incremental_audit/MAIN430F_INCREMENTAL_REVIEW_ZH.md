# main 430f7da：固定主干增量审阅

## 结论

本次按真实 Git 差分续审主干 430f7da79585611adc14e192c1c349aa822f37ee（tree a5aca0319e18109a8e41d8a2b0b05d51f7498ccd）。相对已经审阅的 009f20254945e6a3b7220c9f43a22a0522d35940，ahead 15、behind 0；净差分只有一件测试文件，新增 4 行、删除 0 行。15 个提交不能被误写成 15 个新增模块。

Root 已完整读取 organ_registry_lifecycle_tests.rs 的 608 行、19773 B，以及完整四行差分。新 blob 为 5763fe1e7040cebeb297e20f962f1e85b51241c2，原 blob 为 bc08ce2fa98ea34531a2ecd3cb4ae60845d5637d。

## 新增断言及意义

第一次退役健康第 41 个组件后，除总状态数仍为 40 外，再断言 feature.41 已不在状态集合。反复加入/退役循环中，只要 feature 存在，就实际验证反转服务把 12345 变为 54321。原 generation fence、核心组件继续服务、停止清理以及失败路径断言仍保留。

这些断言增强测试对组件身份和服务行为的约束。这一固定区间没有净生产源码变化，不据此声称新的 NDU、encoder、decoder、参数更新或训练算法已经接通。合并过程中的中间树也不等于最终净差分。

## 覆盖与验证

MAIN_REF.original.json 与 COMPARE.original.json 保留正常 GitHub 原响应正文；READ_SCOPE.json 明确本次全文范围和前后对象。此阶段没有 Rust 编译、测试、fix 或 fmt，也没有移动 main 或处理其他分支。

旧全树盘点、main009f 的十二件全文审阅和生产模块账继续按各自固定版本保留；不能把本次一个文件的增量审阅外推为全仓每行已经证明，也不重新累加重叠阅读数量。后续 main 变化仍需新差分审阅。

# 普通Git提交建议（由Root执行）

原生生产文件不改，本包放入独立研究目录。每个逻辑提交只加入完整自然模块；不得拆未完成文件片段，不提升<500 changed-lines门。

| 次序 | 完整成员 | 预计新增行 |
|---|---|---:|
| 1 | jet.py、law.py、ndu.py | 362 |
| 2 | fixtures.py、qualify.py、negatives.py | 374 |
| 3 | support.py、run.py、bounds.py | 312 |
| 4 | VERIFY_SAVED.py | 295 |
| 5 | THEORY_ZH.md、CURVE_BRIDGE_ZH.md、IMPLEMENTATION_CONTRACT_ZH.md | 336 |
| 6 | MENU.json、SOURCE_PINS.json、README_ZH.md、COMMIT_PLAN.md | <499，提交前用实际diff复核 |
| 7 | STATIC_REVIEW.json、AUTHORING_AST_FAILURE.json | <499，提交前用实际diff复核 |

行数由静态文本计数，不是编译/运行证明。现有文件若已有内容，Root须按真实before/after diff重核，不把新增行估计当实际提交门结果。

源码状态为SOURCE_ONLY；17090 checks/8 cases/16负对照是预定菜单，不是已通过结果。实际运行及独立saved-only审计应各自新增完整原件与报告，保持本source-only状态和所有失败不变。

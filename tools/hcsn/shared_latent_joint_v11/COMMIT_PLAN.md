# v1.1自然提交计划

原v1目录、菜单与所有原件不改。新增独立目录，运行时通过--v1-source明确接immutable v1。

| 提交 | 完整文件 | 行数预算 |
|---|---|---:|
| 1 | link_bounds_v11.py、qualify_v11.py、run_v11.py、V11_SOURCE_PINS.json、README_ZH.md | <499 |
| 2 | ADDENDUM_ZH.md、MENU_V11.json、STATIC_REVIEW.json、COMMIT_PLAN.md | <499 |

Root提交前按真实diff复核。三个模块分别68/141/100行，均为完整自然模块。不是分割未完成文件。当前SOURCE_ONLY，实际419项通过尚未发生。未来运行产物/失败/saved审计分别新增，不覆盖本批状态。

原包cf2aa35661e9d0a2b18346f3850dfe3f52f69f57，原SOURCE_PINS SHA256 8b8dc6d080f2c05df34beed71c60bdfe056097fd5a1b5ca18341fdf35ca24fff。审阅只针对新模型合同和固定C04例，不能报告为完整native body训练或全部blocker闭合。

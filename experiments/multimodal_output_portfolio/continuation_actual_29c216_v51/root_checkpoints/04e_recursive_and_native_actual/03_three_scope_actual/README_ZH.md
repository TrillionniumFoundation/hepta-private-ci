# R1 三范围 actual：独立保存算术交付

本包对应已经完成的 R1 job `1a2c0876071-49c7-12b60`。它保全原两候选、原选择、原失败，并从保存词独立核对代数；没有执行新的模型、native、CE/C0、codec、target 或科学候选。

**核心结果：两候选的完整 J 都提高，但 1/512 的 18 个硬 joint 中 17 降，1/8192 的 18 个全部下降。两组各 8 个 native mean 下降、y 上升；原状态偏好映射的 rho/kappa 输出下降。偏好映射常量没有被训练，W 通过状态改变其输出。当前结果不能升级为生成质量提升。**

阅读顺序：

1. `REVIEW_ZH.md`：实际数值、精确代数、原源链、范围与失败。
2. `NEXT_PROFILE_DESIGN_ZH.md`：仅设计的 coupled-state / freeze-preference 比较；保留原目标和原接受规则。
3. `SAVED_ARITHMETIC_REVIEW.json`：所有精确分子/分母、输入 pins、16 组 C0 分解。
4. `VERIFY_SAVED_ARITHMETIC.py`：本次独立标准库保存算术程序，不导入项目源。
5. `evidence/SELECTED_ACTUAL.zip`：完整本机 selected 原件；39 个原归档成员加原报告/回执/运输 manifest，明确未含的两大件。
6. `sources/` 与 `history/`：完整 R1/a0f81 源 ZIP/MF、修订差分、原失败和 11 份 e668 源字节。

本机检查 selected42 的完整字节与 94 CE、16 C0、36 硬终端、144 payload descriptor 配对。完整 producer typed 资格复用原 11826 PASS；没有重新运行它或声称本机完整获取了原 17.59 MB 账目归档。

原 e668 的 1 accepted update 及 W73bf 仍是原 J-only 范围内结果，外部采纳为 false。本地复核程序的两次开发期 ABI/计数误配及第三次通过全部保留，科学实际没有重跑。

第二轮 continuation 晚于本次固定输入，留作后续独立增量，不追写这个包。

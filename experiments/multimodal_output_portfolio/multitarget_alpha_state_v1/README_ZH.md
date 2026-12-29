# Multi-target / nonzero-z 同 forward alpha 扩展 V1

四个新增 Python 模块，全部 SOURCE_ONLY。alpha_binding.py 与 alpha_state_vjp.py 是可复用接口；alpha_config.py 与 alpha_qualify.py 是一个新的固定独立资格。原 766a 的 11 源逐字继承，原 12-case 资格入口不调用、不改。

本包解决的具体接缝是：在原 solve.final 的同一个控制点，从其真实保存的原子、风险偏导、隐式根斜率和 h/h_s 导出 alpha 偏导，并同时交付已保存的 z 偏导。它不额外求根/forward。alpha 的归一化分母导数保留；故意遗漏项只作为单列消融。共享 encoder 可以在同一次图上累计 z 与 alpha 两路贡献。

详细公式及边界见 CHAIN_RULE_ZH.md；函数签名和返回字段见 INTERFACE_ZH.md；15 个预注册 case 与固定容差见 PROTOCOL_ZH.md；完整次数/IO/时间责任见 RESOURCE_COUNTS_ZH.md。

静态交付包括原 source bundle、11 原 source 字节、4 件 new-file patch、源码 freeze、完整公开输入及原训练接口引用。AST 只作语法解析，不导入任一候选或 reference；本作者模型、solver、资格、H、编译入口均为 0。

Root 报告原多目标控制器实际 H0 / 12 AFW 接纳 / 8 SLSQP通过，此事实仅作为 parent 实际身份交接，独立记录于 ROOT_REPORTED_PARENT_ACTUAL.json。本包没有据此将新 alpha 接口标为通过，也没有重复读原远端结果。

后续执行只能由 Root 为新的固定资格建立一次实际 intent。这个包不含自动远端派发动作，不改普通 Git ref，不写旧候选/owner/工作目录。

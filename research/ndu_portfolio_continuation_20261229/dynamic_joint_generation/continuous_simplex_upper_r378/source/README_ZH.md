# R378：用原保存区间收紧动态全 simplex 上界

这是一包 SOURCE_ONLY 证明和有限有理代数程序。先读 ONE_STEP_VERTEX_THEOREM_ZH.md，再读 BERNSTEIN_TWO_STEP_ZH.md。原模型/目标/实际数据不改；现阶段没有运行本菜单，没有新增 risk、isqrt、H inverse、模型、native、训练或 provider 调用。

一阶段有完整纸面顶点定理。两阶段程序对原16个 continuation 区间保留全部符号关系，候选与独立原子式 checker 各检查15759个完整系数包围。初始3/2^32 gap目前仍是条件结论；不是已观察结果。

首次运行必须在根代理完整审阅本包后，使用一个有界外部监督入口，最多480秒、1 GiB进程地址空间、24 MiB产物。保留−I／−S／−B，示例命令：

    python -I -S -B BOOTSTRAP.py \
      --archive /absolute/path/ndu_r378_dynamic_full_original.private.zip \
      --output /absolute/path/new_output_directory

外部监督命令及其原日志由根代理另封；不得在交付前自行运行此命令。输出目录父级必须已存在，输出目录自身必须不存在。BOOTSTRAP 只加入已绑定的自有 source 目录；不导入原科学包。来源 ZIP 必须匹配固定3,195,335 B pin，无需重新运行原实验。

所有 source/AST 状态见 SOURCE_FREEZE 和 STATIC_SOURCE_REVIEW.json；AST不是数学资格。COMPLETE_WITH_UNRESOLVED 是完整负/未决结果，不能翻译成角点证明通过。源码预算或证据写入失败都保留实际前缀，不能事后改菜单补跑。

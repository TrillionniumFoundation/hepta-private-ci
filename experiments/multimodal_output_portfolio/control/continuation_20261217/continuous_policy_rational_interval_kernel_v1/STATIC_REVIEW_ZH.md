# 静态核对记录

记录仅覆盖源码阅读与字节准备，不是执行证据。未 AST、compile、import、科学运行。

- interval_kernel.py 的三个profile名字与 frozen shared90 v2 原字一致；mean、MV、implicit分别评价，没有平均三个profile。
- 正指数固定32项、8/1平方；负指数倒数向外。tanh0及相等logit两端不裁剪运算次数。
- Q80比较将 h(k/Q80)≤rhs 写为 k·(72Q80²+k²)·rhs.denominator≤rhs.numerator·64Q80³。固定80步后相邻格点，低端≤、高端严格>；零点也按完整菜单处理。
- conditional moments除真实W的包围；root使用真实总质量1的独立恒等式。m/s分别交各自支持，s使用平方端点；variance与rhs保持精确有理数。
- physical_law不删叶；原两个chance为1/2和1/4。quality以quality−κ为中心化系数，负系数交换概率端点；原text恒定行严格0。
- head_bounds不认证115共享参数来源；候选admission必须另行完整绑定，不把72套独立preactivation视为共享头证据。
- 功能脚本有45固定记录及精确具名计数。toy阈值只用于功能测试；实际原32κ、δ/γ不在该测试中改写或声称通过。
- 功能输出必须fresh且owned；失败不能写入既存目录。source/kernel导入前后全字验证、禁止pyc。失败计数是实际前缀；RECEIPT明确分开固定菜单与observed。
- 原全90 v1/v2、旧lower/upper、Torch路线和其他已冻结件未改。

独立同伴已读主理论61031c5…第3–6节并确认主体链，提出二阶矩平方支持及倒数正下端须明确；附录e4a77a…已补足。kernel及功能runner源已送静态互审；本记录不把尚未收到的源码互审意见当完成。ROOT还需全文审源及本合同，且ROOT唯一可执行一次固定功能菜单。

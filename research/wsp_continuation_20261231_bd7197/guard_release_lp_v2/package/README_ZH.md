# TRAIN30 固定错误保护删除反事实

这是只读取原保存三份有理记录的新执行源包。Root是唯一派发者，当前科学许可为false。

核心入口 source/run_science.py；worker run_once.py；外层 root_outer.py。协议与数学范围见 PROTOCOL.json、METHOD_ZH.md、RESOURCE_PLAN.json。原exact LP和原独立409行checker原字复用，新checker独立核对所有保留行与新对偶。

顺序固定：create-only byte stage → metadata → 独立source review与Root actual admission → science一次 → 完整失败或成功保全。metadata不导入source模块。三个原输入的准确路径和SHA在INPUT_REQUIREMENTS.json；stage复制到新case，不修改旧原件。ROOT_ADMISSION.template.json不能直接执行science。

两臂为405行四guard删除与387行22guard删除；两者均以原IDEAL.CHECK点起步。旧LP不重跑，新保存基线KKT核验显式计费。原近镜像实际负结果不替代这两项新LP，不推定新的解。

不可将process完成当成两臂最优验收，不可将连续结果当F32、actual binary64或完整轨迹NDU。所有原版本、失败与条件限制保留。具体Root请求和完整冻结身份由同一delivery提供。

V2 修正独立检查器的角色声明：原354条实际为8 selected_static_truth、90 correct_static_old_sign、256 dynamic_old_sign。V1真实失败与原件保留；失败发生于独立输入检查，旧KKT核验和两个新LP均未调用。V2仅修角色断言并换新身份、目录，保留同一数学与全部资源门。

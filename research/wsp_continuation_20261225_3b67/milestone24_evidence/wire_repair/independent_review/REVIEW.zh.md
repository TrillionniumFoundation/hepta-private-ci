# event 合法动作 wire 修复：独立只读审查

所读最小 diff、菜单修订及固定首失败 world 结构入口未见阻断。这是源码静审，没有导入研究模块、打开真实 world 内容、执行 fixture、重算 PMF、阈值或模型；root另行完成的动态资格不由本审替代。

合法动作 wire 严格要求递增、不重复的 Python int 索引列表，所有索引属于0..5，并精确等于 graph 原六 bool mask 真项投影。tuple、bool、float、负值、越界、重复、乱序及缺/多动作均拒绝。内部 legal 仍来自原 graph mask，后续 legal_q、原 action、terminal 与 rank 数学不变。

原 rows_for 对齐真实 index-list；原两项mask拒绝改用追加动作或bool，保留含义。新增8负例覆盖tuple、duplicate、unordered、negative、out-of-range、float、旧bool-mask及错集合。计数从14/64（17返回47拒绝）变成15/72（17返回55拒绝），没有删除原数学断言或把旧失败重标成功。

STRUCTURE_REGRESSION仅接受6个固定输入并逐pin核验，恢复554物理/569augmented结构，只将保存的9个正占用值转成Fraction。baseline JSON容器需要读取，但root_joint_pmf不数值解码或传播。阈值行按原manifest核验；首次join须完整9行、6继续赋值、原by_tick且无unproved。第二次仅内存换旧bool wire，必须精确拒绝EXACT_LEGAL_ACTION_INDEX_LIST；原rows和输入bytes后门相等。外层来源/环境/输入after与可信终态仍需独立核，不由两次join推出128世界event结果或任何模型质量。

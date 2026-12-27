# B49 固定177三臂独审：科学逻辑可接受，两个控制阻塞

对象 c4f6ea9ffd740dc9da1c35d0115fc7e3d172f7cba7411c128bee7765f6e95d10。11源码、18输入、378依赖共407 pin全核；保存 reviewed_c4f6 原件。原四份数值源码从ZIP按SHA只读提取，未导入worker、未解析模型JSON、未调用Actor/DP。pin核验CPU .132467351秒。

科学范围通过：三个完整已存末点由identity_v2绑定，同nonnetwork与非B49逐字段检查；完整原NumpyPolicy/两个public_features/prior_mass以AST原定义运行。50输出中Q列4/5、belief/logit列6/7可变，余46字对同次baseline逐字对照，2×76984×46=7082528。第一合法最大值用np.where(mask,q,-inf).argmax，原prepare_law再强核真正bool mask、至少一合法动作、严格DAG。原Fraction DP为终态奖励或sum p*(child_value-fee)，概率按原存储字精确归一化，无新折扣。1062 DP、461904更新与461904配对差正确。pair方向及动作矩阵行=被减臂/列=第一臂正确；根均值按世界等权、状态最坏另报。旧55/50拒绝、177曝光与非candidate-own两律限制不可被本轮均值覆盖。

## B1 必须修：父终态schema和失败保全

run_once.main成功表达式仅看两个scientific_completed布尔值。counts={}或[]也会接受；非空list entry/worker会在读文件try外.get抛异常，因而不保证PARENT_RESULT。独立 check_parent_schema_pure.py只提取一条保存AST表达式，用4个纯内存例证确认；PARENT_SCHEMA_PURE_RESULT.json，CPU .002506673秒，0父launch/Actor/DP。

建议纯validator先强核mapping、schema/key/本次协议pin/status、177世界，EXPECTED每项为非bool非负int且精确匹配；额外AST/模型解析计数也明确合法集合；entry/worker计数一致、errors/partial/denied为空。两终态显式带协议pin。任何解析/准入异常落parse_error及UNKNOWN/FAILED，父仍保存wait4与前缀，失败后不对未验证对象.get。补fake child真实写malformed/list/缺字段/错协议/错计数，不重跑科学调用。原三fake只测退出和信号，尚不覆盖本问题。

## B2 必须修：create-only账本的目录同步

durable只fsync文件，root.mkdir也未fsync父目录；这还不构成断电后持久的单次claim屏障。最小改动：创建execution root后fsync父目录，CLAIM/PARENT_INTENT创建并fsync内容后fsync所在目录；Evidence首次建目录/文件名同步相关目录项，既有块fsync继续复用。科学输入/算法不变，只需控制合成验证。若不承诺断电恢复可明确收窄，但不应继续将现状称为完整durable claim。

父300秒为等待阈值，TERM2/KILL回收5另计；worker自止160、CPU软180/硬185不可混作严格总CPU。当前不准入，等待v2控制差分与H48同次捕获方案；三个已存参数、177输入、两律及Actor/DP次数保持。

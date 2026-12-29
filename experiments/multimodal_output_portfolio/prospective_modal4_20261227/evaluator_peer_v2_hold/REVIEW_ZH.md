# N7 G/R/T/S V2 独立源码审阅：HOLD

## 确切阻断

冻结科学源为 735052e06ae5cb3217c2960542ff9998d340a84c74dfe051ff1143ff9d2c6b6d，执行器为 1c156c943149982d9993ebcd9e45b5c04e21b593f470d634bdff9055d27d6505。本审阅发现一处确定的评分接口错误，不能接受该版本实际评分。其余所审新接口没有发现另一个确定阻断；这不是运行成功声明。

source/n7_score.py:52 把 mm4_fees.record(...) 直接传给 pe_contract.digest。后者只调用普通 json.dumps。原 mm4_fees 的 per_row/record 返回真实 Fraction，包括 static_total、terminal、current、dynamic_root、critic、entry_delta 等，因此该值不能这样 JSON 编码。另一方面，G 保存 GENERATION_RETURN.json 时使用 mm4_public.save(project(...))，已把分数转为 numerator/denominator 字符串映射；S 读到的 item['fees'] 是此保存投影。

最小新版本应显式使用同一 producer 投影，再比较完整费率，不转换为浮点、不删门、不改价格。错误位置在77个目标处理完成后、首个 hard score 前。本次只静读发现，没有打开N7目标。原V2不修改，修订和有限纯ABI回归另存。

## 阅读和身份范围

完整读过十四个新runtime模块、execute_n7.py与n7_supervise.py；核对CLI、模板、manifest及阶段控制。重新全文读取五个桥helper（contract/public/forward/prediction/objective），checkpoint的load_words段；其余checkpoint继承之前独立审阅的原字。针对消费ABI读取MM4 fee/public、Session/read_all、GraphView materialize/restore_live/compare_original与原窗口准入。READ_LIST逐文件区分完整与局部阅读，未将其他继承源记为本次重新全文语义审查。

独立静态程序完成578检查：177科学成员、3执行器成员、218发布成员共1,964,172B；128Python仅AST。B2原80、窗口25、GPU V3的40源码+原MF+4metadata、6桥helper均与原目录逐字一致。没有import/运行候选、模型、codec、native、target、normal START或Git。

## 跨阶段及typed ABI

G准入实际exporter normal/39成员完整档/58数组声明，再核前置encoder lock、selector原publication、七窗口collect、独立GPU准入与56份公开输入。原ROG checkpoint路径保留；desktop副本仅用于窗口准备。G的35phase为7个公开输入和28个row/arm实际前向。

R先核同一G的完整normal、source-after和两档，随后全typed节点及112硬payload字节读回，0模型/codec/评分重放。GraphView.materialize保留class标签和原字段，packet.identity确为实字段。S的完整row恢复使用27注册类、不可变数组和alias/topology逐字比较。当前MM4 Session.index确有bytes/sha256，不使用早期legacy scan_log不存在的字段。

T须先准入同一G/R才消费root的35原件packet。source attempts含FAILED/UNKNOWN与35接纳原件分开；create-only安装并完整读回。原descriptor名字private/targets/m.raw和新rowXX/targets/m.raw按bytes/SHA显式映射，不继承B首次失败的拼路径错误。operator私有窗口生成和历史CSV暴露仍披露。

S在G/R/T后科学ReleaseOnce执行7 descriptor read/parse/admission及28 payload read/decode，共77调用。attempted/returned分开，无源重试或postcheck。保存归档里目标原字的完整性读取另列，不能宣称整个任务历史只有35次目标读取。这些是源码合同，当前没有N7实际成功pins。

## 固定臂、费用和范围

B2冻结四臂是baseline mask0、shared mask9、independent Direct mask9、development-selected shared mask9。重复臂保留；测试不换方法、不LP/DP/更新、不按测试收益选赢家。静态臂真实只执行mask中选定的模态块。三组同容量owner/critic与58数组同源，Direct是独立开发训练和开发选定mask；公开生成输入和固定费用映射相同。

实际均为静态：G=7×17+7×(19+23+23+23)=735，35phase；28bundles/112payload。S=77+9×28+24=353，30phase；0physical tick、0native session。一般动态分支若另有真实冻结模式要求，逐行使用保存状态/事件词，fresh4LINEARIZE、23原回调，不复用factor；不能把本次静态矩阵称动态检验。

P17四视频和P37三视频权重分别4×1/8、3×1/6；聚类单位2，不是7IID participant。旧whole CSV访问、未知全项目目标史及未知预训练重叠保留。规范单路径费用与实际离线四臂枚举、GPU、持久化和normal耗用分列，不宣称硬件价格已标定。

## 保存和资源边界

preserve returned failure会显式拒绝成功；source-after、child完整两流、science/control全档、最终normal缺一不可。失败前缀不替代成功全档。四阶段key/output分开，不自动启动后继或循环重试。G/R work1800/normal2400，T180/480，S1200/1800；每进程2GiB、1CPU、nice15、每流2MiB。磁盘/归档限额是固定准入，不是实测成功保证。

仍缺真实GPU metadata lock与十源、旧UNKNOWN会话正规收口、七窗口/28F32、前置selector绑定及root实际G/R/T/S出版。GPU V3的源码peer不代替纯13或环境成功；desktop RTX4060也不能填成冻结T4身份。普通F64返回不等于全IEEE外包、未执行质量/收益/延迟或人群泛化保证。

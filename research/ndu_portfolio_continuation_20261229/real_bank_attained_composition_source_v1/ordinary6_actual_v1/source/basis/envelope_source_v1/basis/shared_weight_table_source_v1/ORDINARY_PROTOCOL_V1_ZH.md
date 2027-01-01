# 共享 N32 表 ordinary8：固定源计划与范围 V1

状态SOURCE_ONLY，未AST/import/实例化fixture/构表/求值/测试/provider/ref。
tests/test_shared_table_family.py::SharedWeightTableTests使用标准MODULE_UNITTEST，无main guard或新runner。
标准unittest按test_01..test_08顺序执行；一个class内同一隔离线程、一个正预算Work和同一PreparedFamily/Session/Journal。
最后一方法有意使Work永久expired，不乱序、并行或恢复该对象。

## 固定正向

setUpClass复用原synthetic_inputs.py (fa989a798f56378a4c496026485ec1bfc6043191) 的两份明确synthetic I/S原字。
原prepare一次；新共享prepare一次，固定N32和33次真实原h1；同一cell先采w=(1/2,1/2)，再采w=(1,0)。
两个sample各内部调用一次新evaluate_point，不另调用旧point或旧sweep。
每点完整2478节点、7844service、2415TAIL；binding为slot35/progress(0,2,2,0)/tail_mode=true。
每点query=45812完整图+1当前WAIT=45813，全部原字、索引及全部a-/a+/q-/q+和74个P/S行保存在Journal。
构表完整Problem/Solution/counters和table输出原ASCII原文；summary及最后snapshot标明实际计数和阶段。

## 八项固定方法

1. 一次构表33原h1、原记录、同Work及累计counter；两个point前后原counter不增。
2. 原PointEvidence类型、两不同w、真实slot35 WAIT及独立TAIL三pair、Cn/T修正和完整政策。
3. 有界metadata reader对两点逐字段重组，比较signed端点、terminal、selection、policy原字/hash、fee、child版本；各一次截断拒绝。
4. 两点全部45813 query、连续索引、实际TAIL行和完整P/S逐项比较。
5. 重复构表、错expected session、错Session/Work、未归一、bool和已耗尽point次数拒绝；原件不删，h1不增。
6. stale cover和未证明prune拒绝；原head及原default函数身份不变。
7. 零预算Work在98304 entry拒绝，成功units0、attempted98304，无h1。
8. 用第二点已返回对象做一次收费编码，在局部完整raw返回后的原Work.check抛OptimizationDeadline。
   验证全部实际raw、完整valid prefix及原异常对象，旧Journal/head不变，不重新求任何NDU值。

## 预定调用

原family prepare1返回；共享prepare3入口（1返回、重复/零预算2拒绝）。
新evaluate_point6入口（sample内部2返回，错误版本/两非法权重/attempt帽4拒绝）。
新sample_cell3入口（2返回、1stale）；原new_cover1返回；原prune1拒绝。
所列API总15入口含2个内部evaluate，7返回、8拒绝；内部point不得再次加计成额外科学求值。
原quality reader2返回；build_grid1返回；原tree.solve33返回；完整N32 numeric.sweep2返回。
point attempt最终4；cap拒绝不增至5。cover event最终4，失败prune计入，stale不增加。
另有require_session纯门2拒绝、metadata fee reader1次、numeric reader4次（2完整/2截断）。
numeric_words生产内2返回，另1次局部完整编码后末检查失败；后者没有solver/sweep/query。
实际不符须如实失败，不改门。无模型、owner、native子进程或provider。

## 预算与时间

正Work沿原100M及300秒最大绝对deadline；零预算对象limit0，不重建正Work。
正向原family+共享表+2点+3cover上界88174833。
七个前置拒绝费用102400/102400/103168/103104/102528/102656/98560。
末编码额外98304+815424+2*3713844=8341416；正Work整体<=97231065，余量2768935。
零Work成功units0，attempted另98304。
普通断言、保存字节的metadata解码和输出属于测试宿主操作，另受同次监督CPU/墙钟/AS门，不描述为免费物理计算。
source Work计数产品reservation；metadata reader不调用candidate/inverse/数值oracle。
当前不改变原20s科学/5s清理/45s外层或512MiB AS，也未证明重型class能在旧短墙钟内完成。
具体RUN由Runtime按冻结源/实际路线绑定；超时保留失败，不自动加时或重跑。

## 原件交付范围

正常Journal26件：2member准备4、共享5、3cover、2point各7；全部point原字在进程内逐字段验证并保持至suite结束。
stdout完整交付h1 aggregate（<=206881B）与table（<=65536B），加有限summary/最终Work；正常总帽327680B。
late编码的完整raw在caller trace验证，最终summary报告实际prefix长度、完整性及expired。
ordinary不经stdout外存全部两点Journal，明确full_point_journal_delivered=false；不能将8方法通过称为完整两点可回放科学归档。
全新point布局103件/45776896B原件仍须调用者/Runtime另行持久化；混用旧point时完整Journal保守66158592B<64MiB，不用unit日志替代。未知异常文字/I/O仍服从监督硬帽。
两父去重后原字已有2314622B；最终源仍须重核实际input/expanded/archive帽。
本计划不修改旧2MiB input或4MiB expanded门、不BUILD、不另建执行框架，也不借父ordinary通过当新接口通过。

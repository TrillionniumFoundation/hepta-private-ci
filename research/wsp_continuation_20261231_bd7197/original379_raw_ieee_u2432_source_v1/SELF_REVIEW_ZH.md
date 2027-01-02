# 作者静态自审与尚未关闭的门

1. 原始域：新field结构只要求candidate/current旧48逐bit相同；原parent允许旧块不同、posterior为0，完整父成本仍含所有48列。保存domain binder重建379行及old_cost，不能用当前字段重基线预算。
2. 算术：共同格2^-1223，96项P/Q非负拆分，不以相消后的净值界代替部分和界。TINY完整196D*2^149。38-limb扩展原9helper，移位临时区与源固定不重叠；只有完整循环后copy-back。
3. 预求值：所有select两分支算式自身有界；decode32/64的e=0分支先select再减1；移位的32-r总在1..32；形状门在任何header读取前。任何域失败不消费旧decoder记录。
4. 输入/输出：148864B原字输入；231296B输出。全量清零、355完整比较、最后scratch清零。supported math false仍完整354保护；status2/3、trap或外部未知整块拒绝。
5. 原SDK：普通path artifact、固定byte ABI。实际程序无document.exports，future workload显式foreign_buffer_exports。Baseline VM真实投影生成prepared；两个native不得与未投影planned作错误比较。
6. 来源：任何旧历史包的文件数量不作本包身份；仅SOURCE_FREEZE逐文件原字是新闭包。原Guard48真实96/96和旧u512不授权新2432bit路径。新21边界计划没有执行。
7. 成本：原data解码/分数重建/参考与原生循环都是新工作，分阶段计费。真实SDK燃料、wall、artifact上限尚未绑定。未选候选、未取得新Core、未运行参考或输入提取器。
8. 当前限制：生成后仍需独读全部Core/ABI/CFG，审实际原354来源、正常profile、私有输入SHA、完整expected、raw返回和所有外部退出。source通过不能替代以上门。

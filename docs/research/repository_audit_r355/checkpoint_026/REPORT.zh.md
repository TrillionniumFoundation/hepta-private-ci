# 固定85f审计检查点026：参数持久化与Cell拆分候选

固定85f378d4738b655294ff3b31647a2817ba87232c；父ef9f2be9d51b02962cd923a47c077079548c7f15。

8件2828行/102029字节全文。真实durable registry保留锁、外部anchor、frame/count/byte上限与失败poison；V2 proposal、typed split与topology投影仍是需要独立接受的数据，不执行权重更新/迁移。

本快照cell_split_candidate.rs有明确前置限额顺序缺口：propose先sort后查128 mapping上限，verify先clone后限长。仅记录源码可达顺序和保守修复范围，不声称生产事故或已修最新main；完整合法映射/identity规则不需改变。

新增339+继承385=724唯一路径；总29670中28946身份/未读。hepta/src新增291+继承185=476，剩441/917。外部tests不因mod声明算全文；0H、科学、编译、测试、普通ref。

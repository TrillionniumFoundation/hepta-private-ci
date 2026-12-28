"""Carry every historical requirement forward. Local witnesses do not change a deployment status."""
import csv
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
OLD=D.parents[1]/'decentralized-cell-learning-r14-20261213'/'audit'/'obligations.csv'
NEW={
3:('consensus','固定候选的 37 个历史源文件中 Cargo.lock 仍有差异，60 项原始联合检查一致。'),
4:('uniform','预留的两项 V2 试验使用同族预算。新增对部署价格和比例的同时下界，仍无独立未来窗口。'),
5:('adoption','先提交程序再生成 256 题，仍为研究者选择的生成器。'),
6:('chain','仅边际均值不足。四域相关性反例和逐组条件前提已分列。'),
8:('chain','固定创世与诚实持久见证条件下跨进程复算。独立创世仍能重复登记。'),
9:('adoption','按满额候选搜索和动作扣费，额外门槛 0.3 时资本降至 19.65。真实成本未知。'),
10:('online','本地接口提案已在模拟库消费并重算终态，未完成跨机构唯一采用。'),
11:('online','两项开发账本试验外另做四路零售计分，零成本完美策略上界 9.684。没有实际结算。'),
12:('consensus','给定二值信用上界及交付期限后可精确算竞争概率。真实资源尾界待测。'),
13:('consensus','启动与信用单位上界仍为模型输入，未核实全体合法成本。'),
14:('consensus','从启动到共同交付推出条件进度，不等同于原生链增长。'),
15:('consensus','稳定区段质量仍需单独的计数和祖先关系假设。'),
16:('consensus','二值模型下得到越界概率，原生首次分歧到该事件仍需映射。'),
17:('consensus','排队上界按 20731 条服务路径复核，实际网络延迟上界未绑定。'),
18:('consensus','允许可预测暂停及恢复债务。288 种暂停未覆盖自由进出网络。'),
19:('consensus','交付有效进度阈值及 756 个二项尾概率已复核。'),
20:('consensus','初始距离仍是外部约束，不能从后继个数单独推出。'),
21:('chain','同一模拟族预留累计 1/30，持续风险仍需同一创世及全历史条件控制。'),
22:('consensus','未测混合资源单位，也未用模型收益替代物理校准。'),
23:('consensus','在 60 个模型点接入原始检查器，未取得全执行映射。'),
24:('consensus','延迟敏感性已精算，实际时间和目标信用映射未核实。'),
25:('recursive','固定基底能递推并撤回，近并列仍需纠正。隐藏层单步精确性另见 refit。'),
29:('transfer', '20 严格折与 10 个手写数字块重训，另复核精确近邻。缺外部独立复现和同底座模型实测。'),
30:('native','HIA 机器码实际驱动局部状态。未在正式 Rust 模型持有者中消费。'),
31:('retrieve', 'τ² 上编辑后短 BP 省时，手写数字上精确近邻超过同宽两法。未证明通用替代。'),
32:('bridge','标准输入可接授权事件，模拟四源历史已测。没有真实服务和身份。'),
33:('adapter','原生历史摘要与撤回重算匹配，实跑限于本地接口。'),
34:('induce', '由守恒条件识别出积木域唯一接口。其他三域无解，未证明七类细胞分化。'),
35:('online','把四路提案输入模拟订单方法并独立复算。全局成功筛选未超过保持不动。'),
36:('adapter','两读进程、四个来源、崩溃恢复、延迟重放均测，消费点为本机 SQLite。'),
37:('kernel', '三路各一字节，HIA 全 2^24 种低位输入和 15607 条留出复核。跨主机语义尚未测。'),
40:('organize', '同通信下有预算换路优于九档票。但相对两票同意对照的户均差区间跨零，尚未正式消费。'),
42:('parallel', '四域全部 32 个起点单源自适应 12 步内恢复。并发可缩短部分等待，未证明总样本节约。'),
43:('online','四路影子学生端到端 89.375/114，保持不动 96/114。8 个顺序复用同卡。'),
44:('sequence', '教师退出后生成整段工具序列。多步与总命中存在冲突，缺实参的 3372 块不能完整核对。'),
45:('native','编译至本机直接机器码并检查局部输入，跨版本可采纳性仍缺。'),
46:('complement','同一四轮观察分布有真实收益 1/12 与 3/20 的反例。'),
47:('federated', '三进程统计合并与整来源移除后逐字节等于重训。未接入异机保密统计与正式消费方。'),
48:('scale', '固定 192 个唯一输入，8 到 32 户增加 2.699 个百分点。固定数据增节点权重完全相同。'),
49:('audit','两端评估均返回 ACCOUNT_CONFIGURATION_UNAVAILABLE，未生成新云任务。'),
55:('online','真实进程链路到模拟副本终态及独立评分通过，真实采用仍缺。'),
}
def main():
    rows=list(csv.DictReader(OLD.open()))
    assert len(rows)==57 and [int(r['id']) for r in rows]==list(range(57))
    open_ids={int(r['id']) for r in rows if r['status_inherited']!='CLOSED_LOCAL'}
    assert open_ids<=set(NEW)
    w=csv.writer(sys.stdout,lineterminator='\n')
    w.writerow(['id','obligation','status','evidence','finding','required'])
    for i,r in enumerate(rows):
        doc,msg=NEW.get(i,('audit','保持已有的局部范围。'))
        w.writerow([i,r['obligation'],r['status_inherited'],doc,msg,r['remaining_acceptance']])
if __name__=='__main__':
    main()

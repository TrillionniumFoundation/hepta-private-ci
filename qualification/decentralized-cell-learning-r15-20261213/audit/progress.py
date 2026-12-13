"""Carry every historical requirement forward. Local witnesses do not change a deployment status."""
import csv
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
OLD=D.parents[1]/'decentralized-cell-learning-r14-20261213'/'audit'/'obligations.csv'
NEW={
3:('consensus','固定候选的 37 个历史源文件中 Cargo.lock 仍有差异，60 项原始联合检查一致。'),
4:('adoption','同族两试验，合并资本 1，替换组合器资本 55897196.98。费用为代理值。'),
5:('adoption','先提交程序再生成 256 题，仍为研究者选择的生成器。'),
6:('chain','仅边际均值不足。四域相关性反例和逐组条件前提已分列。'),
8:('chain','固定创世与诚实持久见证条件下跨进程复算。独立创世仍能重复登记。'),
9:('adoption','按满额候选搜索和动作扣费，额外门槛 0.3 时资本降至 19.65。真实成本未知。'),
10:('chain','相同用途模拟消费有去重和故障重放。缺外部采用与跨机构唯一注册。'),
11:('adoption','原 V2 从预留到重建已跑两项。没有采用声明、真实结算或权益变化。'),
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
25:('refit','受限交互字典内逐步精确降损，原生一般可采纳性未证。'),
29:('refit','三个种子、20 严格折、同结构 BP 与直接法均有逐折记录。独立域复核未完成。'),
30:('native','HIA 机器码实际驱动局部状态。未在正式 Rust 模型持有者中消费。'),
31:('refit','贪心编辑准确率高于 8 轮平方 BP，低于 32 轮。未证明通用加速或完全替代。'),
32:('adapter','本地授权登记和分进程接口通过，真实外部服务端来源未接入。'),
33:('adapter','原生历史摘要与撤回重算匹配，实跑限于本地接口。'),
34:('compose','四个算子能组成支撑计划，使用人工模板，未证明七角色内生。'),
35:('retail','114 个公开任务模拟撤单，显示终局总准确率掩盖漏撤。'),
36:('adapter','两读进程、四个来源、崩溃恢复、延迟重放均测，消费点为本机 SQLite。'),
37:('native','14 个 HIA 原生程序和拟合算子在 50049 步对齐，跨平台服务仍未测。'),
40:('circuit','固定问询的净分 +16.25，但命中减少 15，低于按折挑选的复制源。'),
42:('prefix','动作历史反馈和调度树有局部优势，未见持续跨任务协同。'),
43:('retail','四教师学生 93/114，保持不动 96/114。加模拟回答的收益另计。'),
44:('complement','区分逐题互补上限和可学习路由。四次重复不足以唯一确定互补空间。'),
45:('native','编译至本机直接机器码并检查局部输入，跨版本可采纳性仍缺。'),
46:('complement','同一四轮观察分布有真实收益 1/12 与 3/20 的反例。'),
47:('adapter','取消中心锁，7895 状态未见撤回确认后旧消费。永久失联可阻塞。'),
48:('active','固定相同步数，均分可能弱于单源。可观察合法菜单时有采样优势。'),
49:('audit','两端评估均返回 ACCOUNT_CONFIGURATION_UNAVAILABLE，未生成新云任务。'),
55:('retail','订单仿真终态重放通过，尚无真实终端授权与消费证明。'),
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

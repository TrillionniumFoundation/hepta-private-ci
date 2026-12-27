from pathlib import Path

base = Path(__file__).resolve().parent
name = 'Hepta_Weight_Space_Programming_Research_20261218_ZH.md'
source = base.parent/'root_wsp_v92_continuation/publication_document'/name
text = source.read_text()
text = text.replace('## 当前结论：V92', '## 研究方法与V92已完成结果', 1)
old = '**本轮完成三项实际推进：'
start = text.index(old)
end = text.index('**', start+2)+2
text = text[:start] + '以下保留V92已完成的方法、实验和历史失败；最新执行状态与已闭合项以开头V93节为准。' + text[end:]
replacements = {
 '最新一次V90只读：114完成、2失败、0运行；adapter原字不变': 'V93只读：114完成、2失败、0运行；adapter原字不变',
 '当次训练暂停于内存门；本轮未刷新为实时状态': '内存门已通过，当前为训练/前向窗口不匹配；采集仍失败',
 '当前参数事务0模型调用，质量字段保持false': 'V11新鲜Actor/PMF已执行，正/负质量及自动inverse通过',
 '将新候选fresh Actor／PMF与inverse绑定同一预算owner': '同owner限定研究环节闭合；全套数学原生化与生产故障条件继续',
 'V9完整3072 F32字正逆；V10完整147 F64字正逆及原半径核验': 'V9/V10完整原字正逆；V11实际双候选新鲜质量及恢复',
 '参数操作通过；质量验证、全套原生化和故障原子性仍开放': '实际研究质量连接通过；全套原生化和生产故障原子性仍开放',
 '最近一次V90只读检查': '历史V90只读检查',
 '下一步把真实写回的新候选接到新Actor／PMF，绑定同一owner及失败inverse。': 'V11已完成真实写回候选的新Actor／PMF与同owner失败inverse，见开头新结果。',
 '只用257支持训练的后继消融在该固定版本仍未完成。': '只用257支持训练的后继消融在该固定版本仍未完成；f916现已完成2526/2568且旧任务996/1000，见开头新结果。',
 '本次V92交付': '上一轮V92交付',
 '## 一、Pocket4：先确认当前训练到底在做什么': '## 一、Pocket4：训练来源、历史状态和参数语义',
 '## 七、当前剩余blocker与正在推进的闭合路径': '## 七、Blocker沿革与后续路径（最新状态见V93节）',
}
for old,new in replacements.items():
    if old not in text:
        raise ValueError('missing replacement '+old[:40])
    text=text.replace(old,new,1)
title,rest=text.split('\n',1)
new=title+'\n\n'+(base/'V93_DELTA_ZH.md').read_text()+'\n'+rest.lstrip()
out=base/'publication_document';out.mkdir(exist_ok=True)
(out/name).write_text(new)
print({'bytes':(out/name).stat().st_size,'path':str(out/name)})

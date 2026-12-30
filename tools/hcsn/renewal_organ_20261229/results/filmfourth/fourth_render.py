"""Render predeclared, aggregate-only paired readouts from the fourth trial."""
from pathlib import Path
import sys,hashlib,json,os
def render(sub,primary,secondary):
    lock=json.loads(sub.read_bytes())
    raw=primary.read_bytes()
    r=json.loads(raw);v=json.loads(secondary.read_bytes())
    if hashlib.sha256(raw).hexdigest()!=v['evaluation']:raise ValueError
    if r['seal']!=lock['seal']or r['program']!=lock['program']or r['projection']!=lock['test']:raise ValueError
    d=r['arms'];pairs=r['comparisons'];tests=r['checks']
    if len(d)!=12 or len(pairs)!=69:raise ValueError
    s=[]
    def line(content=''):s.append(content)
    def row(items):line('| '+' | '.join(map(str,items))+' |')
    def table(cols):
        row(cols);row(['---']*len(cols))
    def trend(old,new):return '升'if new>old else '降'if new<old else '平'
    def brief(values):return '%d → %d（+%d / −%d）'%tuple(values)
    def p(v):return f'{v:.7g}'
    def label(r):return '精确'if r['method']=='exact'else '抽样'
    def f(z):return f'{z:.6f}'
    def method(k):return k.replace('_vs_',' 对 ')
    line('# 第四组独立英语声学核验')
    line()
    line('作者合成的英语问题共 768 条，每跳 256 条。模型输入为匿名 MFCC。程序和权重先行冻结，全部 12 臂预测封存后才按预先固定的公式读取参考字段。本文只列汇总。主体前十指候选表含正确实体，联合要求主体首位与有向路径都正确，三项再要求提交答案集合完整匹配，首答案只检查列表首项是否属于参考集合。')
    line()
    main=d['spanlocal']['all']
    line(f'预定主臂 spanlocal 的联合命中 {main["joint"]}/768，集合命中 {main["exact"]}/768，严格三项 {main["triple"]}/768，宏 F1 为 {f(main["macro_f1"])}。')
    line()
    line('## 全部预测')
    line()
    table(['臂','主体首位','前十','路径','联合','三项','集合','首答案','空答','宏 F1','微 F1'])
    for a,z in sorted(d.items()):
        q=z['all']
        row([a]+[q[k]for k in ('topic','top10','route','joint','triple','exact','first','empty')]+[f(q['macro_f1']),f(q['micro_f1'])])
    line()
    line('## 主臂的配对变化')
    line()
    line('每格为参照值、当前值以及新增正确和丢失的旧正确数。宏 F1 的变化由逐题有理数差计算。')
    line()
    table(['参照','组别','联合','集合','宏 F1 差','方向（联合、集合、宏 F1）'])
    keys=['baseguard','basefull','spanraw','spanfull','spanroot','spanguard']
    for arm in keys:
        for k in ('all','1-hop','2-hop','3-hop','old','additional','deduplicated'):
            z=pairs['spanlocal_vs_'+arm][k]
            if not z:continue
            direction=' / '.join((trend(*z['joint'][:2]),trend(*z['exact'][:2]),trend(0,z['f1'][2])))
            row([arm,k,brief(z['joint']),brief(z['exact']),f(z['f1'][2]),direction])
    line()
    line('## 相邻更新是否保留已有命中')
    line()
    table(['更新','组','联合','联合保留','集合','集合保留','宏 F1 差'])
    for key in ('span1_vs_spanroot','span2_vs_span1','span3_vs_span2','spanlocal_vs_span3'):
        for g in ('all','old','additional'):
            z=pairs[key][g]
            if z:row([method(key),g,brief(z['joint']),z['joint'][0]-z['joint'][3],brief(z['exact']),z['exact'][0]-z['exact'][3],f(z['f1'][2])])
    line()
    line('## 块级成对检验')
    line()
    line('每个连续块内 16 条共用一个符号，正负块数按块内净和计。各比较都列出全组双侧和单侧尾概率，分跳、按模板和逐项明细保留在汇总 JSON。二值差用整数计数，宏 F1 有至多 16 个非零块时同样精算，否则使用 32,767 个固定掩码并作加一估计。单侧方向为预定主臂增加。概率的解释以块内共同交换符号为前提，未作多重性修正。')
    line()
    table(['参照','指标','正块','负块','零块','单侧概率','双侧概率','方法'])
    for arm in keys:
        for k in ('topic','route','joint','triple','exact','f1'):
            t=tests['spanlocal_vs_'+arm]['all'][k]
            row([arm,k,t['better'],t['worse'],48-t['active'],p(t['positive_p']),p(t['two_sided_p']),label(t)])
    line()
    line('## 输入交集与图复算')
    line()
    z=r['coverage'];c=z['counts']
    line(f'四批官方题号共 1,824 个，互无重叠。按原 288 条训练的去主体模板，当前覆盖 {c["old"]} 条。新增训练支持 {c["additional"]} 条，仍未支持 {c["unseen"]} 条。与此前试题和完整训练投影去除相同题面或相同 MFCC 数组后保留 {c["not_prior_or_train"]} 条，进一步排除面板内重复后保留 {c["deduplicated"]} 条。')
    line()
    table(['对照来源','完全同题面','MFCC 数值字节相同','NPY 成员相同','题面与 MFCC 联合相同'])
    for g,values in r['overlaps'].items():
        row([g]+[values[k]['left_rows']for k in ('text_utf8','numeric','npy_raw','joint_text_and_numeric')])
    line()
    table(['臂','图集合一致','图顺序一致','从未命中路径种数','集合对但两字段错','给真主体','给真路径','双字段给真'])
    for a,z in sorted(d.items()):
        q=z['all']
        row([a,q['graph_set'],q['graph_order'],q['route_summary']['never_right'],q['right_set_both_fields_wrong']]+
            [q['controls'][k][0]for k in ('topic_given','route_given','official')])
    line()
    line('辅助列用参考字段单独复算，均不改变提交结果。官方标签与两字段图查询结果有时可能不同。仅按精确题面及 MFCC 字节排重，仍属于同一作者的合成语音，不能推出不同自然说话者或开放词汇表现。')
    line()
    line('## 身份与复算')
    line()
    line(f'主评分逐字节复跑。独立实现以整数多项式累积各块二值差的符号分布，以显式有理数枚举或按位掩码复算宏 F1。实际复核 {v["nonempty_arm_groups"]} 个非空臂分组，{v["comparisons"]} 对、{v["nonempty_pair_groups"]} 个非空配对分组和 {v["verified_tails"]} 组尾概率。')
    line()
    for k in ('frozen','program','weights','test','commit','seal'):
        line('- '+k+' 为 '+chr(96)+lock[k]+chr(96)+'。')
    line('- 主评分 SHA256 为 '+chr(96)+v['evaluation']+chr(96)+'。')
    line()
    line('预测程序和权重为封存端声明的身份，复核端检验清单、输入及预测文件摘要和计分。没有在评分中重跑提交方前向程序。')
    return '\n'.join(s)+'\n'
if __name__=='__main__':
    os.umask(0o077)
    print(render(*map(Path,sys.argv[1:])),end='')

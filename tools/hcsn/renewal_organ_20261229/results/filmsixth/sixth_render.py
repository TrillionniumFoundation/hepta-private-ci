"""Reproduce the sixth-panel Markdown audit from aggregate-only artifacts."""
import os,json,hashlib,sys
from pathlib import Path
def report(lock,score,verification,changed):
    cert=json.loads(verification.read_bytes())
    raw=score.read_bytes();scores=json.loads(raw)
    delta=json.loads(changed.read_bytes());manifest=json.loads(lock.read_bytes())
    if hashlib.sha256(raw).hexdigest()!=cert['evaluation']or delta['source']!=cert['evaluation']:raise ValueError
    if scores['program']!=manifest['program']or scores['seal']!=manifest['seal']:raise ValueError
    arms=scores['arms'];pairs=scores['comparisons'];tails=scores['checks']
    order=manifest['bases'].split(',')
    order=[entry.replace('/','_vs_')for entry in order]
    s=[]
    def write(t=''):s.append(t)
    def row(fields):write('| '+' | '.join(map(str,fields))+' |')
    def table(fields):row(fields);row(['---']*len(fields))
    def f(v):return f'{v:.6f}'
    def p(v):return f'{v:.7g}'
    def changes(z,key):
        if not z.get('n'):return '—'
        b,a,g,l=z[key]
        return f'{b} → {a}（+{g}/−{l}）'
    def label(k):return k.replace('_vs_',' 对 ')
    write('# 第六组独立声学验收')
    write()
    z=pairs['self5_vs_parent']['all'];test=tails['self5_vs_parent']['all']
    write(f'在 {z["n"]} 条独立抽出的官方合成语音上，self5 相对 parent 的联合正确数为 {changes(z,"joint")}，完整答案集合为 {changes(z,"exact")}，宏 F1 变化为 {z["f1"][2]:+.6f}。相应块级置换的双侧尾概率为 {p(test["joint"]["two_sided_p"])}、{p(test["exact"]["two_sided_p"])} 和 {p(test["f1"]["two_sided_p"])}。本组未显示跨块稳定的提升。')
    write()
    write('## 全部分数')
    write()
    table(['臂','主体首位','前十','路径','联合','三项','集合','首答案','空答','宏 F1','微 F1','一跳/二跳/三跳集合'])
    for name in ('parent','self1','self2','self3','self4','self5','raw','free','shuffled','capped','roleonly'):
        a=arms[name]['all']
        row([name]+[a[k]for k in ('topic','top10','route','joint','triple','exact','first','empty')]+
             [f(a['macro_f1']),f(a['micro_f1']),'/'.join(str(arms[name][f'{i}-hop']['exact'])for i in range(1,4))])
    write()
    write('联合要求主体首位与程序同时正确，三项还要求完整答案集合相同。集合只按提交内容与参考集合比较。首答案指答案列表的第一项是否属于参考集合。图复算只作旁证，不覆盖提交。')
    write()
    write('## 每一对的得失')
    write()
    table(['候选与参照','联合','三项','集合','宏 F1 差','联合双侧','集合双侧','宏 F1 双侧'])
    for k in order:
        y=pairs[k]['all'];t=tails[k]['all']
        row([label(k),changes(y,'joint'),changes(y,'triple'),changes(y,'exact'),f(y['f1'][2])]+
            [p(t[metric]['two_sided_p'])for metric in ('joint','exact','f1')])
    write()
    write('箭头前后分别为参照和候选的正确数，括号中是修复与损失。末代相对上一代的损失和相对低分对照的增益须分别解释。手工打乱对照不能替代与原始输入或父代的直接比较。')
    write()
    table(['self5 对 parent 分组','条数','联合','集合','宏 F1 差'])
    for key,values in pairs['self5_vs_parent'].items():
        if values:row([key,values['n'],changes(values,'joint'),changes(values,'exact'),f(values['f1'][2])])
    write()
    write('## 提交发生变化的子集')
    write()
    write('按已冻结输入顺序逐项比较提交的主体、路径、答案列表和去重集合。只有最终输出的变动可以由这些记录判明。内部曾使用新列但结果不变的情况没有独立逐项标记，不将其计入变化样本。变化子集的分数与所有题等权的主结果分开。')
    write()
    x=delta['pairs']['self5_vs_parent']
    table(['self5 对 parent','变化条数','联合','集合','子集宏 F1 差'])
    for k,desc in [('subjects','主体首位变化'),('relations','有向路径变化'),('field_union','两字段变化并集'),
                   ('answers','完整答案列表变化'),('answer_set','答案集合变化'),('fields_no_set_change','字段变但集合未变'),
                   ('order_change_only','只改答案次序'),('set_change_only','字段未变但集合改变')]:
        v=x[k];row([desc,v['n'],changes(v,'joint'),changes(v,'exact'),f(v['f1'][2])if v['n']else'—'])
    write()
    write(f'两字段变化位于 {x["block_support"]["field_union"]} 个物理块，答案集合变化位于 {x["block_support"]["answer_set"]} 个物理块。其余 10 对的变化子集详见汇总 JSON。')
    write()
    write('## 同名记录对照')
    write()
    write('该组预先固定了独立于主评分的同名电影诊断。只对一跳正向、多年份片名且存在目标属性的记录，按连续源记录或年份作选择。每条对照全组使用同一规则，没有逐题按参考答案选规则。')
    write()
    table(['来源','并集正确','多年份主体','多年份且不合','至少一个记录段恰好匹配的差异','候选非空集合超过一种'])
    for k in ('__reference__','parent','self5'):
        u=scores['diagnostic_only'][k]['union']
        row(['官方主体和路径'if k=='__reference__'else k]+[u[t]for t in
            ('union_exact','multiple_years','mismatch_with_multiple_years','mismatch_with_exact_record','multiple_distinct_nonempty_sets')])
    write()
    table(['来源','记录选择','完整集合正确','修复','损失','F1 上升数','F1 下降数','宏 F1 差'])
    for k in ('__reference__','self5'):
        for method,desc in [('first','首个'),('last','末个'),('earliest','最早年份'),('latest','最晚年份')]:
            v=scores['diagnostic_only'][k]['controls'][method]
            row(['官方主体和路径'if k=='__reference__'else k,desc,v['exact'],v['fixed'],v['broken'],v['f1_up'],v['f1_down'],f(v['macro_f1_difference'])])
    write()
    write('同名诊断改变的是图读取口径。完整集合命中数上升可能伴随宏 F1 降低，不作为模型权重增益。')
    write()
    write('## 重叠、相关性与复核')
    write()
    c=scores['coverage']['counts']
    write(f'六批共 4,128 个互异的官方位置。第六批按每跳 16 块、每块 16 条取样。训练和此前五组精确 MFCC 排重后保留 {c["without_mfcc_overlap"]} 条。训练和此前四组题面排重后保留 {c["without_text_overlap"]} 条。进一步排除本批内部重复后保留 {c["deduplicated"]} 条。第五批只核对无标签 MFCC，没有解码其题面或标签。整份官方文件须校验字节摘要，并扫描换行定位选中行。')
    write()
    write('全组有 48 个块，块内共同翻转配对差异的符号。二值量用精确计数，宏 F1 非零块不超过 16 时精算，更多时使用固定 32,767 个掩码并作加一估计。结果未经多重性校正，需要块级符号可交换假设。来源仍是同一作者合成音频，不能外推为独立自然人的录音。')
    write()
    write(f'主评分两次重跑字节一致。第二个实现检查 {cert["arms"]} 臂的 {cert["nonempty_arm_groups"]} 个分组、{cert["compared"]} 对的 {cert["nonempty_pair_groups"]} 个配对分组及 {cert["block_tails"]} 组尾计数。提交程序、保护与声学键的身份来自事先封存声明，核验端不执行前向。')
    write()
    for k in ('frozen','program','guard','bank','test','commit','seal'):
        write('- '+k+' 为 '+chr(96)+manifest[k]+chr(96)+'。')
    write('- 评分输出 SHA256 为 '+chr(96)+cert['evaluation']+chr(96)+'。')
    return '\n'.join(s)+'\n'
if __name__=='__main__':
    os.umask(0o077)
    print(report(*map(Path,sys.argv[1:])),end='')

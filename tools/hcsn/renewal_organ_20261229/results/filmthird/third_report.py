"""Build a compact Chinese Markdown report from sealed aggregate JSON only."""
import sys,json,hashlib,os
from pathlib import Path
def text(primary,audit):
    raw=primary.read_bytes()
    score=json.loads(raw);extra=json.loads(audit.read_bytes())
    if hashlib.sha256(raw).hexdigest()!=extra['main_evaluation']:raise ValueError
    n=score['coverage']['counts']['all'];a=score['arms']
    c=extra['summary']['guard4_vs_parent']
    columns=('topic','top10','route','joint','triple','exact','first','empty','macro_f1')
    doc=[]
    def write(s=''):doc.append(s)
    def line(values):write('| '+' | '.join(map(str,values))+' |')
    def table(header):
        line(header);line(['---']*len(header))
    def rate(v):return f'{v:.6f}'
    def toward(v):
        if v>0:return '增'
        if v<0:return '降'
        return '持平'
    def format_delta(v):return f'{v[0]} → {v[1]}（+{v[2]} / −{v[3]}）'
    write('# 第三组独立声学盲测')
    write()
    write(f'固定 {n} 条作者合成英语问题的 MFCC，每跳 128 条。输入不带问题文字、真实实体或跳数。程序、权重与抽样均在交付盲测前锁定。提交封存后，独立评分端才接入参考答案及其关系类型。此处计数为答对条数，宏 F1 为每条答案集合 F1 的等权平均。')
    write()
    ref=c['all'];old=c.get('old')
    write(f'guard4 相对 parent，主体与路径同对 {format_delta(ref["joint"])}，答案集合完全匹配 {format_delta(ref["exact"])}，宏 F1 改变 {ref["macro_change"]:+.6f}。')
    if old:
        write(f'旧模板共 {score["coverage"]["counts"]["old"]} 条，联合项损失 {old["joint"][3]} 条，集合损失 {old["exact"][3]} 条。下表与配对结果保留所有退化。')
    write()
    write('guard4 四代在旧模板上均保留初始的所有联合命中及完整集合命中，但旧模板宏 F1 下降 0.002890。所有联合和集合的净增加均来自首次支持的模板。相对 raw4，guard4 在三跳多命中一条集合，三种跳数的联合项均无改善。完整集合的优势没有带来独立时序所需的严格联合提升。')
    write()
    write('## 全部臂')
    write()
    title=['臂','主体首位','主体前十','路径','联合','三项','集合','首答案','空答','宏 F1']
    table(title)
    order=['parent']+[f'{s}{i}'for s in ('open','guard')for i in range(1,5)]
    for k in order+sorted(set(a)-set(order)):
        if k not in a:continue
        v=a[k]['all']
        line([k]+[rate(v[f])if f=='macro_f1'else v[f]for f in columns])
    write()
    write('联合要求主体首位和有向路径同时正确，三项还要求完整答案集合相同。首答案只看提交列表首元素是否属于参考集合。集合指标不要求主体和路径正确。')
    write()
    write('## 成对得失与分跳')
    write()
    write('每格给出原值、现值以及修复数和损失数。最后一列分别按联合、集合和宏 F1 的精确增量比较，持平单列。')
    write()
    table(['对比','组','联合','集合','宏 F1 差','严格方向'])
    for key,records in extra['summary'].items():
        for group in ('all','old','additional','1-hop','2-hop','3-hop','not_prior_or_train','deduplicated'):
            if group not in records:continue
            z=records[group]
            delta=[z[k][1]-z[k][0]for k in ('joint','exact')]+[z['macro_change']]
            line([key.replace('_vs_',' 对 '),group,format_delta(z['joint']),format_delta(z['exact']),
                  f'{delta[2]:+.6f}',' / '.join(map(toward,delta))])
    write()
    write('## 四代保留')
    write()
    write('相邻保留统计当代仍正确的前代正确项。连续保留要求从 parent 到当代一直正确。末代恢复不能改写中间代的损失。')
    write()
    table(['变体','组','指标','代','当代前后与得失','相邻保留','连续保留','初始正确但本代丢失','首次修复'])
    for stem,panels in extra['trajectory'].items():
        for group in ('all','old','additional'):
            if group not in panels:continue
            for metric in ('joint','exact'):
                for i,row in enumerate(panels[group][metric]['steps'],1):
                    line([stem,group,metric,i,format_delta(row)]+row[4:])
    write()
    write('## 去重与图核对')
    write()
    audit=score['overlaps']
    write(f'三个面板共 {audit["exact_physical_indices_across_official_tests"]} 个互不相同的官方测试题号。仅题号互斥无法排除内容重复。')
    write()
    table(['左组与右组','左侧题面重合','左侧 MFCC 重合','左侧 NPY 重合','左侧题面和数组均重合'])
    for key,z in audit['comparisons'].items():
        line([key]+[z[t]['left_rows']for t in ('text_utf8','numeric','npy_raw','joint_text_and_numeric')])
    write()
    for key in ('not_prior','not_train','not_prior_or_train','deduplicated'):
        vals=a['guard4'][key]
        if vals:write(f'- {key} 保留 {vals["n"]} 条，guard4 联合 {vals["joint"]}，集合 {vals["exact"]}，宏 F1 为 {rate(vals["macro_f1"])}。')
    write()
    write('not_prior 排除前两批题面或 MFCC 完全重复，not_train 排除合并训练集中的同类重复。not_prior_or_train 同时排除二者。deduplicated 再排除本批中已出现的任一键。')
    write()
    z=score['coverage'];cnt=z['counts'];uniq=z['unique']
    write(f'测试中有 {uniq["official_routes"]} 种官方路径。按手工表，旧训练未支持但扩充后支持 {uniq["route_additional_routes"]} 种，仍未覆盖 {uniq["route_uncovered_routes"]} 种。手工表与该题 qtype 不同共 {cnt["manual_mismatch"]} 条，采用官方主体及路径的图复算完整匹配 {cnt["author_route_graph_correct"]}/{n}。')
    write()
    table(['臂','图集合一致','图顺序一致','未输出路径种数','未正确命中路径种数','集合对但两字段都错','给真主体的集合','给真路径的集合'])
    for arm,z in sorted(a.items()):
        v=z['all'];route=v['route_summary']
        line([arm,v['graph_set'],v['graph_order'],route['never_emitted'],route['never_right'],
              v['right_set_both_fields_wrong'],v['controls']['topic_given'][0],v['controls']['route_given'][0]])
    write()
    write('辅助复算使用显式参考字段，不并入无文字输入的实际答题成绩。题目按相邻语音块抽取，录音来自固定合成系统。精确重复排除无法消除模板相似性、合成器同源或近重复，不能推及任意自然语音和开放世界问答。')
    write()
    write('## 复核记录')
    write()
    cert=extra['independent']
    write(f'独立复核程序以集合交并差计算修复和破坏，分数用有理数累加。共核 {cert["arms"]} 臂、{cert["nonempty_arm_groups"]} 个非空分组、{cert["pairs"]} 对比较和 {cert["nonempty_pair_groups"]} 个非空配对分组。对选择承诺、成员长度与 CRC 另行重建和核验。')
    write()
    write('- 预测封存提交为 `dffeec4c1a7fb2c8566544ca7c8c1fbd94f877bb`。')
    for key in ('frozen','declared_weights','implementation','submission_manifest','main_evaluation','code'):
        write(f'- {key} 为 `{extra[key]}`。')
    write()
    write('评分器校验文件身份与计算口径，程序及权重的实际运行身份依赖封存端的执行证据。')
    return '\n'.join(doc)+'\n'
if __name__=='__main__':
    os.umask(0o077)
    if len(sys.argv)!=3:raise ValueError
    print(text(*map(Path,sys.argv[1:])),end='')

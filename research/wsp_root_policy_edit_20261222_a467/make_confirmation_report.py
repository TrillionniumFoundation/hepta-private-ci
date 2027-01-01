"""Describe frozen results only. No model fitting, sampling or reselection."""
from pathlib import Path
from fractions import Fraction as F
import json
import hashlib

HERE = Path(__file__).resolve().parent
ROOT = HERE/'confirmation1024_v2'
PRIMARY = 'direct_anchor_occupancy_r0.0001_a0.25'
ADAM = 'adam_anchor_occupancy_r0.0001_lr0.001_s1000_a0.25'


def main():
    s = json.loads((ROOT/'STATISTICS_RESULT.json').read_bytes())
    e = json.loads((ROOT/'EPOCH_RESULT.json').read_bytes())
    w = json.loads((ROOT/'WORST_ROOTS_DESCRIPTION.json').read_bytes())
    archive = json.loads((ROOT/'COMPLETE_ARCHIVE_RECEIPT.json').read_bytes())
    assert s['worlds'] == 1024 and s['candidate_reselection'] is False
    assert e['completed'] and e['parameter_updates'] == 0
    lines = ['# Hepta Neuron：147 参数直接编辑的 1024 根前瞻确认',
        '日期：2026-12-22。状态：**主方法没有获得整体能力改善的确认；未部署，未替换生产权重。**',
        '''## 核心结果与范围

本轮直接检验“解析算子正确，却没有形成根收益”的缺口。只在原开发177世界完成24个直接编辑和24个匹配参数范围的Adam候选，先冻结主模型、三项直接编辑消融和一个Adam，再一次性抽取512 IID、512 OOD新确认世界。模型、生成器、两条law、八项主比较、资源和失败规则均在取熵之前冻结。[协议](CONFIRMATION_PROTOCOL_V2.json)；[独立审查](INDEPENDENT_REVIEW_V2.json)。

主直接编辑相对E6的平均效用点估计略有增加，但两条law的预设区间均跨零；相对Adam的平均效用点估计较低，区间也跨零。主方法相对E6的混合尾部损失和调用数都上升，逐根安全门失败。八项主推断中，MC扩展区间仍排除零的只有**调用数相对Adam下降**，并非相对E6下降。因此不能依据一个正均值就自动采用这组权重。

预定次级 absolute/occupancy 组在本批样本中相对Adam的均值、风险、调用三项点估计都更好，该事实完整保留；它没有被事后提升为主组，也不构成总体优越或部署证据。本次1024确认数据已标为已用，只能描述，不能供后续拟合、阈值调整、候选选择或再次冒充新确认。[已用标记](confirmation1024_v2/CONFIRMATION_DATA_USED.json)。

结论限于固定Hepta有限世界分布与checkpoint，没有外推真实交易收益。完整图C参照具有每世界任意状态规划能力，不能把它的最优值写成共享147参数已经实现的最优值；直接编辑三条读出也不等于GPT已经能任意理解或修复整个网络。

## 实际模型、直接编辑与真实BP

E6固定结构为85→48 tanh→4。可编辑支持为三条Continuation输出的3×48权重与3个偏置，共147个F64参数。第四条Belief权重及偏置、表示层、解析核、合法信息来源全部冻结；Call/Put终点继续由冻结Belief产生。R3是另一个历史checkpoint，解析核也不同，单列为强参考。[模型身份](CONFIRMATION_MODELS.json)；[实际读出实现](common.py)。

直接族有两种目标：以父动作分数为锚结合精确父策略advantage，以及绝对Q回归。各有根占用、等世界均匀两种加权，ridge为0.0001/0.01，步长0.25/0.5/1，共24个候选。固定半径ρ=0.6290078693833516，序列化后的F64参数另用Fraction检查范数门。[方法](METHOD.zh.md)。

匹配BP确实执行了四条Adam轨迹，共20,000步、5,120,000梯度样本行，经固定检查点和步长组合形成24候选。它与主直接方法使用相同147支持、目标、mask和加权定义；18项有限差分资格最大误差约4.46×10⁻¹²。这个对照检验闭式编辑与同支持BP，不代表所有可能的全模型训练。[拟合收据](FIT_RECEIPT.json)；[全部48候选](DEVELOPMENT48.tsv)。

所有48候选及失败权重均保留。五个入选模型在双law审计前固定，后续审计只允许拒绝。learned法则使用checkpoint自有解析表，independent使用独立冻结法则；二者共享公开世界和合法动作边界。[固定选择](SELECTED.json)；[开发审计](AUDIT_DEVELOPMENT.zh.md)。

## 开发改善没有稳定迁移

主方法在原177开发根上的效用增量为+0.007527/+0.007476，pooled CVaR95损失变化为−0.002967/−0.002937，调用增量为+0.018224/+0.018343。开发阶段已有8个负根，也未超过Adam在learned下的+0.007632均值增量。[开发结果](AUDIT_RESULTS.tsv)。

新确认的主均值增量约+0.0019，pooled风险变化由开发的负值转为正值。理想anchor可精确实现时有局部advantage条件，但共享147参数的近似回归未保证该条件。降低父Continuation分数还可能改选冻结终点，即使Belief权重完全不变，实际动作竞争也会改变。完整动作/DP/PMF验证正是为捕捉这些失效，不能用拟合残差代替收益保证。

## 八项主推断

以下完整报告八项预设指标。区间为IID/OOD分层、world成对bootstrap的近似区间；所有模型与两law共用同一重采样索引。风险是损失，下降更好。MC扩展只处理经验bootstrap分位数的条件Monte Carlo误差，不能将其写成严格有限样本覆盖保证。[机器可读区间](confirmation1024_v2/PRIMARY_EIGHT_INTERVALS.tsv)。''',
        '| 主比较 | 点估计 | 原percentile区间 | MC扩展区间 |',
        '| --- | ---: | --- | --- |']
    for label in s['bootstrap']['labels']:
        v = s['inference']['intervals'][label]
        interval = lambda x: '['+', '.join(f'{a:+.9f}' for a in x)+']'
        lines.append(f"| {label} | {v['point']:+.9f} | {interval(v['percentile'])} | {interval(v['MC_expanded_approximate_interval'])} |")
    lines += ['''20,000次重采样，每次从完整混合PMF重算pooled CVaR；绝不是平均各世界CVaR。八项Bonferroni family α=0.05，尾概率0.003125，尾部期望62.5个order statistics。16端点的条件MC family α=0.01，秩外包下端37–92、上端19909–19964。81,920,000字节索引流SHA256：7daff5ad9d72b15cc246bf967641704e407f407802b9ec627a240c8924ba47ce，可由冻结种子重建。

独立MC审计没有发现符号结论翻转：mean/risk在未扩展时已跨零；调用差上界从−0.004682/−0.004709扩展到−0.003279/−0.003293后仍为负。八项Fraction尾部资格点与F64结果最大误差约1.33×10⁻¹⁵，但这不是对所有数值误差的一般证明。[MC审计](confirmation1024_v2/MC_INTERVAL_AUDIT.json)。

另外提供源码范围R∈[−3,1]、calls∈[1,7]所导出的保守Hoeffding区间，mean/calls均跨零；风险只用差值[−4,4]的确定性范围，未声称有效而紧的有限样本CVaR区间。严格有界推断不确认改善。[范围与前缀证明](BOUNDS_AND_PREFIX.zh.md)。

## 全部预定模型与强参照

下表全为本批样本描述；Δ均相对E6。次级组不能事后替换主组。完整精度和所有参考比较见[统计JSON](confirmation1024_v2/STATISTICS_RESULT.json)及[全模型TSV](confirmation1024_v2/ALL_MODELS.tsv)。''',
        '| Law | 模型 | 均值 | Δ均值 | Δpooled风险 | Δ调用 | 负根 |',
        '| --- | --- | ---: | ---: | ---: | ---: | ---: |']
    for law in ('learned','independent'):
        for arm,v in s['descriptive'][law].items():
            q = v['comparisons']['e6']
            values = [v['mean_utility']['display'],q['mean_gain']['display'],q['pooled_CVaR95_delta']['display'],q['mean_calls_delta']['display']]
            lines.append('| '+law+' | '+arm+' | '+' | '.join(f'{x:+.7f}' for x in values)+f" | {q['negative_roots']} |")
    lines += ['''absolute/occupancy相对Adam的样本均值差+0.002453/+0.002380、风险差约−0.000842/−0.000879、调用差约−0.064140/−0.064136，均为预定次级描述。它相对E6风险仍上升。五个编辑组相对E6的pooled风险变化全部为正。

主方法距C_own的均值差仍有0.146810/0.150176，距independent特权C差0.151393。这显示当前策略仍遗漏大量图上可达收益，但C的策略容量更大，不能据此断言共享147参数必能实现同样改进，更不能把均值最优C写成NDU最优。

## 尾部定义、最坏根与首次分歧

总终止回报R包含全部已付边费用，L=−R；pooled CVaR95是先按等世界权重混合完整终止PMF，再取最坏5%损失的平均。它与每世界CVaR的平均不同，统计JSON同时保留两项。
''']
    for law in ('learned','independent'):
        d = s['descriptive'][law][PRIMARY]
        q = d['comparisons']['e6']
        f = d['first_divergence']
        case = w['worst'][law]
        lines.append(f"{law}：正/负/零根={q['positive_roots']}/{q['negative_roots']}/{q['zero_roots']}；每世界CVaR上升{q['per_world_CVaR95_increases']}根；E6/R3双参考非退化门{d['root_gate_both_E6_R3']}/1024。最坏根{case['name']}，Δ效用={case['gain']:+.10f}，根动作均为{case['root_action_parent']}；后续Continuation分歧造成该损失。全样本首次分歧Continuation贡献{f['continuation_first']['display']:+.10f}，终点交叉贡献{f['terminal_first']['display']:+.10f}。")
    lines += ['''[最坏根原始描述](confirmation1024_v2/WORST_ROOTS_DESCRIPTION.json)只用于失败披露，不可反过来优化新方法。

原开发图中6252个state/law节点存在多个精确累计费用前缀，尽管公开特征含F64 charges；相邻charges差分再按Fraction求和不能严格望远镜消去，最大差约2.08×10⁻¹⁷。完整PMF保留cost→mass映射，本轮root PMF未丢失费用；后续精确全局CVaR控制需要该前缀，不能将剩余收益分布误作总收益分布。[费用审计](FEE_PREFIX_RECEIPT.json)。

## NDU系数区域

仅相对冻结Adam，令ΔJ=Δmean−γΔpooled_CVaR95_loss−cΔcalls，γ,c≥0。八项主区间的MC扩展矩形给出的两law共同近似正差区域为：

**c > max(2.427589 + 1.094606γ, 2.519376 + 1.047725γ)。**

该区域来自相对Adam的调用下降，要求较大的额外每调用价格，未绑定任何生产价格。不能事后挑c来声称整体模型已获提升；相对E6的风险与调用均上升，不能套用这个区域。严格有界区间导出的区域为空。它只比较两个冻结候选，没有对所有模型或整个NDU目标给出全局最优声明。[原始半平面](confirmation1024_v2/STATISTICS_RESULT.json)。

## 实际执行、成本与归档

正式epoch通过HeptaRuntime在ROG执行，原durable job为1a29cc19b7c-d253-8c1f，终态succeeded/exit0，无重试。Colab原请求在私有上传阶段出现未知状态，Kaggle探测报错；未知历史CPU/费用未记为零。ROG确认是独立预先资格后的epoch，不是重放未知云作业。[进程状态](confirmation1024_v2/PROCESS_STATUS.json)；[ROG资格](ROG_QUALIFICATION_RECEIPT.json)。''',
        f"正式129阶段全部完成：64生成、64评价、1统计。合计CPU {e['CPU_seconds']:.9f}秒、墙钟{e['wall_seconds']:.9f}秒；统计CPU {s['CPU_seconds']:.9f}秒，80,000次pooled尾部重算。每child固定45/46 CPU、60wall、1GiB AS、单核、4MiB/file；全epoch预算3600CPU/7200wall。64MiB是写入前总量接纳，不是文件系统配额。",
        '''所有公开世界先于所有图、所有完整两law图先于任何Actor.predict固定。生成只用解析法则和表查找；评价七个完整checkpoint在全部状态的真实Actor动作，再作精确DP/PMF/首次分歧恒等式。正式阶段0梯度更新。[生成边界](GENERATION_BOUNDARY.zh.md)；[执行器](prospective_worker.py)。

正式前已核开发/消融/资格CPU共308.579371秒，另有统计容量资格约5.153867秒。真实fit CPU42.826079秒，完整双law开发PMF审计CPU43.502041秒。它们不含全部控制面、文档、证明、推理时间；CPU与墙钟之和不等于连续研究时长。[成本账本](PRECONFIRMATION_COST_LEDGER.json)。

开发完整包702文件，含48候选权重/动作/逐根收益、两law PMF、C与前缀审计；1,957,532字节，SHA256 704873a6c03e74e0b6520cdaed535ef74821a307b85aea47b3b8084fcfa52612，已随commit 4116c8fea32b281f9d8dfa472227ae7fd0cbd669发布。七个完整checkpoint和八项主统计同时发布。''',
        f"确认完整包含{archive['files']}个原文件，原字节{archive['original_bytes']:,}，2049个gzip逐字重建检查；无损转码包{archive['archive']['bytes']:,}字节，SHA256 {archive['archive']['sha256']}。含全部图、PMF、动作、entropy、账本；转码清单保留原文件和解压载荷各自身份，恢复时必须逐项核hash。ROG原始位置：/tmp/wsp-neuron-a467-20261222/confirmation1024_v2/epoch/。传输/发布状态以单独交付收据为准，不因生成该包就宣称已上传。",
        '''正式协议SHA256 2bb3032c5b339f6e143527d8b51a901cefd1faddf698900406020bc114bb5df9；统计文件SHA256 21a2c905ca49481a97c992dacf7e55f6c9c051123e7e486a77af4e3b7d9fa33e。此前大包Library保存因配额失败，回执保留，没有虚构Library ID。研究源与数据按用户授权发布到私有Git仓库。[归档收据](confirmation1024_v2/COMPLETE_ARCHIVE_RECEIPT.json)；[Library失败回执](LIBRARY_SAVE_FAILURE.json)。

## 下一步的明确边界

本轮否定了“这组anchor近似回归已足以稳定改进并可直接采用”的假设，保留了真实BP、次级组和全部失败。后续只允许在原177开发世界研究147参数凸安全约束：用两law精确parent advantage识别坏动作，让父动作支配坏动作，再检验能否严格改善某个开发根而在全图保持非负advantage。浮点求解器的可行声明仍须实际checkpoint动作及精确DP/PMF验收；均值安全不等于CVaR安全。

完整图pooled NDU费用前缀oracle属于另一独立任务，容量更大。确认1024的收益与具体失败世界不能进入新约束、阈值或候选选择。当前147参数的非平凡安全更新、表示层可表达性、原生HIA数值语义及完整提交/验证/回滚链仍须分别研究，不能以长时间空转、重复随机训练或事后切换主模型掩盖这些缺口。''']
    path = HERE/'Hepta_Neuron_WSP_Confirmation1024_20261222_ZH.md'
    raw = ('\n\n'.join(lines)+'\n').encode()
    path.write_bytes(raw)
    print(json.dumps(dict(file=str(path),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),new_worlds=0,parameter_updates=0)))


if __name__ == '__main__':
    main()

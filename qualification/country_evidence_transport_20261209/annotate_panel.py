"""Insert direct position evidence and the no-data reference into the report."""
from pathlib import Path
import json,sys
root, destination=map(Path,sys.argv[1:])
read=lambda k:json.loads((root/k).read_text())
pos=read("position_diagnostics.json")
null=read("null_only_reference.json")
p=pos["phases"]["calibrated/difference"]
head=destination.read_text().split("\n",2)
txt=(f'**原始数据足够求解，模型仍可能按显示位置作答。** 带符号差已由真实 SQL 算出。'
     f'扣除同题空读分数后，{p["both_picks_display_first"]}/{pos["n"]} 道保留题在两种相反的呈现中都选择首个国家。'
     f'只猜正序首个国家在这套题上恰好答对 {pos["always_canonical_first_correct"]}/{pos["n"]}，倒序首个则为 {pos["always_canonical_second_correct"]}/{pos["n"]}。'
     f'只给出候选名称和比较问题、隐藏全部数字时，未校准模型在正序已答对 {null["canonical"]["null_correct"]}/{pos["n"]}。')
destination.write_text(head[0]+"\n\n"+txt+"\n\n"+head[2]+"\n\n![Held-out cost and evidence comparisons](country-evidence.png)\n")

# 将留出得分拆成按角色可相加的证据

[原成绩](ROLES.md) · [对端复算规则](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/745f1e44edcbed1ecebe09f93b3b0eaa13d56984/qualification/trajectory-useful-learning/circuit_transfer/ROLE_PLAN.md) · [重新评分](roles_parts.py) · [输入和输出绑定](parts_index.json)

按故障、目标教师、面板、训练量、示范者分开计数。每组先列用户输入，再列工具返回。按触发类别分开后保留全体的原分母，按精确分数加回两类应得到原分数。每一类都保留四个候选，以及原头、恒回复和全拼接作对照。每一项的 vs_flat 和 vs_learned 都各有四个整数。按顺序表示从错到对、从对到错、从正确工具到错名、从错名到正确工具。后两项分别包含在第二与第一项内。工具错名指目标和选择都是工具但名称不同。

两轮重建时，每组对照、恒选、按输入固定和学习分派合计的九个分数与计数都与原评分逐字节相同。合计 7 份新 JSON、237,005 字节，两轮一致。不含个人输入或逐事件记录。摘要只绑定文件，不能证明真实使用、数据所有权或独立来源。这里复用一个被动记录上每个候选的动作分数，未对实际交互作干预。

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m unittest test_roles_parts
python3 roles_parts.py "$TELE" "$WF" fresh_parts
for path in fresh_parts/*.json
do
    cmp "$path" "$(basename "$path")" || exit 1
done
~~~

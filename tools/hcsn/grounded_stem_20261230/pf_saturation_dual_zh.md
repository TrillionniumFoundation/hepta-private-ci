# 两个不同起点的范数与实体抽查

不改[冻结的六场景、种子、阈值、读出和主项](pf_saturation_protocol_zh.md)。以 acd4d624ffcc0adef5cbff9cfee5faab7af5d228 产生唯一正试流域。Node 22.24.0 的[完整结果](pf_saturation_node.json)为 169,390 字节，SHA-256 为 8e5f4349e861bf76e34ff34e28ec2abbd342aea6176bac35bf5c7fb4667756a5。Python 3.12.3、NumPy 2.3.5、单线程 CPU。

[原适配器](pf_saturation_physical.py)第一次调用 [R2 model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/df3f58100c20be2fb38b35b4ebab4eda7898fa8b/tools/hcsn/task_edit_20261230_r2/model.py) 返回的 prior 直接作参照，在字段范数检查处[失败](pf_saturation_failure.json)。prior 为 F64，冻结的 Node 构造使用 F32 旧读出。主臂相对作者原始 F64 场的实测范数为 9.557567838291845，相对 F32 旧场为 9.55756781186296，差约 2.64×10⁻⁸，超过原 10⁻¹⁰ 容差。两者不能混比。

[双参照适配](pf_saturation_dual.py)完整保留原始脚本，另将 F32 与 F32 比较，容差保持 10⁻¹⁰，追加两个起点都满足 12 的预算要求。两组八项实测范数并列保留。[复验](pf_saturation_dual.json)独立重放每组前八对镜像，共 96 条、15,744 次小核调用、每组 23 个读出。对照实际写出的 F32、主分数极小间隔、舍入漂移和计数。本次仅该固定前缀用原 Python 小核复跑，不把 98,304 条等价数值推演算成 98,304 条实体轨迹。累计统计和置信条件另查。

```sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
tag=acd4d624ffcc0adef5cbff9cfee5faab7af5d228
sha256sum -c pf_saturation_dual.sha256
node pf_saturation.cjs --run "$tag" > "$TMPDIR/panel.json"
python3 -IB pf_saturation_dual.py "$MAIN" "$tag" "$TMPDIR/panel.json"
```

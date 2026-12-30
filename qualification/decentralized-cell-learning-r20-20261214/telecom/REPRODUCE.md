# 重跑指南

从当前目录启动。Python 3.12，NumPy 2.3.5，Pydantic 2.13.4。HIA 用 Linux x86-64 归档编译器和 GNU ld。其他子包有自己的依赖。首次使用时将固定版本的公开 τ² 源码放在一个独立目录。Hepta 的本地 Git 对象库需有编译器归档提交，R15/native/build.py 会先验摘要。

~~~bash
git clone --filter=blob:none --no-checkout https://github.com/sierra-research/tau2-bench.git "$TAU"
git -C "$TAU" checkout d92229001ad574251e4696545abcae1e74c3edaf -- $(python -c 'import json; print(*json.load(open("manifest.json")))')
git -C "$HEPTA" fetch --no-tags origin 15bcef428334d8af90779463bf1aab84e7480193
OUT=$(mktemp -d)
python -B run.py "$TAU" "$OUT/linear"
python -B repair.py "$TAU" "$OUT/sparse"
python -B lower.py "$TAU" "$HEPTA" "$OUT/sparse/policy.json" "$OUT/lowered"
python -B federate.py "$TAU" "$OUT/subsets"
python -B stage.py "$TAU" "$HEPTA" "$OUT/staged"
python -B shift.py "$TAU" "$OUT/shift"
python -B compare.py "$TAU" "$OUT/compare"
python -B speed.py "$TAU" "$OUT/speed"
python -B sparse_bp.py "$TAU" "$OUT/sbp.json"
python -B matched.py "$TAU" "$OUT/matched.json"
python -B consensus.py "$TAU" "$OUT/support"
python -B intersect.py "$TAU" "$OUT/intersect.json"
python -B owner.py "$TAU" "$OUT/owner.json"
python -B deploy.py "$TAU" "$HEPTA" "$OUT/deploy"
python -B preserve.py "$TAU" "$HEPTA" "$OUT/preserve.json"
python -B wire.py > "$OUT/wire.json"
python -B telecom_review.py --source . --tau "$TAU" --output "$OUT/review.json"
~~~

演示输入的四份历史结果文件总计约 159 MB。没有真实设备、个人数据收集或远端支付。编译和模型重放中需保持 Python 断言开启。lower、stage、deploy、preserve 使用冻结的前序模型或结果；比较新产物与 evidence 后再研究差异。动态计时、解释器环境和本机机器码摘要可能随版本变化。单案结果按公开任务摘要写在输出目录。组级证据保留在仓库。该目录不包含上游模拟器实现或大段历史记录。

要核对四端原始支持摘要，从本目录运行以下本地步骤，可在 $OUT 中重建。不要把这种可推断样本约束的包作为公开遥测。

~~~bash
python -B - "$TAU" "$OUT" <<'PY'
from consensus import training, Suite, summary, Path
import sys
x,y,g=training(Suite(sys.argv[1]),groups=True)
for i in range(4):
    (Path(sys.argv[2])/f'holder{i}.bin').write_bytes(summary(x[g%4==i],y[g%4==i]))
PY
~~~

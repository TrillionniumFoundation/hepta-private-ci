"""Audit the four-cycle goal protocol using the original meter gates and tables."""
from hashlib import sha256
import json
from statistics import median
from pathlib import Path
import sys
from types import FunctionType

if __package__:
    from . import summarize as legacy
    from .pack_extended import ORIGINAL, payload
else:
    import summarize as legacy
    from pack_extended import ORIGINAL, payload

HERE = Path(__file__).resolve().parent
PREVIOUS = "e881ab6a55524225cab6008093ac05303cae735d2d314e0cc8affbf50e0c8b53"


def validate(raw, archive):
    legacy.require(raw.get("goal_cycles") == 4, "expected four goal cycles")
    legacy.require(all(len(row[4]) == 12 for row in raw["rows"] if row[0] == "goal"),
                   "goal fit count")
    # Each half has the original pair of three-seed cycles. Audit both halves
    # without splitting or changing time, energy, process or polling data.
    warnings = set()
    for start in (0, 6):
        part = dict(raw, rows=[row[:4]+[row[4][start:start+6]] if row[0] == "goal"
                               else row for row in raw["rows"]])
        rows, issues = legacy.validate(part, archive)
        warnings.update(issues)
    for mode, block, tag, _, fits in raw["rows"]:
        if mode == "goal":
            rows[mode, block, tag]["fits"] = fits
            if any(r != fits[i % 3] for i, r in enumerate(fits)):
                warnings.add(f"goal_{tag}_repeat_drift")
    return rows, sorted(warnings)


def checks(raw, archive):
    """Distinguish a longer duration from a higher average board power."""
    rows, warnings = validate(raw, archive)
    key = legacy.meter_choice(rows)
    critical, caveats = legacy.diagnostics(rows, key)
    print("### 延长与限制\n")
    print("F 是融合 HX，B 是压缩单头 SDPA，A 是全宽四头 SDPA。"
          "此处 F 保留原 GPU 扫描的双首达通道。"
          "三者均在 Digits 上以反向传播训练。\n")
    previous = (HERE / "result.json").read_bytes()
    legacy.require(sha256(previous).hexdigest() == PREVIOUS, "previous run has changed")
    prior, _ = legacy.validate(json.loads(previous), archive)
    passed = sum(d["fits"] == prior[k]["fits"] * (2 if k[0] == "goal" else 1)
                 for k, d in rows.items() if k[0] in legacy.MODES)
    print(f"与[原实验](RESULT_ZH.md)逐窗核对，{passed}/18 个训练窗口的轮数、"
          "检查点、验证与测试交叉熵、命中数和达标标记均与原记录逐项相同。"
          "首次达标窗口按原顺序重复两遍后核对。\n")
    print("| 训练模式 | 模型 | 最短窗口秒 | 最少读数 | 窗口整卡功率范围 W |")
    print("|---|---|---:|---:|---:|")
    for mode in legacy.MODES:
        for tag in legacy.TAGS:
            windows = [rows[mode, b, tag] for b in range(3)]
            power = "—"
            if key and not critical:
                watts = [d[key]/d["seconds"] for d in windows]
                power = f"{min(watts):.3f}–{max(watts):.3f}"
            shortest = min(d["seconds"] for d in windows)
            fewest = min(d["samples"] for d in windows)
            print(f"| {mode} | {tag} | {shortest:.4f} | {fewest} | {power} |")
    print()
    if critical or not key:
        print("仪表或窗口条件仍有异常，以上只用于复核窗口长度与训练结果。\n")
        return
    print("同一区组的整卡能量比等于时长比乘以平均功率比。"
          "下表直接对三个区组的平均功率比取中位数及两端值。\n")
    print("| 模式 | 对照 | 整卡平均功率比，对照 / F | 三个区组范围 |")
    print("|---|---|---:|---:|")
    for mode in legacy.MODES:
        for tag in "BA":
            ratios = []
            for b in range(3):
                a, f = rows[mode,b,tag], rows[mode,b,"F"]
                ratios.append((a[key]/a["seconds"])/(f[key]/f["seconds"]))
            print(f"| {mode} | {tag} | {median(ratios):.4f} | "
                  f"{min(ratios):.4f}–{max(ratios):.4f} |")
    print()
    if "weak_training_signal" in caveats or "idle_drift" in caveats:
        print("空闲基线与部分训练窗口重叠，或空闲段漂移过大。"
              "扣除空闲后的动态能量无法可靠分辨。"
              "整卡焦耳包含训练期间持续支付的基线功耗。\n")
    if warnings:
        print("训练复核存在漂移，跨运行的拟合质量与功耗需要分别核对。\n")
    print("这些比值只针对该设备、短序列和当前验证阈值。"
          "重复相同种子延长了计量窗口，独立种子数仍为三个。"
          "固定训练轮数或同一验证上限均无法保证测试质量相等。\n")


def tables(raw, archive):
    # Reuse the untouched table function with local validation. The old
    # module remains callable with its own original protocol.
    fn = legacy.tables
    render = FunctionType(fn.__code__, dict(fn.__globals__, validate=validate))
    print(f"# {raw['device']} 延长窗口的整卡训练计量\n")
    print("原运行的两个首次达标窗口短于两秒。本次只将该协议的三种子循环从两遍增至四遍。"
          "固定预算每窗 3 次拟合，首次达标每窗 12 次拟合。每个窗口只含 3 个不同种子。"
          "沿用[原计量门槛](README.md)，每次拟合的成本由窗口总量除以实际拟合数。\n")
    render(raw, archive)
    checks(raw, archive)


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "result_extended.json"
    legacy.require(path.stat().st_size < 11000, "oversize payload")
    tables(json.loads(path.read_text()), json.loads((HERE.parent / "colab_sweep.json").read_text()))
    print("### 复核标识\n")
    print(f"- 原打包程序 SHA-256 为 `{ORIGINAL}`。")
    print(f"- 延长窗口程序 SHA-256 为 `{sha256(payload()).hexdigest()}`。")
    print(f"- 本次结果 {path.stat().st_size:,} 字节，SHA-256 为 `{sha256(path.read_bytes()).hexdigest()}`。")
    print("- 两次实验独立记账。原运行的[未通过结果](RESULT_ZH.md)保留。")
    print("\n在本目录运行下列命令可以核对程序哈希和已归档的结果。"
          "单独执行新打包程序时，须在独立目录接收计算节点输出的 `result.json`，"
          "另存为 `result_extended.json`，以保留原运行记录。\n")
    print("```bash\npython3 -B pack_extended.py | sha256sum\n"
          "python3 -B summarize_extended.py result_extended.json\n```")

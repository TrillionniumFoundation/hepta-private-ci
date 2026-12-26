"""Render all 36 directed replacements for any saved stratum."""
import sys

from .audit import ARMS, PAIRS, saved


def render(data, tag):
    d = data["decisions"]
    step = d["steps"]["groups"][tag]
    packets = d["trials"]["groups"].get(tag)
    n = step[0][0]
    arms = dict(zip(ARMS, step[1], strict=True))
    title = f"# {tag}，{n:,} 步的全部替换结果"
    lines = [title, "", "箭头右侧替换左侧。纠正、损害和不变按二元动作计。"
             "并行列给出其中并行调用上的纠正与损害。正的节省数表示右侧更省。"
             "按状态拆分的步不单独成包，省略字节列。", ""]
    head = ["替换", "读数变", "纠正", "损害", "动作不变", "并行纠正/损害", "净少错", "省位"]
    if packets:
        head += ["短/长/等长", "省 B"]
        lengths = dict(zip(ARMS, packets[1], strict=True))

    def row(values):
        return "| "+" | ".join(map(str, values))+" |"
    lines.extend((row(head), row(["---"]+["---:"]*(len(head)-1))))
    for i, (a, b) in enumerate(PAIRS):
        changed, gain, harm, helped, hurt = step[2][i]
        cells = [a+"→"+b, changed, gain, harm, n-gain-harm,
                 f"{helped}/{hurt}", gain-harm, arms[a][2]-arms[b][2]]
        if packets:
            cells += ["/".join(map(str, packets[2][i])), lengths[a][0]-lengths[b][0]]
        lines.append(row(cells))
    return "\n".join(lines)


if __name__ == "__main__":
    print(render(saved(), sys.argv[1] if len(sys.argv) > 1 else "warm"))

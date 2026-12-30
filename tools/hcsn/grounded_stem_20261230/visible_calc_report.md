# 从双语草稿到真实 Calc 打印页面

**两份工作簿经独立的 Calc 进程保存、重开并打印为 PDF。两套 PDF 读者按位置复核了全部 128 格。两份正常页面通过，六份故障页均被拦截。** 白字白底的故障页尤其值得注意。工作簿里的字和 PDF 提取的字都正确，真正渲染后整格不可见。数值列过窄的故障页实际印出了三个井号。

## 输入和打印路径

本实验复用[低内存回放](booking_kit_report.md)已经验证的本地结果。只解析自制批次零基行 0、1、2、3 和已公布独立批次零基行 15、42、59、70、72、98、99、119、134、136。两个提案文件先按原始字节核验 SHA-256，再按选中行提取七个业务槽。导出端不读取授权票据或参考答案。没有从参考补齐场地、时间或其他字段。

| 批次 | 提案文件原始摘要 | 包含表头的有序内容摘要 |
|---|---|---|
| 自制 4 行 | `d93ad614f8d52166c87463a8c78214a2288666a2b9114a81b8bf0f011affb5ed` | `bad981d019a287edafc39f2cd4307900d344809942a89b032293301458ec01ec` |
| 已公布独立组 10 行 | `2e318495df8e0f14f7d70d3421f08442ce70545bd9bdb1d8fd1fdde55ae1b996` | `fb7e830dbd4341f3bebb3bfe78852ad4e5ebe35318e20496453fc17bef022057` |

[排版入口](visible_calc.py)把原始提案映射到七个业务槽和一个本地行号。表头中英并列。以 A4 横向纸张、四边 12 毫米页边距、14 毫米表头和 12 毫米数据行进行排版。列宽依次是 32、34、67、28、22、29、27、29 毫米。空槽展示为单个短横线。正文 10 磅，表头 9 磅，使用 DejaVu Sans 和 Noto Sans CJK SC。

[原生导出子进程](visible_calc_native.py)在隔离目录内先用 LibreOfficeKit 加载排版后的纯文本 FODS，将其存成真正的 ODS。独立 ZIP/XML 读者逐格复核。再使用全新的用户配置和进程打开已保存的 ODS，直接调用 Calc 的 PDF 导出。每个子进程限制新建非 Unix 域套接字，未调用打印机或真实办公账户。所有 PDF 和工作簿均在私有上下文内临时生成，退出即清理。交付只含代码和测量记录。

## 可见性如何判定

[页面复核器](visible_calc_check.py)只接收 PDF、预先给定的布局和预期正文矩阵。工作簿读数不参与页面内容的提取。

1. 要求一页、A4 横向、页面由 Calc 输出。将 MuPDF 提取的实际长边线位置与设计网格比较。Calc 会重复绘制最右和最底的一条边线，同坐标线去重后核对数量。边线偏差阈值 0.65 磅。
2. 以左上角为原点，把 MuPDF 实际字符和 Poppler 的词框分别按中心点归入固定单元格，在格内从左至右重组。两路结果都须按顺序匹配所有表头、编号和七槽原文。另检查边界不足 1 磅、低于 8 磅的字、低透明度、替代字形、井号、明显水平重叠和格外文字。
3. 系统 `pdftoppm` 直接将第一页以 216 dpi 渲染到内存，得到 2526×1786 的灰度读数。Python 只读取这些像素，不绘制或编辑图像。在各格内缩 2 磅后估计背景中位数，统计与背景相差超过 55 灰度级的像素。浅底检查暗字，深底检查亮字。每格至少 5 个对比像素，每个非空白字形框至少 3 个。缺字或整格遮蔽都使该页不通过。

| 正常页面 | 业务槽 | 含本地编号的数据格 | 连同表头 | 非空白字形 | 最大边线误差 | 字形框内最少对比像素 |
|---|---:|---:|---:|---:|---:|---:|
| 自制 | 28 | 32 | 40 | 206 | 0.227 磅 | 25 |
| 独立组 | 70 | 80 | 88 | 380 | 0.339 磅 | 25 |

两组的 Poppler 和 MuPDF 抽取结果摘要都等于对应的有序内容摘要。没有检出错行、井号、越界、空白或低可见度。14 行和 98 个业务槽来自此前已写入成功的子集，不能据此估计完整任务的成功率。

## 实际故障页

六份故障页均从四行自制提案重新开始。故障注入发生在工作簿内，全部经过两次真实 Calc 进程。没有修改渲染后的 PDF。

| 注入 | 已保存的业务值 | 观测到的失败 |
|---|---|---|
| 第一行场地白字白底 | 正确 | ODS、两套文字抽取均正确，但该单元格没有对比像素 |
| 将场地列从 67 毫米缩至 12 毫米 | 正确 | 文字超出原格，列边线和多格内容失配 |
| [限宽时间数值](visible_calc_controls.py) | 时分值正确 | 将原有 20:12 等值写为真正的时间单元格，列宽改为 9 毫米。Calc 实际输出 `###` |
| 将第一行高度改为 2 毫米 | 正确 | 边线偏移、字符出界、同一位置的候选发生重叠 |
| 隐藏第一行 | 正确 | 其余数据整体上移，底部 8 个原定单元格变空 |
| 交换前两行 | 原有值仍在，顺序错误 | ODS 顺序核验失败，两套文字抽取均定位到 16 个错位单元格 |

时间负控的 ODS 比较只把已核对的原生时分值转换成相同文本。没有为它改写原始预期。白字负控证明纯文本复核不足以保证可见。当前像素检查使用字符位置先验，没有独立识别每个像素对应的 Unicode 字符，不能保证识别所有局部遮挡、字体替换、同形异义或复杂布局错误。版式与阈值只在这两份正常页面及上述故障环境中验证。

## 只读接入

将 `visible_calc_lab` 加入 Python 导入路径。在共享工作区根目录已实测下面的调用。单独布置时也可把所有脚本置于同一目录。页面上下文只返回内部 PDF 的 `Path` 以及布局，不包含原始业务内容。退出后路径失效。

~~~python
from pathlib import Path
import sys
sys.path.insert(0, str(Path("visible_calc_lab").resolve()))
from visible_calc import export_case

with export_case("next", Path("check")) as (pdf, layout):
    first_date_box = layout["cells"][1][3]
    # 在此处同步读取第 0 页。文件只在此上下文内存在。
~~~

`synthetic` 使用四行自制输入。`next` 只接受获准的 `booking_next_memory.jsonl` 原始摘要。`layout` 包含 `unit='pt'`、`origin='top-left'`、`page=0`、浮点数 `width` 和 `height`、`fields` 列名和 `cells` 矩阵。`cells[r][c]` 为 `[x0,y0,x1,y1]` 的设计矩形，行 0 为表头，后续数据行从 1 开始。列依次为 `tx,domain,venue,date,time,people,rooms,nights`。所有边界都由纸张与版式参数计算，未从 PDF 文字提取反推。

## 复跑

运行时采用原组固定的 LibreOffice 构建 `2c87e51eeaa2b413ff4ae097b2705eea1995d8e5`，最小接口布局参见[该构建的头文件](https://github.com/LibreOffice/core/blob/2c87e51eeaa2b413ff4ae097b2705eea1995d8e5/include/LibreOfficeKit/LibreOfficeKit.h)。本次使用 PyMuPDF 1.26.6、NumPy 2.3.5、Poppler 25.03.0。环境或字体变化可能影响边线和像素计数。`CHECK` 指向已公布提案所在目录。脚本与原 `booking_desk` 可放在同一目录，也可使用并列的 `visible_calc_lab/` 和 `booking_desk_lab/`。

~~~sh
set -eu
umask 077
sha256sum -c visible_calc.sha256
OUT="$(mktemp -d ./verify-visible-XXXXXXXX)"
export HOME="$(pwd)/$OUT" TMPDIR="$(pwd)/$OUT"
python3 -B visible_calc_trial.py "$CHECK" > "$OUT/results.json"
python3 -B visible_calc_verify.py "$OUT/results.json" > "$OUT/checks.json"
cmp visible_calc_results.json "$OUT/results.json"
cmp visible_calc_checks.json "$OUT/checks.json"
~~~

[实际测量](visible_calc_results.json)保留每种故障的坐标、摘要和异常类型。[记录核对程序](visible_calc_verify.py)核实两组分母、文字摘要、各负控的预期现象和渲染门槛，另拒绝 11 处故意篡改的转录。详见[核对汇总](visible_calc_checks.json)。

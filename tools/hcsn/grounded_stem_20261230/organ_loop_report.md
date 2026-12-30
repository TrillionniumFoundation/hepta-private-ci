# 原生 Calc 编辑、重开校验和四路回执

**6 次正常编辑都命中请求的单元格。6 次故意写错位置均被重开后的目标行核对发现。** 另外 12 次去头或缺目标测试全部停手。12 次 Undo 后磁盘内容全部恢复，**原生回调却全部报告 success=false**。内容与回执流程达到了冻结目标，原生回调可靠性仍未通过。

[冻结提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a33a2f3dfa2440a3d197b9b30c26792a070e01b9) 确定四个对照、操作边界和固定种子。24 个计划均只运行一次，无执行异常、重试或进程关闭失败。每组复用同样六条任务和每题的初始内容，各操作独立新建的工作簿，不能将分母解读成 24 个互不相关的用户任务。

| 组别 | 计划 | 实际写入 | 编辑版重开后的判断 | 撤销后重开 |
|---|---:|---:|---|---|
| 原动作头 | 6 | 6 | 6 次目标行及全表都正确 | 6 次原值和公式均恢复 |
| 重定向到错行 | 6 | 6 | 6 次目标行错误，均报告不符 | 6 次原值和公式均恢复 |
| ACT0 行置零 | 6 | 0 | 6 次均超出码本容差并停手 | 无须撤销 |
| 目标名称缺失 | 6 | 0 | 6 次 HIA 分数未过门槛并停手 | 无须撤销 |

- 故意把错误站点设为与目标站点在被改列具有相同初值，两种操作引起的总量变化相同。只看全表总计会放过 6/6 次错行。重新打开后，指定行合计和逐格对照都发现了错误。实验实际向这 6 张私有样表写入了错误值才检查，因此证明的是事后检测，不能作为事前防错的证据。
- 6 个正常请求在洗牌后覆盖 5 个位置，未遍历全部 18 个可编辑位置。24 个计划共产生 432 个实际密集动作候选事件，6 个去头计划的 108 个事件在译码阶段停止，其余 324 个分数与整数参考相符，最大数值误差低于 1.40×10⁻⁷。18 次实际 HIA 目标选择中，12 次选中，6 次停手。
- 12 次写入分别核对编辑版和恢复版，共 24 次独立磁盘重开、960 格观察和 240 条公式表达式检查。回执包括 6 份一致、6 份不符及 12 份撤销，均通过四路接收。24 次原 HIA 预算调用没有溢出，任一完整链的最终余额至少 441,754 字节。
- 每次执行原生 .uno:Undo 都收到失败布尔值，驱动器继续检查原单元格，并对另存的恢复版进行独立重开验证。所有 12 例均恢复。未确认回调与磁盘结果不一致的根因。遇到相同回调不能盲目重试，也不应仅据该回调发出已撤销回执。本轮保持编辑器打开，撤销使用同一进程内的撤销历史，未测试关闭编辑器后或进程崩溃后的恢复。

## 什么实际控制了 Calc

实验使用 LibreOfficeDev 26.8.0.0.alpha0，构建标识为 `2c87e51eeaa2b413ff4ae097b2705eea1995d8e5`。头文件来自[同一版本的 LibreOfficeKit](https://github.com/LibreOffice/core/tree/2c87e51eeaa2b413ff4ae097b2705eea1995d8e5/include/LibreOfficeKit)。冻结前只使用其他种子。正式运行时，所有工作簿都是程序在权限 0700 的临时目录中新建的样例。无外部账号和真实设备操作。编辑和重开各使用一个原生无界面进程与独立配置目录，禁止创建非 Unix 域套接字。每次重开都重新装载磁盘文件，读取完整表后关闭。两个进程在同一次实验内复用。

1. 先由 openpyxl 建一张带合计公式的表。Calc 编辑进程载入并通过选区读出 A1:E8 的显示值。宿主将读取的名称和请求逐项比较。每个可写单元格变成一项独立的事件，包含原动作头的匹配位和序号。使用固定 0.1B 的 point 头做 24 层 CPU 密集前向。单元格没有按钮等额外加分，因此设计分数为 1024×匹配位减序号，独立整数核对失败即中止。HIA v9 实际选择满足门槛与胜差的唯一最高项。
2. 只把选出的索引和请求中的整数送给 Calc。原生调用通过 .uno:GoToCell 选择单元格，经 Kit 的文本粘贴写入数值，再以 saveAs 另存 XLSX。初始文件保持原字节。宿主知道指令中的目标与数字，未测试语言解析、屏幕识别、鼠标键盘或自主制定编辑计划。相同匹配位也足以写出简单程序直接选择位置，因此去头实验只能表明这条路径依赖实际读出，不能证明参数规模带来收益。
3. 第二个 Calc 进程重开后逐格对照。openpyxl 独立读取 40 格缓存内容，再由 Python 标准库解压 XML，核对 40 格地址、28 格数值和 10 条公式。以重开后的任务指定行合计与原请求预期比较，同时要求全表核对同意。若两者冲突则不能发回执。下游复用 [organ_out 的四路产物](organ_out_report.md)，由 0.1B 子代决定一致、不符或撤销。文本、图卡、三帧动图和实际合成语音均解码检验。
4. 编辑器保持打开，真实执行 .uno:Undo 并另存恢复版。另一进程重读、两个独立读者与原始表值及原始公式核对后，先前的接收反馈再驱动撤销回执。撤销同样经过物理前向和 HIA，使用第一次真实剩余字节预算。总表先后使用摘要而不保留工作簿原件，摘要覆盖规范化值与公式，不要求另存后整个 ZIP 字节一致。

## 复验

使用包含完整结果的工作树。在运行实验前准备 [organ_out_report.md](organ_out_report.md) 指定的只读 0.1B、.hia_v11、字体和 TTS 目录，设置 ORGAN_OUT_TTS。预先准备固定版本 LibreOfficeKit 的 4 个官方头文件，作为 HEADERS 下 LibreOfficeKit 子目录内的 LibreOfficeKit.h、LibreOfficeKitInit.h、LibreOfficeKitEnums.h 和 LibreOfficeKitTypes.h。其字节身份在 organ_loop_sheet.py 校验。将 PROGRAM 设为上述精确版本的本地 LibreOffice program 目录。实验使用 Linux x86_64、g++ 14.2.0、libseccomp.so.2 和 openpyxl 3.1.5，调用不稳定的 Kit 原生接口，其他版本需重新适配。

```bash
set -eu
root="$PWD"
base="$root/tools/hcsn/grounded_stem_20261230"
(cd "$base" && sha256sum -c organ_loop_frozen.sha256)
python -B "$base/organ_loop_verify.py"
export HCSN_WEIGHTS="$root/.scaled/weights"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH="$root/.hia_v11:$root"
python -B "$base/organ_loop_test.py" -v
work="$(mktemp -d)"
py="$(command -v python)"
cd "$work"
env -i HOME="$work" TMPDIR="$work" LANG=C.UTF-8 PATH="/usr/bin:/bin" \
  PYTHONPATH="$root/.hia_v11:$root" ORGAN_OUT_TTS="$ORGAN_OUT_TTS" \
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
  "$py" -B -u "$base/organ_loop_trial.py" --vm "$root/.hia_v11" \
  --weights "$HCSN_WEIGHTS" --headers "$HEADERS" --program "$PROGRAM" > result.json
cmp result.json "$base/organ_loop_results.json"
```

4 项单测涵盖错行同总和、文件不覆盖、原始公式与数值篡改、实际动作头和 HIA 机制。独立汇总检查无法替代重新运行 Calc 和磁盘读者。

# 私有 Xvfb 上的合成算式与数字文档

[desktop.py](desktop.py) 只接受一至六十四组四元字符串。格式为 `[[a, op, b, expected], ...]`。算符为加减乘除四个 ASCII 字符。每个数字是 0 到 9999 的非负十进制整数，不带前导零。减法不能得负数，除法须整除，结果须在相同范围内。预期值可以故意写错，以检查错误是否会保留。

```python
import json
print(json.dumps(run([['3','+','4','7'], ['8','/','2','4']])))
```

将示例接在单文件后即可通过 `python3 -IB` 的标准输入调用。函数返回可直接 JSON 序列化的字典。主要字段为 `ok`、`stage`、`error`、`calc_results`、`calc_matches`、`xedit_results`、`xedit_matches` 和 `cleanup`。只有两处结果均逐项相符且临时目录已删除时才给出成功。程序不接收显示号、文件路径或待执行命令。

## 读出与隔离

- 使用 Python 标准库，外部环境需已有 Xvfb、xdotool、xclip、LibreOffice Calc 与 xedit。输入先做完整校验。启动 Xvfb 时由新服务器自行选择未占用显示号，关闭 TCP 监听，使用一次性授权文件。没有继承原 DISPLAY、Wayland、桌面会话、剪贴板、个人目录或现有办公配置。新服务器失败时终止。
- 每次创建一个私有临时目录，包含全新的 HOME、运行时目录、LibreOffice 用户配置和空白文档。仅用固定的程序参数和纯数字算式。终止范围限于本次启动的独立进程组，目录由临时上下文清理。
- Calc 只接收公式。通过键盘在不同空白单元格录入并按回车，每次复制前使用新的非数字标记覆盖私有剪贴板，经读回确认后才请求复制。只接受一个合法短整数。xedit 独立录入预期值，每行一个，尝试保存后直接读取临时文档。没有将宿主运算结果填入 Calc 的读出字段。
- 每次调用只能说明本次隔离实例的观测。程序没有连接个人桌面、个人文档或真实设备，不负责授权、持久交付或现实任务完成确认。

## 本地合成测试

[offline.py](offline.py) 用受控替代对象测试输入边界、显示号隔离、错预期检测和失败清理，显式阻止启动外部进程。[OFFLINE.json](OFFLINE.json) 包含八个合成例与十八个非法输入。该结果没有验证 GUI 行为。远端的真实 GUI 测量由独立运行方汇总到 [joint_hosts](../joint_hosts/)，以该处的程序摘要和实际返回值为准。

```sh
sha256sum -c SOURCES.sha256
mkdir -p .scratch
TMPDIR="$PWD/.scratch" python3 -IB offline.py > .scratch/check.json
cmp OFFLINE.json .scratch/check.json
```

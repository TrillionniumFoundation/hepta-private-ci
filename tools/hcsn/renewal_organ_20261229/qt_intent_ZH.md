# 七类意图的本地双槽暂存

**实际完成的是按顺序保存两张意图标签、读回并核对。** 开始于数字意图，结束于私有临时目录中的 SQLite 草稿。Qt 窗口、按钮、点击信号、事务和退出后读回都实际运行。无账号、网络请求、外部应用操作或设备控制。没有真实订位、评价、播放、搜索、发消息或其他业务执行。窄版使用同一 Qt 离屏渲染和鼠标测试事件，不代表手机触屏。

沿用 language_cell.NAMES 的顺序，0 到 6 分别为 AddToPlaylist、BookRestaurant、GetWeather、PlayMusic、RateBook、SearchCreativeWork、SearchScreeningEvent。窗口每张草稿轮换按钮位置。驱动根据可见控件名与窗口内坐标点击，工作进程接收坐标、版本与本地操作序号，不接收正确答案。两槽都填好才能点 Stage。Cancel 清空当前槽位，保留历史。Reset 在已暂存或已取消后打开新草稿，之前的卡片仍可查。每次点击后，驱动通过独立只读连接核对显示、当前行和日志尾。批次结束时关闭 Qt，再检查全部卡片及有序历史，然后删除临时目录。

| 独立测试 | 桌面 884×446 | 窄版 352×640 |
|---|---:|---:|
| 七类有序对逐项读回 | 49/49 | 49/49 |
| 包含两槽同号 | 7/7 | 7/7 |
| 不同号与倒序目标可区分 | 42/42 | 42/42 |
| 正常批次按钮点击 | 195 | 195 |
| 重放、版本冲突、按钮禁用等未改变状态 | 11/11 | 11/11 |
| 部分填写取消、已暂存取消、复位、重开读回 | 通过 | 通过 |

另有 11 种非法参数在创建窗口之前拒绝。第一次重开测试暴露了序号复用问题。某些按钮被拒后，操作序号会大于已提交的修订号。修复后以日志的最大已提交序号为准。冲突指同一序号收到不同选择，或两个选择争用同一旧版本。不同类别没有额外互斥规则。模型若给错顺序，窗口会按错误顺序保存，测试中的 42 项倒序对照依赖观察者另有预期顺序。这组测试没有读取语料或运行模型，所测是传输和状态保持。

主线将[队列接受和终态观察](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-automation/src/lib.rs#L1-L6)分开。[授权绑定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-contracts/src/final_use.rs#L54-L77)与[最终调用检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-contracts/src/final_use.rs#L695-L715)仍由宿主实施。这里的 verified 只证明本次本地草稿与输入顺序一致，读回摘要不具授权效力。

## 调用

要求 Python 3、PyQt5、Qt 离屏插件和 SQLite。驱动与工作进程放在同一目录。

```python
from qt_intent import run_pair, run_batch

one = run_pair(0, 1, layout="narrow")
several = run_batch([(6, 2), (2, 6), (4, 4)], layout="desktop")
```

```sh
python qt_intent.py 0 1 --layout narrow
python qt_intent.py --batch '[[6,2],[2,6],[4,4]]'
python qt_intent_test.py
```

qt_intent_results.json 含测试结果和三份源文件的 SHA-256，便于对照复算。

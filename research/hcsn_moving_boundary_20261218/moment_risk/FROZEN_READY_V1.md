# Moment risk 冻结就绪（正式运行前）

科学计算次数为 0；尚未执行单位测试或资格面板。理论与 protocol_v1 已固定，独立 reference 由 root 编写，不调用生产核。

## 静态检查

Scoped Ruff check exit 0；8 个本任务 Python 文件 scoped format 完成；仓规 just fmt exit 0。13 个新源及直接依赖 AST 解析成功。协议静态计数为 212 阶段、272 个坐标/1360 个组件有限差分、6 个单位测试。

## 源清单

| 相对研究根路径 | SHA-256 |
| --- | --- |
| `moment_risk/__init__.py` | `36060bb331ef3191df7c81047df3dc99b2b97e5fa0b464194abd457a7dd2b6b6` |
| `moment_risk/common.py` | `33386d4cf628733c39af96c1cd2b775a5769aa270398974f7a3ab9527622d5ef` |
| `moment_risk/numpy_channel.py` | `3292cae4e5ddcce8dc7ddc0c192a628b578769401e1c7bbd87059109d9d0b8b5` |
| `moment_risk/torch_channel.py` | `e990d2ab139687cfee240a5bdfd9b2781e7ac913b3fc2b5c35ac8194ba46af43` |
| `moment_risk/test_moment_risk.py` | `574bc3ed5bc78701a0d45efb00742b17af23fef4665cdc8991c3abdd345373f2` |
| `moment_risk/qualification_checks.py` | `aeadfca219ad42377a0fdc0a4988a7b0df4aaa6f02450a7df76a8bc90fe5f22f` |
| `moment_risk/interface_checks.py` | `ad7a617572a7ab84a90f6b7137cc212bd5f2444d7701df6d0114333bac63737d` |
| `moment_risk/qualify.py` | `987288077554da212925c02fd44c650734bd0f513a7e717f758b74d406cfe1f7` |
| `moment_risk/reference.py` | `13203a659e180d3b2d4c0af4d59f0b8f7e2565755cd5085018fb197741c2f114` |
| `moment_risk/protocol_v1.json` | `e1ad13084832aca8b137496a67daaa4cd5f09e266f89aa2c7c63c5cdba757551` |
| `moment_risk/THEORY_ZH.md` | `c35191d7e8a6c86efa2893b4f4dbbe6b5c471c3d2a0dbd2eb768ba086050ece3` |
| `moving_boundary.py` | `59581a0dde71039ef11cc944bc8cbd36c9051f6e53c6ceccd2aa351906c4f25f` |
| `smooth_risk.py` | `9b304f36bad2e6b5f0324778616c0a51899bb81c1891136db65e1dd82e71237a` |
| `torch_boundary.py` | `5334117d7060237751c0ad49aa0e6c05eeff8a174f377b16d2a2c26de1ede044` |
| `torch_smooth_risk.py` | `8e8aa57541fd77c16945578160f3bba0a1bc034c78f0d03a9730ca020a3a4c31` |

manifest SHA-256：`f57d21029cde647f27437e1a919721879a9d0759529afe788509ccffdb96f014`。

## 冻结范围

完整路径/初值/漂移/扩散链保留，q 与 times 固定；所有固定 buffers 与 extra_state 保持一致，父模块递归载入亦先校验本子模块。NumPy 停止行保留已计算归一化；Torch 停止行显式未计算哨兵，不把两者 A/C 直接相等比较。

无有限网格精确 C1、全参数概率范围、速度优势或完整网络训练结论。r0、signed entry mass defects、实际 alpha/kappa 与全部失败原样保存；正式运行先发布本清单全部源，使用全新目录，不重试覆盖。

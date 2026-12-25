# 正常 bind 的实际授权阻断

采用共享runtime功能合同后，原同账号同key的正常bind只派发一次。H `1a2a8e862c4-d253-1e384` 实际退出3，完整/持久/终态确认、双EOF71/0；原输出明确 `AUTH_KEYRING_LOCKED` / `authorization_required`。当前业务record事后仍为1327字节且SHA与事前相同，因此没有新kernel/submit/model运行。

这是本次正常工具实际返回的授权阻断；先前create选择existing assignment不等于授权失败，两者保留各自结果。没有改key、切账户、读凭据、绕过密钥环、重放bind或操作旧UNKNOWN。数值和HIA独立线路继续，正常恢复路径另外核查。

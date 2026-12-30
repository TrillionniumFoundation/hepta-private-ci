# R354 HIA 异常保留修复实际结果

预先固定 23 项菜单全部通过。单次实际 H job `1a2c50f7182-49c7-1cbef`，退出 0，双流完整持久化：stdout 648 B、stderr 0 B，终态发布确认；菜单历时 0.009439253000891767 秒。完整 RESULT 21,666 B / `757ffab16ccb74c0b68ae6f67d6ec6eb7418040fb89fed09f5da2b35cd143e49` 已按固定版本完整收取并接合 stdout pin。

实际四份源模块装载、4 次 fake leaf、8 次 fake 页面创建及 8 次 close；真实 native、ELF、NDU、NN forward/backward、根求解、子进程均 0。测试标签 forward 属于异常上下文壳。两个旧源预期负例均复现消息渲染覆盖主错误；修复后的 21 项案例保持原异常对象与 traceback、独立次错顺序、失败 poison 和返回字 `12884901895`。未发生未预期 first/late/cleanup 错误。

六件输入在部署、测试前、测试后三处的 SHA 和九项 metadata 完全相同。解释器前后完整身份相同；启动 argv 为 -I -S -B。应用显式读取 166,122 B，结果完整写入、fsync、close 21,666 B。Root 对原件和实际完成 59 项接合检查；没有重跑科学菜单。

H 返回 systemd 后端；请求为 100% CPU、256 MiB MemoryMax、30 秒外层期限，未另行读取 unit properties，因此不把这些请求数值写成额外实测资源属性。内层共同 15 秒期限内完成。结果只闭合该固定异常工程菜单，不扩充原 65 native / 560 RNE 科学结果，也未执行 registry/生产采用。完整原始请求、H 回执、二进制页、原 RESULT 文本和检查保存在 TRANSPORT.json。

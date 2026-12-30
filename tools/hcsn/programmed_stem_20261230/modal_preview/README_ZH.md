# 浏览器的四轨预览模块

运行时只需 preview.mjs。模块内嵌原输出头的 25,600 个 F32 权重，执行双事件投影和 Q24 算术，生成笔迹、静态 SVG、音码和触觉采样。不会联网、自动播放或驱动任何设备。使用浏览器原生 ES 模块，按站点现有方式提供 JS 模块即可。

## 接口

```js
import {openPreview} from './preview.mjs'
const preview = await openPreview()
const record = {
  status:'hypothesis', answer:'宁知松',
  authority:'DENY_ALL', external_actions:0
}
const packet = preview.emit(record)
const reception = preview.read(packet)
const {sampleRate, samples} = preview.audio(packet)
```

- `await openPreview()` 加载一次后可重复使用。headSHA256 是冻结头的预期摘要。每次初始化都会核对字节校验和，运行环境提供 Web Crypto 时还会核对 SHA-256，失败则抛异常。verified 仅表示该次 SHA-256 核对成功。头摘要并不核实答案真实性。
- `emit(record)` 接受 web_organ 的查询结果，例如 `preview.emit(h.dispatch({op:'query',lane:'parent',text:q}))`。必须包含 authority 为 DENY_ALL、external_actions 为数值 0。状态修改回执没有 status 时不可传入。
- `read(packet)` 按 modal_accept 的 pair 规则只读首尾状态。至少两个故障域必须各自唯一支持同一结论，其余域不得冲突。返回 status、label 为 null、authority 为 DENY_ALL、external_actions 为 0。只有声音，或只有同源笔迹和 SVG 时，结果为 unknown。两个域同时被替换、第三域丢失时仍可能误读，不能由此推断任何操作权限。
- `audio(packet)` 从固定 8 kHz、单声道、16 位 PCM WAVE 解出 Float32Array，整数除以 32768。每个时隙有 2,880 个采样点。这是三个频率编号构成的音码，不能朗读自然语言。

|上游 status|正文规则|发射状态|
|---|---|---|
|hypothesis|answer 是 1 至 38 个支持的字符，首尾无空格|候选|
|declined、signature、conflict、inactive、budget|answer 必须为 null|拒绝|
|rejected|不读 answer|拒绝|
|withdrawn|不读 answer，须明确传入|撤回|

原字表为 95 个可打印 ASCII、青贝宁知松和 ÉáéøćėŠš。没有自动去音标、替换或截断。字表外字符、组合附加符、过长答案或不合规的候选字符串抛 RangeError。页面可以保留上游原文并提示无法生成多媒体。其他未知状态和非法输入会抛异常。拒绝和撤回中间只有空白时隙。若需要展示原拒绝原因，请保存上游状态。

packet 内 wav、touch、ink 都是 Uint8Array，svg 为 ASCII 字符串。既可以直接传完整对象，也可将 `{wav:packet.wav,touch:packet.touch}` 交给 read。各轨保留 modal_state 的原格式。模块从不把外来 SVG 插入页面。

## 画布

```js
preview.draw(canvas, packet, {
  track:'ink', color:'#132d45', marker:'#a33416',
  background:'#ffffff', padding:8
})
preview.draw(waveCanvas, packet, {track:'audio'})
preview.draw(pulseCanvas, packet, {track:'touch'})
```

传入支持 2D 上下文的 canvas，绘图使用其现有的正整数 width、height。控件自行设置 CSS 尺寸和设备像素比。padding 使用画布内在像素。默认透明背景、默认轨 ink。调用会清空画布，建议每轨使用一个单独画布。

笔迹按 18 × 20 单元格排版，在整字处自动换行，选择适合画布宽高的缩放，末行居中。头尾用 marker 着色，正文用 color。绘制无需字体或文字测量。返回的 rows、columns、scale 可供页面判断字格是否太小。建议适当增大画布高度以改善长串可读性。音频和触觉每列取最小值与最大值，呈现时序包络。所有图都是静态绘制。

## 复算与范围

在本目录运行。构建脚本读取同级 modal_family、modal_state 和 modal_accept。它从原头加六列补丁，按 38 种实际出现的 32 位位型建立字典，每个权重用一个字符索引，解包时按小端逐位恢复。发射和接收代码也从相邻模块截取，保留协议。浏览器使用时无需构建脚本或相邻目录。

```sh
node build.cjs
node verify.mjs | cmp - RESULTS.json
```

build.cjs 默认仅检查生成段能否复现。显式传入 --write 才更新 preview.mjs 中标记后的内容。verify.mjs 需要 Node.js 支持 ES 模块和顶层 await。

本次实跑采用 V8 内存适配，加载时由测试器替代模块装载、文件、散列和解压接口。核对了 116 个记录的 464 路结果，覆盖全部 108 个字，逐字节或逐字符串与原实现一致。1,869,120 个 Float32 采样反算后均与原 PCM 一致。十六个整轨掩码中十个接受、六个拒判，和旧接收器对应。检查了五种拒绝映射与十三个非法记录。对 38 个汉字组成的长串和 38 个混合字符等，在模拟画布记录了 466 次绘制，检查坐标、线宽边界和变换栈。

另外以摘要接口替身检验了成功和摘要不符的两条路径。没有直接运行 Node CLI、真实浏览器模块加载、实际 Web Crypto 或像素栅格化，未做人耳听感测试。未在本模块测试上游事实推断。

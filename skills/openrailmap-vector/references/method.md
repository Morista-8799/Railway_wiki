# OpenRailwayMap 股道转矢量：方法与踩坑

## 为什么不用位图转矢量

试过三条路，都不行，别再走：

1. **marching squares 描像素轮廓** → 线条锯齿（位图转矢量的典型病症）。
2. **骨架化 + 贝塞尔拟合** → 道岔处多线汇聚被搅乱，断线、细碎、文字噪点，看不出原样。
3. **手工凭坐标描贝塞尔** → 弧度疏密全靠猜，走样更严重。

正解只有一条：**从 OSM 原始数据取股道几何，投影成 SVG 路径**。坐标来自数据，天然矢量、零失真。

## 关于 Exporter 工具

- `openrailwaymap-exporter`（Rust，MIT）能直接 `--svg` 导出，思路正确。
- 但本机装了仍编译不过：沙箱里 Windows Schannel 让 cargo/curl/git 无法 HTTPS（`SEC_E_NO_CREDENTIALS`），提权后下载成功却卡在 dlltool `CreateProcess`（路径空格 + 提权环境）。
- **不必再装它**：本 skill 的 Python 脚本只用 urllib（走自己的 TLS，沙箱内能连 Overpass），效果一样且无编译负担。
- 若环境允许，Rust 装在 `D:\Program Files\Rust`，仓库在 `D:\Development Repository`（一多指定的位置）。

## 定位：最关键的一步

**绝不能用车站中心坐标猜 bbox。** 中心点往往不在目标院落。

正确做法——用截图上读到的线路编号反查：

```powershell
python skills/openrailmap-vector/scripts/osm_yard_to_svg.py locate \
  --area "40.11,113.28,40.15,113.35" --refs 0028 1373 1374 --name 北辰西苑
```

print 出每个 ref 的 lat/lon 范围，据此圈 bbox。这次的教训：

- 按中心坐标猜到 lon 113.322 → 抓的是站东 1.5km 的另一片，形态完全不对；
- 反查发现 1373/1374 大包线在 lon 113.294–113.299，机务段就在这一带 → 才是正确的图。

地标（如「北辰西苑」）用 `--name` 查，可作第二锚点。注意 PowerShell 显示中文名可能乱码，但坐标数字可靠。

## 抓取与投影

- 标签筛选：`way["railway"="rail"]["service"="yard"]`；yard 是院内网状股道。若目标单位股道没标 service=yard，先小 bbox 用 `out tags` 看实际标签再定。
- 投影：局部等距，`kx=111320*cos(lat0)`（米/度经度），`ky=110540`（米/度纬度），`y` 取负让北在上。
- SVG：一个 `<g>` 包所有 `<path>`，`stroke-width=1`，`fill=none`。

## 踩坑清单

| 现象 | 原因 | 处理 |
|---|---|---|
| 抓到的不是目标院落 | 用中心坐标猜 bbox | 用截图线路编号 locate 反查 |
| 少了一整片股道、有孤儿线 | 按「短股道/跨度」过滤删了线 | 一条不删；范围靠 bbox 收紧 |
| 股道挤成黑团 | 线宽太粗 | `--stroke-width 1` |
| 两张图比例不一致 | 分别抓、缩放硬拼 | 统一 bbox 重抓一次 |
| Overpass 502/超时 | 服务不稳 | 脚本已内置多镜像重试 |
| 输出中文名乱码 | PowerShell 编码 | 不影响坐标；不用管 |

## 内部自查（渲染）

工作区系统 Python 无 PIL；用 bundled Python 渲染 SVG 路径自查：

```powershell
& "D:/Yiduo/dsh_home_dev/dsh-runtimes/dsh-primary-runtime/dependencies/python/python.exe" qa_script.py
```

qa 脚本用 PIL 解析 `<path d="..."/>` 的 M/L 点、画细线存 PNG，再 `read_image` 看。核对：股道束数量/走向、有无孤儿线、线宽疏密、与截图形态是否吻合。

## 产物约定

- 成品放 `notes/assets/`，命名 `<对象>_院内股道_OSM矢量.svg`。
- 被否的稿子移到系统临时目录（`退休`），不删文件——遵守工作区「只能退休不能删」。
- 收尾确认 `notes/assets/` 只留认可的成品。

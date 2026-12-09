---
name: openrailmap-vector
description: 从 OpenRailwayMap/OSM 提取铁路股道生成零失真矢量 SVG 时使用。触发词：OpenRailwayMap 转矢量、截图转 SVG、配线图、股道矢量、OSM 导出矢量、openrailmap。
---

# OpenRailwayMap 股道转矢量 SVG

把铁路站场截图变成**零失真矢量配线图**。核心：不描截图像素，直接从 OSM 数据取股道几何。

## 何时用

- 一多给了 OpenRailwayMap 截图，要「按原样」画成 SVG 配线图。
- 条目附属设施要附一张站区股道示意图，要求忠实、可缩放。

## 不用时

- 只是要一张随手示意的示意图（那就手画，不必取数据）。
- 目标区域 OSM 根本没有对应股道数据（先按下面「先验证数据」确认）。

## 最小流程

**1. 先用截图里的线路编号反查定位，别拿车站中心坐标猜 bbox。**
车站中心常常不在目标院落上——这次按中心坐标猜，整片抓错到 1.5km 外。

```powershell
python skills/openrailmap-vector/scripts/osm_yard_to_svg.py locate \
  --area "40.11,113.28,40.15,113.35" --refs 0028 1373 1374 --name 北辰西苑
```

读截图边上的线路编号（如 0028 京包、1373/1374 大包），反查落点；地标（小区/街名）也可当锚。

**2. 用反查到的经纬度圈 bbox，抓 yard 股道导出。**

```powershell
python skills/openrailmap-vector/scripts/osm_yard_to_svg.py export \
  --bbox "40.110,113.292,40.138,113.304" --out notes/assets/xxx.svg
```

**3. 内部渲染自查**（见 references）：形态对不对、有没有孤儿线、线宽/范围合不合适。

**4. 多张图要合并**：用一个覆盖全部区域的统一 bbox **重新抓一次**，不要缩放硬拼已有 SVG——同比例才真实。

## 铁律

- **一条股道都不删**：按「短股道/范围」过滤会丢掉整片运用区、并制造孤儿线。范围靠 bbox 收紧，不靠删线。
- **线宽默认 1**：粗线会把密集股道挤成黑团。
- **线宽/颜色/画布**都可调，见 `--help`。

细节、坑与验证方法见 [references/method.md](references/method.md)；脚本正文 [scripts/osm_yard_to_svg.py](scripts/osm_yard_to_svg.py)。

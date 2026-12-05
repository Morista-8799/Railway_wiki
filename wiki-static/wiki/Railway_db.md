---
type: schema:Article
schema:articleSection: "总览与规则"
---

# railway.db

工作区的中国铁路数据库 `../Train_Name/database/railway.db`（v2），线路网与车站主数据，19 表 / 10 视图，9.2 MB。

## 硬约定

- **两个里程**：`km` = 工务里程（K 值），`km_price` = 计价里程，说"里程"必须写清是哪个
- **前缀三态**：无前缀 = 运营中，`*` = 工程名／未建成，`^` = 已关闭
- **`station_id` = TMIS 码**
- **不推断**：缺就是 NULL，不猜

另有 `../Train_Name/database/trains.db` 存车次／经由／时刻**样本**（2023-12-15、2025-07-06 两份快照），不是运行图全量。

长叙述（站史、沿革、命名依据）放在本维基，库里只留结构化事实。

## 相关

[列车命名方案](Liewu_Mingming_Fangan.md) · [中国铁路](Zhongguo_Tielu.md)

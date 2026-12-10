---
type: schema:Article
schema:articleSection: "总览与规则"
---

# 中国铁路

中国铁路是以铁路网为骨架的运输体系。

## 相关条目

- [列车命名方案](Liewu_Mingming_Fangan.md)：名字挂线路／走廊，不挂车次；`naming.db` 退役后以该文档为准
- [京汉铁路](Jinghan_Tielu.md)、[贵昆铁路](Guikun_Tielu.md)、[南浔铁路](Nanxun_Tielu.md)、[丰沙铁路](Fengsha_Tielu.md)：线路沿革条目
- [大秦铁路](Daqin_Tielu.md)：重载运煤通道条目，含建设沿革、技术体系与运量纪录
- [railway.db](Railway_db.md)：结构化数据的字段约定（两个里程、前缀三态、TMIS 码、缺失值处理）

## 结构化数据

结构化事实以 `../Train_Name/database/railway.db` 为准；站史、沿革、命名依据等叙述性内容另立条目，库中只保留结构化字段。

## 临时区

### 正文移出（2026-12-10）

- 中国铁路是以铁路网为骨架的运输体系。本维基收录线路沿革、车站考据、列车命名方案与数据库口径说明。

### 数据库收录口径（原栏目，2026-12-10 迁入）

原「## 口径」节原文：

结构化事实以 `../Train_Name/database/railway.db` 为准；长叙述——站史、沿革、命名依据——放在本维基，库里只留结构化字段。

### 考据资料（原栏目，2026-12-10 迁入）

原「## 资料来源」节原文（该节无编号来源清单）：

- 公开时刻表数据集（RailRhythm12306 2025-07-06、12306-code-database 2023-12-15）存入 `../Train_Name/database/trains.db`，属样本口径
- 辉睿铁路网站点名录与站点页（2026-11-04 同步），原始材料在 `../Train_Name/database/_source/`
- 路路通桌面版离线数据（`../Train_Name/naming/llt_data/`，数据版本 20261105），未解出的私有二进制不计入结构化事实

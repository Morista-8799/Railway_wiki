# skill/ —— 工作方法索引

这里放**怎么做这套活**的方法，不放史实。史实（`notes/`）与方法（`skill/`）分开。

## 收录的技能

| 技能 | 何时用 | 入口 |
|---|---|---|
| incremental-build | 只改了少数几条笔记、要快速重建对应 HTML | [SKILL.md](incremental-build/SKILL.md) |
| model-article | 编写或打磨车站类典范条目 | [SKILL.md](model-article/SKILL.md) |
| wikipedia-style | 写条目正文的百科体语言与结构（导语、语气、质量阶梯） | [SKILL.md](wikipedia-style/SKILL.md) |
| encyclopedia-reference | 写中立参考页时的 NPOV、due weight、内链约定 | [SKILL.md](encyclopedia-reference/SKILL.md) |
| article-factcheck | 条目发布前自检：引用闭环、正文纯净、临时区边界 | [SKILL.md](article-factcheck/SKILL.md) |
| openrailmap-vector | 从 OpenRailwayMap/OSM 提取铁路股道生成零失真矢量 SVG | [SKILL.md](openrailmap-vector/SKILL.md) |

## 结构约定

每个技能目录：

```
<name>/
  SKILL.md        # 触发条件 + 最小流程；frontmatter 的 description 是发现信号
  references/     # 细节规范，按需下钻
  scripts/        # 可复用脚本（权威正文留在原处时用链接指向，不复制）
```

`SKILL.md` 只写索引和最小流程，规则正文只在一处定义、别处指回来——避免同一规矩抄两份后打架。新增或删除技能时同步更新上面的索引。

## 工作约定

- **先讨论，后动手**：每一处改动，先讲清楚打算改哪块、改成什么样，等一多点头才落盘；不自己挑完就写。
- **改完即预览**：每次修改 `notes/` 里的笔记后，都要跑一次 `python tools/build_page.py <笔记路径>` 重建对应页面，让一多能立刻预览。
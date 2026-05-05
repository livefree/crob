# Cookie Run: OvenBreak — Collection Tracker

`collection.html` 是一个纯前端单文件的 Cookie Run: OvenBreak 收藏追踪器，无需服务器，直接在浏览器中打开即可使用。内置 251 个饼干、274 个宠物、146 个宝物的完整数据，支持中英文双语显示。

---

## 功能概览

### 卡片浏览

- 三个标签页：**Cookies / Pets / Treasures**
- 每张卡片显示：物品图片、英文名、繁体中文名、稀有度标签、当前等级
- 底部进度条颜色随升级进度变化（绿色 → 橙色 → 红色）
- **鼠标悬停**弹出浮动面板，显示当前等级、碎片进度、技能说明

### 魔法糖（饼干专属）

- 卡片右下角显示魔法糖状态：
  - 无圆圈：该饼干没有魔法糖系统
  - 灰色圆圈 ✦：魔法糖尚未获得（Lv.0）
  - 糖果图标：已获得（Lv.1–4）
  - 糖果图标 + 彩虹发光：已升至最高等级（Lv.5 MAX）
- 点击卡片打开详情后，可在魔法糖区块点击 0–5 级圆点记录升级进度

### 组合加成图标（Combi）

卡片底部以小图标形式展示绑定关系：

| 类型 | 显示内容                        |
| ---- | ------------------------------- |
| 饼干 | 绑定宠物图片 + 绑定宝物图片     |
| 宠物 | 绑定饼干的头像（head portrait） |
| 宝物 | 所有绑定饼干的头像              |

详情弹窗中会显示绑定对象的名称和加成描述。

### 升级进度追踪

点击任意卡片打开详情弹窗：

- **等级条**：拖动或点击 −/+ 按钮调整等级
- **碎片条**：记录当前等级内的碎片数量
- **升级按钮**：一键升一级
- **满级按钮**：直接设为最高等级
- 进度实时保存至浏览器 localStorage

各稀有度最高等级与碎片消耗：

| 类型                | 最高等级 | 碎片阶梯（Lv.1→2, 2→3, …）                           |
| ------------------- | -------- | ---------------------------------------------------- |
| Legendary 饼干/宠物 | Lv.15    | 4, 1, 1, 1, 1, 2, 2, 2, 2, 4, 4, 4, 4, 4             |
| Epic 饼干/宠物      | Lv.15    | 2, 4, 10, 20, 20, 20, 25, 25, 30, 30, 30, 30, 30, 30 |
| Rare 饼干/宠物      | Lv.15    | 2, 4, 10, 20, 40, 80, 150×7, 200×5                   |
| Common / Special    | Lv.15    | 自动满级，无需追踪                                   |
| 宝物                | Lv.12    | 1×8, 2, 3, 4                                         |

### 筛选与排序

每个标签页均提供：

- **稀有度筛选**：All / Legendary / Epic / Rare / Common / Special
- **进度筛选**：All / 满级 / 升级中
- **排序方式**：
  - 默认（添加顺序）
  - 等级↓ / 等级↑
  - 稀有度
  - 发布时间（由新到旧）
  - 最新（自定义排序优先）
- **搜索框**：同时匹配英文名、繁体中文名、简体中文名

### 卡片管理

| 功能         | 说明                                                                        |
| ------------ | --------------------------------------------------------------------------- |
| **添加卡片** | 新增自定义物品                                                              |
| **编辑卡片** | 修改名称、图片URL、头像URL、魔法糖URL、Wiki链接、技能说明、发布日期、稀有度 |
| **合并卡片** | 选择两张卡片，逐字段选取保留哪一张的数据，另一张删除                        |
| **调整顺序** | 拖拽重新排列卡片位置，保存后持久化                                          |
| **还原数据** | 清除所有本地卡片修改，恢复内置原始数据（不影响升级进度）                    |

---

## 使用方法

### 启动

直接在浏览器中打开 `collection.html`，无需安装任何依赖或启动服务器。

### 记录升级进度

1. 点击任意卡片打开详情弹窗
2. 拖动等级条或点击 −/+ 按钮设置当前等级
3. 拖动碎片条记录当前等级内已收集的碎片数
4. 点击 **⬆ 升级** 或 **满级** 快速更新
5. 进度自动保存，关闭页面后不丢失

### 记录魔法糖进度（饼干）

1. 点击饼干卡片打开详情弹窗
2. 在「魔法糖等級」区块点击对应的圆点（0–5）
3. 点击 0 表示尚未获得，点击 5 表示已升至 MAX

### 导出进度

点击顶栏 **⬇ 导出进度** 按钮，下载 JSON 文件（文件名格式：`crob_backup_YYYY-MM-DD.json`）。

导出内容包括：

- 完整卡片数据（含所有本地修改）
- 所有物品的升级等级与碎片数
- 魔法糖升级等级
- 自定义排序顺序

### 导入进度

点击顶栏 **⬆ 导入进度** 按钮，选择之前导出的 JSON 文件。导入会更新：

- 卡片数据（如有）
- 升级进度
- 魔法糖进度
- 排序顺序

> 导入不会清除当前数据中没有的字段，仅按文件内容覆盖对应部分。

---

## 导入/导出数据格式

### 顶层结构

```json
{
  "version": 4,
  "exported_at": "2025-05-03T12:00:00.000Z",
  "cookies": [
    /* 饼干卡片数组 */
  ],
  "pets": [
    /* 宠物卡片数组 */
  ],
  "treasures": [
    /* 宝物卡片数组 */
  ],
  "levels": {
    "cookies": { "饼干名称": { "level": 15, "fragments": 0 } },
    "pets": { "宠物名称": { "level": 10, "fragments": 3 } },
    "treasures": { "宝物名称": { "level": 12, "fragments": 0 } }
  },
  "candy_levels": {
    "饼干名称": 5
  },
  "order": {
    "cookies": { "饼干名称": 1 },
    "pets": { "宠物名称": 2 },
    "treasures": { "宝物名称": 3 }
  },
  "settings": {}
}
```

### 卡片对象字段

#### 饼干（Cookies）

| 字段              | 类型          | 说明                                                         |
| ----------------- | ------------- | ------------------------------------------------------------ |
| `name_en`         | string        | 英文名                                                       |
| `name_tw`         | string        | 繁体中文名                                                   |
| `name_cn`         | string        | 简体中文名                                                   |
| `rarity`          | string        | 稀有度：`legendary` / `epic` / `rare` / `common` / `special` |
| `rarity_tw`       | string        | 稀有度中文标签                                               |
| `image_url`       | string        | 卡面图片 URL                                                 |
| `head_url`        | string        | 头像图片 URL（用于 Combi 图标）                              |
| `magic_candy_url` | string        | 魔法糖图片 URL（空字符串表示无魔法糖系统）                   |
| `wiki_url_en`     | string        | Fandom 英文 Wiki 链接                                        |
| `ability_tw`      | string        | 技能说明（中文）                                             |
| `release_date`    | string        | 发布日期，格式 `YYYY-MM-DD`                                  |
| `internal_id`     | string        | 游戏内部 ID，格式 `cookie0001`                               |
| `combi_pet`       | object        | 绑定宠物：`{ name, wiki, bonus }`                            |
| `combi_treasure`  | object\|array | 绑定宝物：`{ name_en, image_url }` 或数组                    |
| `tags`            | array         | 游戏标签，如 `["Brave"]`                                     |
| `lang`            | object        | 多语言名称：`{ ko, ja, zh, th }`                             |
| `gifts`           | object        | 礼物偏好：`{ "50": [...], "15": [...], "0": [...] }`         |

#### 宠物（Pets）

| 字段                              | 类型   | 说明                                        |
| --------------------------------- | ------ | ------------------------------------------- |
| `name_en` / `name_tw` / `name_cn` | string | 名称                                        |
| `rarity` / `rarity_tw`            | string | 稀有度                                      |
| `image_url`                       | string | 卡面图片 URL                                |
| `wiki_url_en`                     | string | Wiki 链接                                   |
| `release_date`                    | string | 发布日期                                    |
| `combi_cookie`                    | object | 绑定饼干：`{ name, wiki, bonus, head_url }` |
| `tags`                            | array  | 游戏标签                                    |
| `lang`                            | object | 多语言名称                                  |

#### 宝物（Treasures）

| 字段                              | 类型   | 说明                                                                                       |
| --------------------------------- | ------ | ------------------------------------------------------------------------------------------ |
| `name_en` / `name_tw` / `name_cn` | string | 名称                                                                                       |
| `rarity` / `rarity_tw`            | string | 稀有度                                                                                     |
| `image_url`                       | string | 卡面图片 URL                                                                               |
| `wiki_url_en`                     | string | Wiki 链接                                                                                  |
| `release_date`                    | string | 发布日期                                                                                   |
| `combi_bonus`                     | object | 组合加成：`{ cookies: ["饼干名"], bonus: "加成描述", cookie_heads: [{ name, head_url }] }` |
| `lang`                            | object | 多语言名称                                                                                 |

### levels 字段

`levels` 对象以物品的**主要名称**（`name_tw` 优先，其次 `name_en`）为键：

```json
"levels": {
  "cookies": {
    "勇敢餅乾": { "level": 25, "fragments": 0 },
    "海仙女餅乾": { "level": 12, "fragments": 8 }
  },
  "pets": {
    "巧克力滴露": { "level": 15, "fragments": 0 }
  },
  "treasures": {
    "紅蘿蔔狂風火箭": { "level": 12, "fragments": 0 }
  }
}
```

- `level`：当前等级（0 = 未获得）
- `fragments`：当前等级内已积累的碎片数

### candy_levels 字段

以饼干主要名称为键，值为 0–5 的整数：

```json
"candy_levels": {
  "勇敢餅乾": 5,
  "海仙女餅乾": 3,
  "DJ餅乾": 0
}
```

- `0`：尚未获得魔法糖
- `1–4`：已升级至对应等级
- `5`：MAX 最高等级

### order 字段

记录每个标签页的卡片排列顺序，值为正整数（从 1 开始）：

```json
"order": {
  "cookies": {
    "勇敢餅乾": 1,
    "活潑餅乾": 2
  },
  "pets": {},
  "treasures": {}
}
```

---

## 本地存储

页面使用浏览器 localStorage 保存数据，键名如下：

| 键名               | 内容                              |
| ------------------ | --------------------------------- |
| `crob_progress_v2` | 升级进度 + 魔法糖进度（统一存储） |
| `crob_order_v1`    | 卡片排列顺序                      |
| `crob_items_v1`    | 本地修改过的卡片数据              |

> 清除浏览器缓存或使用无痕模式会丢失本地进度，建议定期导出备份。

---

## 数据来源

卡片数据通过以下脚本从 [Cookie Run Wiki (Fandom)](https://cookierun.fandom.com/wiki/) 抓取：

- `scraper/wiki_scraper.py` — 抓取基础列表
- `scraper/detail_scraper.py` — 抓取各物品详情页
- `scraper/fix_details.py` — 修复缺失字段、补充图片 URL

抓取结果存放于 `scraper/output/` 目录：

- `detail_cookies.json`（250 条）
- `detail_pets.json`（274 条）
- `detail_treasures.json`（146 条）

运行 `patch_collection.py` 将 JSON 数据合并入 `collection.html`。

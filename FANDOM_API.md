# Fandom Wiki API 使用说明

本文档记录 Fandom（原 Wikia）平台的页面 URL 规则、图片 URL 规则与 MediaWiki API 接口，适用于 Cookie Run 系列 Wiki 数据抓取。

---

## 一、Wiki 站点

本项目使用两个 Wiki 站点：

| 站点 | 域名 | 图片前缀 | 主要语言 |
|------|------|----------|----------|
| 英文 Wiki | `cookierun.fandom.com` | `static.wikia.nocookie.net/cookierun` | 英文 |
| 繁体中文 Wiki | `cookierunseries.fandom.com` | `static.wikia.nocookie.net/cookierunseries` | 繁体中文 |

---

## 二、页面 URL 规则

### 2.1 标准页面

```
https://{wiki}.fandom.com/wiki/{Page_Title}
```

- `{wiki}`：站点子域，如 `cookierun`、`cookierunseries`
- `{Page_Title}`：页面标题，空格替换为 `_`，大小写敏感（首字母自动大写）

示例：
```
https://cookierun.fandom.com/wiki/Brave_Cookie
https://cookierunseries.fandom.com/wiki/勇敢餅乾
```

### 2.2 分类页面

```
https://{wiki}.fandom.com/wiki/Category:{Category_Name}
```

示例：
```
https://cookierun.fandom.com/wiki/Category:Cookies
https://cookierun.fandom.com/wiki/Category:Pets
```

### 2.3 文件页面（图片元信息）

```
https://{wiki}.fandom.com/wiki/File:{Filename.ext}
```

示例：
```
https://cookierun.fandom.com/wiki/File:Brave_Cookie.png
```

---

## 三、图片 URL 规则

### 3.1 图片 URL 完整结构

```
https://static.wikia.nocookie.net/{wiki}/images/{h1}/{h1h2}/{filename}.{ext}
    /revision/latest
    [/{transform}[/{params}]]
    [?cb={cache_buster}]
```

各段说明：

| 段 | 说明 |
|----|------|
| `{wiki}` | Wiki 站点名，如 `cookierun`、`cookierunseries` |
| `{h1}/{h1h2}` | 文件 MD5 哈希前缀：第1个字符 / 前2个字符，如 `3/31` |
| `{filename}.{ext}` | 原始文件名，包含扩展名 |
| `/revision/latest` | 指向文件的最新版本（必须，详见 3.3） |
| `/{transform}` | 可选变换，详见 3.2 |
| `?cb={cache_buster}` | 可选缓存参数，Unix 时间戳（毫秒），不影响图片内容 |

示例（完整地址）：
```
https://static.wikia.nocookie.net/cookierun/images/3/31/Icy_birdie.png/revision/latest/scale-to-width-down/95?cb=20230926021018
```

### 3.2 图片变换参数

在 `/revision/latest` 之后可附加变换路径，常用选项：

| 变换路径 | 说明 | 示例 |
|----------|------|------|
| （无） | 返回原始尺寸图片 | `.../revision/latest` |
| `/scale-to-width-down/{w}` | 等比缩放，宽度不超过 `{w}` px | `.../revision/latest/scale-to-width-down/300` |
| `/scale-to-height-down/{h}` | 等比缩放，高度不超过 `{h}` px | `.../revision/latest/scale-to-height-down/200` |
| `/window-crop/width/{w}/x-offset/{x}/y-offset/{y}/height/{h}` | 裁剪指定区域后缩放 | |
| `/thumbnail/width/{w}/height/{h}` | 生成缩略图（可能裁剪） | |
| `/smart-crop/width/{w}/height/{h}` | 智能裁剪（内容感知） | |
| `/fixed-aspect-ratio-down/width/{w}/height/{h}` | 固定宽高比缩放 | |

> **建议**：数据存储时只保留 `/revision/latest` 之前的基础 URL，显示时再按需附加变换参数，避免固化缩放值。

### 3.3 `revision/latest` 的必要性

两个 Wiki 的图片 CDN 行为不同：

| Wiki | 不带 `/revision/latest` | 带 `/revision/latest` |
|------|------------------------|----------------------|
| `cookierun`（英文） | ✅ 可直接访问 | ✅ 可访问 |
| `cookierunseries`（繁中） | ❌ 返回 404 | ✅ 可访问 |

**结论**：统一保留 `/revision/latest`，对两个 Wiki 均有效。

### 3.4 URL 清理规则

从 Wiki 页面抓取的图片 URL 可能带有缩放后缀和缓存参数，清理时：

1. 保留到 `/revision/latest` 为止
2. 去除 `/scale-to-width-down/...`、`/thumbnail/...` 等变换段
3. 去除 `?cb=...` 查询参数

Python 示例：
```python
import re

def normalize_image_url(url):
    """去除缩放变换和缓存参数，只保留到 /revision/latest"""
    # 移除 /revision/latest 之后的所有内容
    url = re.sub(r'(/revision/latest)(?:/[^?]*)?(\?.*)?$', r'\1', url)
    return url

# 示例
raw = "https://static.wikia.nocookie.net/cookierun/images/3/31/Icy_birdie.png/revision/latest/scale-to-width-down/95?cb=20230926021018"
clean = normalize_image_url(raw)
# → "https://static.wikia.nocookie.net/cookierun/images/3/31/Icy_birdie.png/revision/latest"
```

---

## 四、MediaWiki API

Fandom 基于 MediaWiki 构建，支持标准 MediaWiki API。

### 4.1 API 入口

```
https://{wiki}.fandom.com/api.php
```

所有请求均为 GET，返回格式通过 `format` 参数指定（推荐 `json`）。

### 4.2 常用 Action

#### 4.2.1 查询页面内容（`action=query`）

**获取页面原始 Wikitext：**
```
https://cookierun.fandom.com/api.php
  ?action=query
  &titles=Brave_Cookie
  &prop=revisions
  &rvprop=content
  &rvslots=main
  &format=json
```

**获取页面分类：**
```
?action=query&titles=Brave_Cookie&prop=categories&format=json
```

**获取页面内嵌图片列表：**
```
?action=query&titles=Brave_Cookie&prop=images&format=json
```

**获取页面链接：**
```
?action=query&titles=Brave_Cookie&prop=links&format=json
```

#### 4.2.2 查询分类成员（`action=query` + `list=categorymembers`）

```
https://cookierun.fandom.com/api.php
  ?action=query
  &list=categorymembers
  &cmtitle=Category:Cookies
  &cmlimit=500
  &cmtype=page
  &format=json
```

| 参数 | 说明 |
|------|------|
| `cmtitle` | 分类页面名 |
| `cmlimit` | 每次返回条数，最大 500（登录账号可到 5000） |
| `cmtype` | `page`（文章）、`subcat`（子分类）、`file`（文件） |
| `cmcontinue` | 分页 token，出现在响应的 `continue` 字段中 |

分页示例（Python）：
```python
import requests

def get_category_members(wiki, category):
    url = f"https://{wiki}.fandom.com/api.php"
    params = {
        "action": "query",
        "list": "categorymembers",
        "cmtitle": f"Category:{category}",
        "cmlimit": 500,
        "cmtype": "page",
        "format": "json",
    }
    members = []
    while True:
        resp = requests.get(url, params=params).json()
        members.extend(resp["query"]["categorymembers"])
        if "continue" not in resp:
            break
        params["cmcontinue"] = resp["continue"]["cmcontinue"]
    return members
```

#### 4.2.3 搜索页面（`action=query` + `list=search`）

```
?action=query&list=search&srsearch=Brave+Cookie&srlimit=10&format=json
```

#### 4.2.4 获取文件信息（`action=query` + `prop=imageinfo`）

```
https://cookierun.fandom.com/api.php
  ?action=query
  &titles=File:Brave_Cookie.png
  &prop=imageinfo
  &iiprop=url|size|mime|timestamp
  &format=json
```

返回字段：
- `url`：文件的完整直链（含 `/revision/latest`）
- `thumburl` + `thumbwidth`：缩略图
- `width` / `height`：原始尺寸
- `size`：文件大小（字节）
- `timestamp`：最后上传时间

批量查询（多文件以 `|` 分隔）：
```
?action=query&titles=File:Cookie1.png|File:Cookie2.png&prop=imageinfo&iiprop=url&format=json
```

> 单次批量最多 50 个标题。

#### 4.2.5 解析页面 HTML（`action=parse`）

```
https://cookierun.fandom.com/api.php
  ?action=parse
  &page=Brave_Cookie
  &prop=text
  &format=json
```

返回渲染后的 HTML，适合提取 infobox 等模板渲染结果。
若只需特定 section：
```
?action=parse&page=Brave_Cookie&prop=text&section=0&format=json
```

### 4.3 请求注意事项

- **User-Agent**：建议设置自定义 UA，例如 `MyCrawler/1.0 (contact@example.com)`，避免被 CDN 限流
- **请求频率**：建议每次请求间隔 ≥ 0.5 秒，批量任务可设 1 秒
- **编码**：页面标题中的空格用 `_` 或 `%20` 均可；非 ASCII 字符需 URL 编码
- **HTTPS**：所有请求使用 HTTPS，HTTP 会被重定向

---

## 五、Fandom 专有 API v1

Fandom 提供了额外的 REST API（非标准 MediaWiki）：

```
https://{wiki}.fandom.com/api/v1/
```

### 5.1 搜索文章

```
GET /api/v1/Search/List?query={keyword}&limit=25&namespaces=0
```

### 5.2 获取多篇文章摘要

```
GET /api/v1/Articles/Details?ids={id1},{id2}&abstract=500
```

### 5.3 获取文章列表（按分类）

```
GET /api/v1/Articles/List?category={Category_Name}&limit=25
```

> Fandom v1 API 已部分弃用，稳定性不如标准 MediaWiki API，优先使用 `api.php`。

---

## 六、本项目 Scraper 使用的 URL 模式

### 6.1 分类入口

| 类型 | URL |
|------|-----|
| 英文饼干列表 | `https://cookierun.fandom.com/wiki/Category:Cookies` |
| 英文宠物列表 | `https://cookierun.fandom.com/wiki/Category:Pets` |
| 英文宝物列表 | `https://cookierun.fandom.com/wiki/Category:Treasures` |

### 6.2 详情页

```
https://cookierun.fandom.com/wiki/{Cookie_Name_en}
https://cookierunseries.fandom.com/wiki/{Cookie_Name_tw}
```

### 6.3 图片直链格式（本项目规范）

项目内存储的图片 URL 统一为：

```
https://static.wikia.nocookie.net/{wiki}/images/{h1}/{h1h2}/{filename}.{ext}/revision/latest
```

不含变换参数，不含 `?cb=...`，渲染时可按需追加 `/scale-to-width-down/300` 等变换路径。

---

## 七、参考链接

- [MediaWiki API 官方文档](https://www.mediawiki.org/wiki/API:Main_page)
- [MediaWiki API:Categorymembers](https://www.mediawiki.org/wiki/API:Categorymembers)
- [MediaWiki API:Imageinfo](https://www.mediawiki.org/wiki/API:Imageinfo)
- [Cookie Run Wiki（英文）](https://cookierun.fandom.com/wiki/)
- [Cookie Run Wiki（繁体中文）](https://cookierunseries.fandom.com/wiki/)

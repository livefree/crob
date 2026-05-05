#!/usr/bin/env python3
"""
Cookie Run: OvenBreak Wiki 数据抓取脚本 v3
策略：MediaWiki action=parse 获取 wikitext，用正则解析结构化数据

运行: python3 wiki_scraper.py
输出: scraper/output/ 目录下的 JSON 文件
"""

import sys, subprocess, json, re, time
from pathlib import Path

def _ensure_deps():
    missing = []
    for pkg, imp in [("requests","requests")]:
        try: __import__(imp)
        except ImportError: missing.append(pkg)
    if missing:
        print(f"正在安装依赖: {', '.join(missing)}")
        ret = subprocess.run([sys.executable,"-m","pip","install","--quiet"]+missing, capture_output=True)
        if ret.returncode != 0:
            subprocess.run([sys.executable,"-m","pip","install","--quiet","--break-system-packages"]+missing, check=True)
_ensure_deps()

import requests

# ── 配置 ─────────────────────────────────────────────────────────────────────
OUTPUT_DIR = Path(__file__).parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
S = requests.Session()
S.headers.update(HEADERS)

EN_API = "https://cookierun.fandom.com/api.php"
TW_API = "https://cookierunseries.fandom.com/zh-tw/api.php"

# Article ID（从 wgArticleId JS 变量提取，已确认）
EN_IDS = {"cookies": 51117, "pets": 51512, "treasures": 51910}
TW_IDS = {"cookies": 447,   "pets": 6369,  "treasures": 531}

# 英文 wikitext rarity 代码 → 内部代码
EN_RARITY = {"c":"D", "r":"C", "e":"B", "epic":"B",
              "l":"A", "legendary":"A", "s":"S", "special":"S"}

# 繁体稀有度文字 → 内部代码
TW_RARITY = {"普通":"D", "稀有":"C", "超級稀有":"B", "傳奇":"A", "特殊":"S"}

DELAY = 0.6

# ── 工具 ─────────────────────────────────────────────────────────────────────
def get_wikitext(api_url, pageid):
    r = S.get(api_url, params={
        "action":"parse", "pageid":pageid, "prop":"wikitext",
        "disablelimitreport":1, "format":"json"
    }, timeout=20)
    r.raise_for_status()
    return r.json()["parse"]["wikitext"]["*"]

def save(data, filename):
    path = OUTPUT_DIR / filename
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"  ✓ {filename}  ({len(data)} 条)")
    return path

# ── 图片 URL：批量从 MediaWiki imageinfo 获取 ─────────────────────────────────
def fetch_image_urls(api_url, filenames, batch=40):
    """
    输入文件名列表（如 ["GingerBrave.png", "Zombie Cookie.png"]），
    返回 {filename: url} 字典。
    """
    result = {}
    unique = list(dict.fromkeys(filenames))  # 去重保序
    for i in range(0, len(unique), batch):
        batch_files = unique[i:i+batch]
        titles = "|".join(f"File:{f}" for f in batch_files)
        try:
            r = S.get(api_url, params={
                "action":"query", "titles":titles,
                "prop":"imageinfo", "iiprop":"url",
                "format":"json"
            }, timeout=20)
            r.raise_for_status()
            pages = r.json().get("query",{}).get("pages",{})
            for page in pages.values():
                title = page.get("title","")
                fname = title.replace("File:","",1)
                info = page.get("imageinfo",[])
                if info:
                    # 去掉 /revision/latest/... 后缀，保留基础 URL
                    url = re.sub(r"/revision/latest.*","", info[0].get("url",""))
                    result[fname] = url
        except Exception as e:
            print(f"    [imageinfo 批次 {i//batch+1}] 失败: {e}")
        time.sleep(DELAY)
    return result

# ── 英文 wiki 解析：{{large icon|...}} 模板 ───────────────────────────────────
def parse_en_list(wikitext, category):
    """
    解析 {{large icon|...}} 和 {{small icon|...}} 模板（宠物用 small icon）。
    字段：file, link, type, rarity
    """
    # 同时匹配 large icon 和 small icon
    pattern = r"\{\{(?:large|small) icon\s*\|([^}]+)\}\}"
    items = []
    seen = set()
    for m in re.finditer(pattern, wikitext, re.IGNORECASE):
        raw = m.group(1)
        fields = {}
        for part in raw.split("|"):
            if "=" in part:
                k, v = part.split("=", 1)
                fields[k.strip().lower()] = v.strip()

        file_name  = fields.get("file","")
        link       = fields.get("link","")
        rarity_raw = fields.get("rarity","").lower()
        item_type  = fields.get("type","").lower()

        # 按分类过滤 type 字段
        if category == "pets"      and item_type not in ("pet",""):      continue
        if category == "cookies"   and item_type not in ("cookie",""):   continue
        if category == "treasures" and item_type not in ("treasure",""): continue

        name_en = link.replace("_"," ").strip()
        if not name_en or name_en in seen:
            continue
        seen.add(name_en)

        rarity = EN_RARITY.get(rarity_raw, "?")
        # common/r/e/l 缩写额外处理
        if rarity == "?" and rarity_raw:
            for k, v in EN_RARITY.items():
                if rarity_raw.startswith(k):
                    rarity = v
                    break

        item = {
            "name_en":       name_en,
            "rarity":        rarity,
            "rarity_raw_en": rarity_raw,
            "file_en":       file_name,
            "wiki_url_en":   f"https://cookierun.fandom.com/wiki/{link.replace(' ','_')}",
            "image_url":     "",
        }

        # 饼干专属：标注可获得性
        # "always" = Common/Rare/Epic/Legendary，无论是否获得均出现在饼干列表
        # "event"  = Special（活动限定）或 Temporary（NPC/临时）
        if category == "cookies":
            item["available"] = "event" if rarity_raw in ("s", "special", "t") else "always"

        items.append(item)

    return items

# ── 繁体 cookie 解析：article-table 格式 ─────────────────────────────────────
def parse_tw_cookies(wikitext):
    """
    解析繁体饼干列表 wikitext 中的表格行。
    格式：
      |[[页面名(CROB版)|显示名]]
      |[[File:xxx.png|75px]]
      |<span ...>'''稀有度'''</span>
      |能力描述
      |解锁条件
      |实装日期（有时 rowspan）
    """
    items = []
    # 按表格分割（以 {| 开始，以 |} 结束）
    tables = re.split(r"^\{\|", wikitext, flags=re.MULTILINE)

    for table in tables:
        # 只处理含饼干稀有度颜色 span 的表格（跳过导航、NPC 等无关表）
        if not re.search(r"'''(?:普通|稀有|超級稀有|傳奇|特殊)'''", table):
            continue

        # 找所有数据行（以 |- 分隔）
        rows = re.split(r"^\|\-", table, flags=re.MULTILINE)
        # 跳过第一个块（表头声明）；若第一块含 scope="col" 则跳过2块
        skip = 2 if "稀有度" in (rows[0] + (rows[1] if len(rows) > 1 else "")) else 1
        for row in rows[skip:]:
            lines = [l.strip() for l in row.strip().splitlines() if l.strip()]
            if not lines:
                continue

            # 解析各字段
            name_tw = ""
            file_name = ""
            rarity_tw = ""
            ability = ""
            unlock = ""
            release_date = ""

            for line in lines:
                # 名称行：|[[页面名(CROB版)|显示名]] 或 |[[显示名]]
                m = re.match(r"^\|+\[\[(?:[^\]|]+\|)?([^\]]+)\]\]\s*(?:<sup>.*)?$", line)
                if m and not name_tw and "File:" not in line:
                    name_tw = m.group(1).rstrip("+☆* \t").strip()
                    continue

                # 图片行：|[[File:xxx.png|...]]
                mf = re.search(r"\[\[File:([^\]|]+)", line, re.IGNORECASE)
                if mf and not file_name:
                    file_name = mf.group(1).strip()
                    continue

                # 稀有度行：含'''稀有度文字'''
                mr = re.search(r"'''(普通|稀有|超級稀有|傳奇|特殊)'''", line)
                if mr and not rarity_tw:
                    rarity_tw = mr.group(1)
                    continue

                # 实装日期行（含年份）
                md = re.search(r"(\d{4}年\d{1,2}月\d{1,2}日|\d{4}年\d{1,2}月)", line)
                if md and not release_date:
                    release_date = md.group(1)
                    continue

                # 能力（能力列紧跟稀有度之后，一般是纯文字行）
                if rarity_tw and not ability and line.startswith("|") and "[[" not in line and "File:" not in line:
                    val = line.lstrip("|").strip()
                    if val and not re.match(r"^\d", val) and val != "無":
                        ability = val
                    continue

            if name_tw and rarity_tw:
                items.append({
                    "name_tw":     name_tw,
                    "rarity_tw":   rarity_tw,
                    "rarity":      TW_RARITY.get(rarity_tw, ""),
                    "file_tw":     file_name,
                    "ability_tw":  ability,
                    "release_date":release_date,
                    "wiki_url_tw": "",   # 后续可补充
                    "image_url":   "",
                })

    return items

# ── 繁体 pet 解析：gallery 格式 ───────────────────────────────────────────────
def parse_tw_pets(wikitext):
    """
    解析繁体宠物 wikitext 中的 <gallery> 块。
    gallery 内每行格式（无 File: 前缀）：
      filename.png|[[PageName(CROB版)|DisplayName]]
      filename.png|30px|[[PageName]]          ← 带尺寸参数
      [[File:filename.png|[[Name]]            ← 少数格式错误行
    同时从 == 标题 == 推断稀有度。
    """
    items = []
    seen  = set()

    # 当前稀有度区段（从 == 标题 == 推断）
    rarity_by_section = {
        "普通寵物": "D", "稀有寵物": "C",
        "超級稀有寵物": "B", "傳奇寵物": "A", "特殊寵物": "S",
    }
    current_rarity = ""

    for line in wikitext.splitlines():
        line = line.strip()

        # 更新当前稀有度区段
        sec = re.match(r"==+\s*'''?([^'=]+?)'''?\s*==+", line)
        if sec:
            for key, val in rarity_by_section.items():
                if key in sec.group(1):
                    current_rarity = val
                    break
            continue

        # 跳过 gallery 标签本身、空行、注释
        if not line or line.startswith("<") or line.startswith("=") or line.startswith("*"):
            continue

        # 处理格式错误行：[[File:xxx.png|[[Name(CROB版)|Name]]
        mf = re.match(r"\[\[File:([^\]|]+\.(?:png|jpg|gif|webp))[^\]]*\]\[?\[([^\]|]+)(?:\|([^\]]+))?\]\]?", line, re.IGNORECASE)
        if mf:
            file_name = mf.group(1).strip()
            name = (mf.group(3) or mf.group(2) or "").strip()
            name = re.sub(r"\(CROB[^)]*\)", "", name).strip().rstrip("+☆* ")
            if name and name not in seen:
                seen.add(name)
                items.append({"name_tw": name, "rarity": current_rarity, "file_tw": file_name, "image_url": ""})
            continue

        # 标准 gallery 行：filename.png|...
        # 可能有尺寸参数：filename.png|30px|[[Name]]
        m = re.match(r"([^\[\n|]+\.(?:png|jpg|gif|webp))\|(?:\d+px\|)?(.+)", line, re.IGNORECASE)
        if not m:
            continue

        file_name = m.group(1).strip()
        rest      = m.group(2).strip()

        # 从 rest 提取名称：[[PageName(CROB版)|DisplayName]] 或 [[Name]] 或纯文字
        name_m = re.search(r"\[\[(?:[^\]|]+\|)?([^\]]+)\]\]", rest)
        if name_m:
            name = name_m.group(1).strip()
        else:
            name = rest.strip()

        name = re.sub(r"\(CROB[^)]*\)", "", name).strip().rstrip("+☆* ")
        if not name or name in seen or len(name) < 2:
            continue

        seen.add(name)
        items.append({
            "name_tw":   name,
            "rarity":    current_rarity,
            "file_tw":   file_name,
            "image_url": "",
        })

    return items

# ── 繁体 treasure 解析 ────────────────────────────────────────────────────────
def parse_tw_treasures(wikitext):
    """
    繁体宝物 wikitext 通常为 wikitable 格式，每格一个宝物。
    格式：[[File:xxx.png|100px]]<br>[[宝物名]]
    或：  [[宝物名]]<br>[[File:xxx.png|100px]]
    """
    items = []
    seen = set()

    # 匹配 File + 名称 组合
    pattern = r"File:([^\]|]+\.(?:png|jpg|gif|webp))[^\]]*\]\].*?\[\[([^\]|]+)(?:\|([^\]]+))?\]\]"
    for m in re.finditer(pattern, wikitext, re.IGNORECASE | re.DOTALL):
        file_name = m.group(1).strip()
        name = (m.group(3) or m.group(2) or "").strip()
        name = re.sub(r"\(CROB.*?\)","",name).strip()
        if name and name not in seen and "File:" not in name:
            seen.add(name)
            items.append({"name_tw":name, "file_tw":file_name, "image_url":""})

    # 反向：名称在前、图片在后
    pattern2 = r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\].*?File:([^\]|]+\.(?:png|jpg|gif|webp))"
    for m in re.finditer(pattern2, wikitext, re.IGNORECASE | re.DOTALL):
        name = (m.group(2) or m.group(1) or "").strip()
        file_name = m.group(3).strip()
        name = re.sub(r"\(CROB.*?\)","",name).strip()
        if name and name not in seen and "File:" not in name and len(name) > 1:
            seen.add(name)
            items.append({"name_tw":name, "file_tw":file_name, "image_url":""})

    return items

# ── 英文宝物：<gallery> 格式 + 章节标题标注稀有度 ────────────────────────────
def parse_en_treasures(wikitext):
    """
    英文宝物 wikitext 使用 <gallery> 块，每行格式：
      filename.png|80px|link=LinkName|[[DisplayName]]
    稀有度从章节标题中读取：'''Rare/Epic/Legendary/Special/POWER+ Treasures'''
    """
    # 章节标题 → 内部稀有度代码
    SECTION_RARITY = {
        "Rare":      "C",
        "Epic":      "B",
        "Legendary": "A",
        "Special":   "S",
        "POWER+":    "B",   # POWER+ 与 Epic 同级
    }
    SECTION_RARITY_RAW = {
        "Rare":      "r",
        "Epic":      "e",
        "Legendary": "l",
        "Special":   "s",
        "POWER+":    "e",
    }

    items = []
    seen = set()
    current_rarity = ""
    current_rarity_raw = ""
    in_gallery = False

    for line in wikitext.splitlines():
        stripped = line.strip()

        # 检测章节标题（含 '''Xxx Treasures'''）
        sec = re.search(r"'''(Rare|Epic|Legendary|Special|POWER\+) Treasures'''", stripped)
        if sec:
            key = sec.group(1)
            current_rarity = SECTION_RARITY.get(key, "")
            current_rarity_raw = SECTION_RARITY_RAW.get(key, "")
            continue

        # gallery 开始/结束
        if stripped.startswith("<gallery"):
            in_gallery = True
            continue
        if stripped == "</gallery>":
            in_gallery = False
            continue
        if not in_gallery or not stripped:
            continue

        # 解析 gallery 行：filename.png|...|[[DisplayName]]
        # 格式：Shield Bubble Gun.png|80px|link=Shield Bubble Gun|[[Shield Bubble Gun]]
        m = re.match(r"([^\|]+\.(?:png|jpg|gif|webp))\|", stripped, re.IGNORECASE)
        if not m:
            continue
        file_name = m.group(1).strip()

        # 提取显示名：最后的 [[...]] 或 link= 参数
        name = ""
        name_m = re.search(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", stripped)
        if name_m:
            name = (name_m.group(2) or name_m.group(1)).strip()
        else:
            link_m = re.search(r"link=([^|]+)", stripped)
            if link_m:
                name = link_m.group(1).strip()

        if not name or name in seen:
            continue
        seen.add(name)

        items.append({
            "name_en":        name,
            "rarity":         current_rarity,
            "rarity_raw_en":  current_rarity_raw,
            "file_en":        file_name,
            "wiki_url_en":    f"https://cookierun.fandom.com/wiki/{name.replace(' ','_')}",
            "image_url":      "",
        })

    return items

# ── 主流程 ────────────────────────────────────────────────────────────────────
def main():
    print("="*64)
    print("Cookie Run: OvenBreak Wiki 数据抓取脚本 v3")
    print("策略: MediaWiki action=parse → wikitext → 正则解析")
    print("="*64)

    # ══ 1. 获取 wikitext ══════════════════════════════════════════════════════
    print("\n[获取 wikitext]")
    wikitexts = {}
    for label, api, ids in [("en", EN_API, EN_IDS), ("tw", TW_API, TW_IDS)]:
        for cat, pid in ids.items():
            key = f"{label}_{cat}"
            print(f"  {key} (id={pid}) ...", end=" ", flush=True)
            try:
                wikitexts[key] = get_wikitext(api, pid)
                print(f"✓  {len(wikitexts[key])} 字符")
            except Exception as e:
                wikitexts[key] = ""
                print(f"✗  {e}")
            time.sleep(DELAY)

    # 保存原始 wikitext（调试用）
    for key, text in wikitexts.items():
        if text:
            (OUTPUT_DIR / f"_wikitext_{key}.txt").write_text(text, encoding="utf-8")

    # ══ 2. 解析 ══════════════════════════════════════════════════════════════
    print("\n[解析数据]")

    en_cookies   = parse_en_list(wikitexts.get("en_cookies",""), "cookies")
    en_pets      = parse_en_list(wikitexts.get("en_pets",""), "pets")
    en_treasures = parse_en_treasures(wikitexts.get("en_treasures",""))
    tw_cookies   = parse_tw_cookies(wikitexts.get("tw_cookies",""))
    tw_pets      = parse_tw_pets(wikitexts.get("tw_pets",""))
    tw_treasures = parse_tw_treasures(wikitexts.get("tw_treasures",""))

    print(f"  EN 饼干: {len(en_cookies)}, EN 宠物: {len(en_pets)}, EN 宝物: {len(en_treasures)}")
    print(f"  TW 饼干: {len(tw_cookies)}, TW 宠物: {len(tw_pets)}, TW 宝物: {len(tw_treasures)}")

    # ══ 3. 批量获取图片 URL ══════════════════════════════════════════════════
    print("\n[批量获取图片 URL]")
    # 注意：TW wiki 不存储图片，所有图片文件均在 EN wiki 上托管。
    # 因此统一从 EN_API 查询图片 URL，用一个共享的 url_map 填充所有数据集。

    # 收集所有需要查询的文件名（EN 用 file_en，TW 用 file_tw，统一查 EN_API）
    all_files = []
    for items, file_key in [
        (en_cookies,   "file_en"), (en_pets,      "file_en"), (en_treasures, "file_en"),
        (tw_cookies,   "file_tw"), (tw_pets,       "file_tw"), (tw_treasures, "file_tw"),
    ]:
        all_files.extend(i[file_key] for i in items if i.get(file_key))

    unique_files = list(dict.fromkeys(all_files))  # 去重保序
    print(f"  查询 {len(unique_files)} 个唯一文件（统一从 EN wiki）...", end=" ", flush=True)
    url_map = fetch_image_urls(EN_API, unique_files)
    print(f"✓  获得 {len(url_map)} 个图片 URL")

    def fill_images(items, file_key):
        filled = 0
        for item in items:
            fn = item.get(file_key, "")
            if fn and fn in url_map:
                item["image_url"] = url_map[fn]
                filled += 1
        print(f"  填充 {filled}/{len(items)}", end="")

    print("  EN 饼干: ", end=""); fill_images(en_cookies,   "file_en"); print()
    print("  EN 宠物: ", end=""); fill_images(en_pets,      "file_en"); print()
    print("  EN 宝物: ", end=""); fill_images(en_treasures, "file_en"); print()
    print("  TW 饼干: ", end=""); fill_images(tw_cookies,   "file_tw"); print()
    print("  TW 宠物: ", end=""); fill_images(tw_pets,      "file_tw"); print()
    print("  TW 宝物: ", end=""); fill_images(tw_treasures, "file_tw"); print()

    # ══ 4. 保存 ══════════════════════════════════════════════════════════════
    print("\n[保存结果]")
    save(en_cookies,   "cookies_en.json")
    save(en_pets,      "pets_en.json")
    save(en_treasures, "treasures_en.json")
    save(tw_cookies,   "cookies_tw.json")
    save(tw_pets,      "pets_tw.json")
    save(tw_treasures, "treasures_tw.json")

    # ══ 5. 汇总 ══════════════════════════════════════════════════════════════
    print("\n" + "="*64)
    print(f"完成！  输出目录: {OUTPUT_DIR}")
    print(f"  饼干  EN:{len(en_cookies):3d}  TW:{len(tw_cookies):3d}")
    print(f"  宠物  EN:{len(en_pets):3d}  TW:{len(tw_pets):3d}")
    print(f"  宝物  EN:{len(en_treasures):3d}  TW:{len(tw_treasures):3d}")
    print("="*64)

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Cookie Run: OvenBreak Wiki 详情页抓取脚本 v2
策略：抓取渲染后 HTML，通过 data-source 属性精确提取 infobox 字段

字段来源（已验证，Sea Fairy Cookie）：
  data-source="release date"     → 发布日期
  data-source="combi pet"        → 绑定宠物（饼干专属）
  data-source="combi cookie"     → 绑定饼干（宠物专属，推测字段名）
  data-source="tags"             → 技能标签列表
  data-source="gifts"            → 礼物偏好（+50/+15/+0 好感度）
  data-source="trial star candy" → 试炼所需星星糖数量
  data-source="region"           → 试炼区域
  data-source="cookie title"     → 饼干称号
  data-source="KO/JA/ZH/TH"     → 多语言名称
  Internal ID（cookie\d+）       → 推导魔法糖文件名 Candy{num} l.png

运行方式：
  python3 detail_scraper.py                         # 全量
  python3 detail_scraper.py --type cookies          # 只抓饼干
  python3 detail_scraper.py --resume                # 断点续抓
  python3 detail_scraper.py --limit 5              # 调试（每类5条）
  python3 detail_scraper.py --sample "Sea Fairy Cookie"  # 调试单页

输出：scraper/output/detail_{cookies,pets,treasures}.json
"""

import sys, subprocess, json, re, time, argparse
from pathlib import Path

# ── 依赖 ───────────────────────────────────────────────────────────────────────
def _ensure_deps():
    for pkg in ["requests"]:
        try: __import__(pkg)
        except ImportError:
            ret = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", pkg],
                                 capture_output=True)
            if ret.returncode != 0:
                subprocess.run([sys.executable, "-m", "pip", "install",
                                "--quiet", "--break-system-packages", pkg], check=True)

_ensure_deps()
import requests

# ── 配置 ───────────────────────────────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).parent
OUTPUT_DIR  = SCRIPT_DIR / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

S = requests.Session()
S.headers.update({"User-Agent": "CROBCollectionTracker/2.0 (personal research)"})

EN_API  = "https://cookierun.fandom.com/api.php"
DELAY   = 1.0   # 每次请求后等待（秒）

# ── 工具函数 ───────────────────────────────────────────────────────────────────
def clean_html(s: str) -> str:
    """去除 HTML 标签，清理空白和实体。"""
    s = re.sub(r'<br\s*/?>', ' ', s)
    s = re.sub(r'<[^>]+>', '', s)
    s = re.sub(r'&amp;', '&', s)
    s = re.sub(r'&nbsp;', ' ', s)
    s = re.sub(r'&#160;', ' ', s)
    s = re.sub(r'&#\d+;', lambda m: chr(int(m.group()[2:-1])), s)
    s = re.sub(r'&[a-z]+;', '', s)
    return re.sub(r'\s+', ' ', s).strip()


def fetch_rendered_html(page_title: str) -> str:
    """
    通过 MediaWiki parse API 获取渲染后的 HTML。
    比直接抓网页快，且结构一致。
    """
    try:
        r = S.get(EN_API, params={
            "action":    "parse",
            "page":      page_title,
            "prop":      "text",
            "format":    "json",
            "redirects": 1,
        }, timeout=30)
        r.raise_for_status()
        data = r.json()
        if "error" in data:
            return ""
        return data.get("parse", {}).get("text", {}).get("*", "")
    except Exception as e:
        print(f"✗ 网络错误 [{page_title}]: {e}")
        return ""


def fetch_image_url(filename: str) -> str:
    """查询图片直链 URL。"""
    if not filename:
        return ""
    try:
        r = S.get(EN_API, params={
            "action": "query",
            "titles": f"File:{filename}",
            "prop":   "imageinfo",
            "iiprop": "url",
            "format": "json",
        }, timeout=15)
        r.raise_for_status()
        for page in r.json().get("query", {}).get("pages", {}).values():
            for info in page.get("imageinfo", []):
                url = re.sub(r"/revision/latest.*", "", info.get("url", ""))
                if url:
                    return url
    except Exception:
        pass
    return ""


# ── data-source 精确提取 ───────────────────────────────────────────────────────
def extract_field(html: str, source: str) -> str:
    """
    提取 data-source="SOURCE" 对应的值。
    支持两种 HTML 结构：
      <div class="pi-data" data-source="SOURCE"> ... <div class="pi-data-value">VALUE</div>
      <td class="pi-data-value" data-source="SOURCE">VALUE</td>
    """
    # 1. div 结构（大多数字段）
    m = re.search(
        rf'<div[^>]*class="[^"]*pi-data[^"]*"[^>]*data-source="{re.escape(source)}"[^>]*>'
        r'.*?<div[^>]*class="[^"]*pi-data-value[^"]*"[^>]*>(.*?)</div>',
        html, re.DOTALL | re.IGNORECASE
    )
    if m:
        return m.group(1)

    # 2. td 结构（横排 table，如 rarity/cookie title）
    m = re.search(
        rf'<td[^>]*class="[^"]*pi-data-value[^"]*"[^>]*data-source="{re.escape(source)}"[^>]*>'
        r'(.*?)</td>',
        html, re.DOTALL | re.IGNORECASE
    )
    if m:
        return m.group(1)

    return ""


# ── 各字段解析函数 ─────────────────────────────────────────────────────────────
MONTH_MAP = {
    "january":"01","february":"02","march":"03","april":"04",
    "may":"05","june":"06","july":"07","august":"08",
    "september":"09","october":"10","november":"11","december":"12",
    "jan":"01","feb":"02","mar":"03","apr":"04","jun":"06","jul":"07",
    "aug":"08","sep":"09","oct":"10","nov":"11","dec":"12",
}

def normalize_date(raw: str) -> str:
    raw = clean_html(raw).strip()
    if not raw:
        return ""
    # 截取括号前（去掉时区）
    raw = re.split(r'\(', raw)[0].strip()

    if re.match(r'^\d{4}-\d{2}-\d{2}$', raw):
        return raw

    # "August 30, 2017" 或 "30 August 2017"
    m = re.search(r'(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})', raw)
    if m:
        mo = MONTH_MAP.get(m.group(2).lower())
        if mo:
            return f"{m.group(3)}-{mo}-{m.group(1).zfill(2)}"

    m = re.search(r'([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})', raw)
    if m:
        mo = MONTH_MAP.get(m.group(1).lower())
        if mo:
            return f"{m.group(3)}-{mo}-{m.group(2).zfill(2)}"

    m = re.search(r'([A-Za-z]+)\s+(\d{4})', raw)
    if m:
        mo = MONTH_MAP.get(m.group(1).lower())
        if mo:
            return f"{m.group(2)}-{mo}"

    if re.fullmatch(r'\d{4}', raw):
        return raw

    return raw


def parse_release_date(html: str) -> str:
    raw = extract_field(html, "release date")
    return normalize_date(raw)


def parse_combi_pet(html: str) -> dict:
    """
    返回 {"name": "Wave Drop", "wiki": "Wave_Drop", "bonus": "+48,000 points for Sea Crystal Jellies"}
    """
    raw = extract_field(html, "combi pet")
    if not raw:
        return {}
    # wiki 链接
    link_m = re.search(r'href="/wiki/([^"#]+)"[^>]*>(?:.*?)<(?:span|/a)[^>]*>\s*([^<]+)', raw, re.DOTALL)
    # 简单提取：第一个 /wiki/ 链接
    wiki_m  = re.search(r'href="/wiki/([^"#]+)"', raw)
    alt_m   = re.search(r'alt="([^"]+)"', raw)
    name_m  = re.search(r'title="([^"]+)"', raw)

    name = clean_html(alt_m.group(1) if alt_m else (name_m.group(1) if name_m else ""))
    wiki = wiki_m.group(1) if wiki_m else ""

    # 加成描述：去掉图片后的纯文字
    bonus_text = clean_html(re.sub(r'<(?:span|a)[^>]*>.*?</(?:span|a)>', '', raw, flags=re.DOTALL))
    bonus_text = re.sub(r'^' + re.escape(name), '', bonus_text).strip().lstrip('+').strip()

    return {"name": name, "wiki": wiki, "bonus": bonus_text}


def parse_combi_cookie(html: str) -> dict:
    """宠物→饼干（字段名推测为 'combi cookie'）。"""
    raw = extract_field(html, "combi cookie")
    if not raw:
        return {}
    wiki_m = re.search(r'href="/wiki/([^"#]+)"', raw)
    alt_m  = re.search(r'alt="([^"]+)"', raw)
    name_m = re.search(r'title="([^"]+)"', raw)
    name   = clean_html(alt_m.group(1) if alt_m else (name_m.group(1) if name_m else ""))
    wiki   = wiki_m.group(1) if wiki_m else ""
    bonus_text = clean_html(re.sub(r'<(?:span|a)[^>]*>.*?</(?:span|a)>', '', raw, flags=re.DOTALL))
    bonus_text = re.sub(r'^' + re.escape(name), '', bonus_text).strip()
    return {"name": name, "wiki": wiki, "bonus": bonus_text}


def parse_tags(html: str) -> list:
    """提取技能标签列表，如 ["Flight","Speed","Jellies"]。"""
    raw = extract_field(html, "tags")
    if not raw:
        return []
    # 从 Category 链接提取标签名
    tags = re.findall(r'href="/wiki/Category:([^"]+)"', raw)
    # 去掉通用分类（只保留技能相关标签）
    skip = {"Cookie_Rarities", "Character_Pronouns", "She/Her_Characters", "He/Him_Characters"}
    return [t.replace("_", " ") for t in tags if t not in skip]


def parse_gifts(html: str) -> dict:
    """
    提取礼物偏好，返回：
    {"50": ["Royal Golden Dough"], "15": ["Little Star", ...], "0": ["Mystic Bell", ...]}
    """
    raw = extract_field(html, "gifts")
    if not raw:
        return {}

    result = {}
    # 按 "+N Affection Points" 分段
    segments = re.split(r'\+(\d+)\s*Affection\s*Points:?', raw)
    # segments: [before, N1, block1, N2, block2, ...]
    for i in range(1, len(segments) - 1, 2):
        pts   = segments[i]
        block = segments[i + 1] if i + 1 < len(segments) else ""
        # 提取物品名：用 alt 属性（图片名），过滤图标类
        items = re.findall(r'alt="([^"]+)"', block)
        items = [
            re.sub(r'&#39;', "'", x)
            for x in items
            if not any(k in x for k in ("Icon", "Currency", "Star Candy",
                                         "Affection", "Rarity", "Legendary",
                                         "Epic", "Rare", "Common", "Special"))
        ]
        if items:
            result[pts] = items

    return result


def parse_trial_star_candy(html: str) -> int:
    """提取试炼所需星星糖数量，返回整数，无则返回 0。"""
    raw = extract_field(html, "trial star candy")
    if not raw:
        return 0
    # 优先从 crobIcon span 取数字
    m = re.search(r'class="crobIcon"[^>]*>([\d,]+)', raw)
    if m:
        return int(m.group(1).replace(",", ""))
    # 回退：取第一个纯数字
    m = re.search(r'(\d[\d,]*)', clean_html(raw))
    return int(m.group(1).replace(",", "")) if m else 0


def parse_region(html: str) -> str:
    return clean_html(extract_field(html, "region"))


def parse_cookie_title(html: str) -> str:
    return clean_html(extract_field(html, "cookie title"))


def parse_lang_names(html: str) -> dict:
    """提取多语言名称 {ko, ja, zh, th}。"""
    result = {}
    for code in ("KO", "JA", "ZH", "TH"):
        v = clean_html(extract_field(html, code))
        if v:
            result[code.lower()] = v
    return result


def parse_internal_id(html: str) -> str:
    """
    提取内部 ID（cookie0065 / pet0065 格式）。
    wiki HTML 中以纯文本出现：>cookie0065<
    """
    m = re.search(r'>((?:cookie|pet|treasure)\d+)<', html)
    return m.group(1) if m else ""


def derive_magic_candy(internal_id: str) -> str:
    """
    根据 Internal ID 推导魔法糖文件名。
    cookie0065 → Candy0065 l.png
    只有 cookie 类有魔法糖。
    """
    if not internal_id or not internal_id.startswith("cookie"):
        return ""
    num = internal_id.replace("cookie", "")
    return f"Candy{num} l.png"


def parse_highlight_image(html: str) -> str:
    """提取 Highlight 立绘的图片文件名（data-image-name）。"""
    # Highlight tab 的图片
    m = re.search(
        r'title="Highlight".*?data-image-name="([^"]+)"',
        html, re.DOTALL
    )
    if m:
        return m.group(1)
    # 反向找
    m = re.search(
        r'data-image-name="(Img_?cookie\d+[^"]*)"',
        html, re.IGNORECASE
    )
    return m.group(1) if m else ""


# ── 主处理函数 ─────────────────────────────────────────────────────────────────
def process_item(item: dict, category: str) -> dict:
    """抓取并解析单个条目的详情页，返回新字段字典。"""
    wiki_url = item.get("wiki_url_en", "")
    name_en  = item.get("name_en", "")

    if wiki_url and "/wiki/" in wiki_url:
        page_title = wiki_url.split("/wiki/")[-1].replace("_", " ")
    elif name_en:
        page_title = name_en
    else:
        return {}

    html = fetch_rendered_html(page_title)
    if not html:
        return {}

    detail = {}

    # ── 通用字段 ──
    release = parse_release_date(html)
    if release:
        detail["release_date"] = release

    detail["tags"]         = parse_tags(html)
    detail["trial_candy"]  = parse_trial_star_candy(html)
    detail["trial_region"] = parse_region(html)
    detail["lang"]         = parse_lang_names(html)

    # ── Internal ID & Magic Candy ──
    internal_id = parse_internal_id(html)
    if internal_id:
        detail["internal_id"] = internal_id

    # ── 饼干专属 ──
    if category == "cookies":
        detail["title"]      = parse_cookie_title(html)
        detail["combi_pet"]  = parse_combi_pet(html)
        detail["gifts"]      = parse_gifts(html)

        candy_file = derive_magic_candy(internal_id)
        detail["magic_candy_file"] = candy_file
        # 图片 URL 通过固定 CDN 规则构造，无需额外请求
        # 实际 URL 需要通过 imageinfo API 获取（可选）

    # ── 宠物专属 ──
    elif category == "pets":
        detail["combi_cookie"] = parse_combi_cookie(html)
        detail["gifts"]        = parse_gifts(html)

    return detail


# ── 主流程 ─────────────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser(description="CROB wiki 详情页抓取 v2")
    ap.add_argument("--type",   choices=["cookies","pets","treasures","all"], default="all")
    ap.add_argument("--resume", action="store_true", help="断点续抓")
    ap.add_argument("--limit",  type=int, default=0,  help="每类最多抓取条目数（0=全部）")
    ap.add_argument("--sample", type=str, default="",
                    help="调试：打印指定页面所有提取结果，例 --sample 'Sea Fairy Cookie'")
    ap.add_argument("--dump-sources", action="store_true",
                    help="配合 --sample：列出页面中所有 data-source 属性及其原始值")
    ap.add_argument("--dump-html", action="store_true",
                    help="配合 --sample：将渲染后 HTML 保存到 output/_debug_PAGE.html")
    args = ap.parse_args()

    # ── 调试模式 ──
    if args.sample:
        page_label = args.sample.replace(" ", "_")
        print(f"\n[调试] 获取: {args.sample}")
        html = fetch_rendered_html(args.sample)
        if not html:
            print("无法获取页面")
            return

        # 保存原始 HTML 供人工检查
        if args.dump_html:
            debug_path = OUTPUT_DIR / f"_debug_{page_label}.html"
            debug_path.write_text(html, encoding="utf-8")
            print(f"HTML 已保存: {debug_path}")

        # 列出页面中所有 data-source 属性及其提取值
        if args.dump_sources:
            print(f"\n{'='*60}")
            print("页面中所有 data-source 字段：")
            print(f"{'='*60}")
            # div 结构
            for m in re.finditer(
                r'<div[^>]*class="[^"]*pi-data[^"]*"[^>]*data-source="([^"]+)"[^>]*>'
                r'.*?<div[^>]*class="[^"]*pi-data-value[^"]*"[^>]*>(.*?)</div>',
                html, re.DOTALL | re.IGNORECASE
            ):
                src = m.group(1)
                val = clean_html(m.group(2))[:120]
                print(f"  [div] {src:<25s} = {val!r}")
            # th/td 结构（横排 table）
            th_vals = {}
            for m in re.finditer(
                r'<th[^>]*data-source="([^"]+)"[^>]*>(.*?)</th>', html, re.DOTALL
            ):
                th_vals[m.group(1)] = clean_html(m.group(2))
            for m in re.finditer(
                r'<td[^>]*data-source="([^"]+)"[^>]*>(.*?)</td>', html, re.DOTALL
            ):
                src = m.group(1)
                # rarity td 包含图片，取 alt
                alt = re.search(r'alt="([^"]+)"', m.group(2))
                val = alt.group(1) if alt else clean_html(m.group(2))[:120]
                label = th_vals.get(src, src)
                print(f"  [td]  {src:<25s} = {val!r}  (label={label!r})")

        # 提取结果汇总
        print(f"\n{'='*60}")
        print("提取结果：")
        print(f"{'='*60}")
        print(f"  release_date   = {parse_release_date(html)!r}")
        print(f"  cookie_title   = {parse_cookie_title(html)!r}")
        print(f"  tags           = {parse_tags(html)}")
        print(f"  combi_pet      = {parse_combi_pet(html)}")
        print(f"  combi_cookie   = {parse_combi_cookie(html)}")
        print(f"  gifts          = {json.dumps(parse_gifts(html), ensure_ascii=False)}")
        print(f"  trial_candy    = {parse_trial_star_candy(html)}")
        print(f"  trial_region   = {parse_region(html)!r}")
        print(f"  lang           = {parse_lang_names(html)}")
        internal_id = parse_internal_id(html)
        print(f"  internal_id    = {internal_id!r}")
        print(f"  magic_candy    = {derive_magic_candy(internal_id)!r}")

        if not args.dump_sources and not args.dump_html:
            print(f"\n提示：加 --dump-sources 查看页面所有 data-source 字段")
            print(f"      加 --dump-html   将 HTML 保存到文件供人工检查")
        return

    # ── 正常抓取 ──
    type_map = {
        "all":       ["cookies", "pets", "treasures"],
        "cookies":   ["cookies"],
        "pets":      ["pets"],
        "treasures": ["treasures"],
    }

    print("=" * 64)
    print("Cookie Run: OvenBreak Wiki 详情页抓取 v2")
    print("=" * 64)

    for category in type_map[args.type]:
        input_file  = OUTPUT_DIR / f"{category}_merged.json"
        output_file = OUTPUT_DIR / f"detail_{category}.json"

        if not input_file.exists():
            print(f"\n[{category}] ✗ 找不到 {input_file.name}，跳过")
            continue

        items = json.load(open(input_file, encoding="utf-8"))

        # 断点续抓
        done_map = {}
        if args.resume and output_file.exists():
            try:
                prev = json.load(open(output_file, encoding="utf-8"))
                done_map = {r["name_en"]: r for r in prev}
                print(f"\n[{category}] 已完成 {len(done_map)} 条，继续...")
            except Exception:
                pass

        if not done_map:
            print(f"\n[{category}] 共 {len(items)} 条，开始抓取...")

        to_process = items[:args.limit] if args.limit else items
        results    = []
        skipped    = 0

        for i, item in enumerate(to_process, 1):
            name_en = item.get("name_en", "")

            if args.resume and name_en in done_map:
                results.append(done_map[name_en])
                skipped += 1
                continue

            print(f"  [{i:3d}/{len(to_process)}] {name_en:<42s}", end="", flush=True)

            detail = process_item(item, category)

            # 合并：用详情页数据覆盖/追加
            merged = dict(item)

            if detail.get("release_date"):
                merged["release_date"] = detail["release_date"]
            elif "release_date" not in merged:
                merged["release_date"] = ""

            merged["tags"]         = detail.get("tags", [])
            merged["trial_candy"]  = detail.get("trial_candy", 0)
            merged["trial_region"] = detail.get("trial_region", "")
            merged["lang"]         = detail.get("lang", {})
            merged["internal_id"]  = detail.get("internal_id", "")

            if category == "cookies":
                merged["title"]            = detail.get("title", "")
                merged["combi_pet"]        = detail.get("combi_pet", {})
                merged["gifts"]            = detail.get("gifts", {})
                merged["magic_candy_file"] = detail.get("magic_candy_file", "")

            elif category == "pets":
                merged["combi_cookie"] = detail.get("combi_cookie", {})
                merged["gifts"]        = detail.get("gifts", {})

            results.append(merged)

            # 摘要输出
            tags = []
            if detail.get("release_date"):                    tags.append(f"📅{detail['release_date']}")
            if detail.get("combi_pet", {}).get("name"):       tags.append(f"🐾{detail['combi_pet']['name']}")
            if detail.get("combi_cookie", {}).get("name"):    tags.append(f"🍪{detail['combi_cookie']['name']}")
            if detail.get("magic_candy_file"):                tags.append("✦糖")
            if detail.get("trial_candy"):                     tags.append(f"⭐{detail['trial_candy']}")
            if detail.get("tags"):                            tags.append(f"🏷{len(detail['tags'])}tags")
            print("✓  " + ("  ".join(tags) if tags else "(无新字段)"))

            # 每 10 条自动保存
            if i % 10 == 0:
                with open(output_file, "w", encoding="utf-8") as f:
                    json.dump(results, f, ensure_ascii=False, indent=2)
                print(f"    💾 进度保存 {i}/{len(to_process)}")

            time.sleep(DELAY)

        # 最终保存
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)

        # 统计
        n  = len(results)
        nd = sum(1 for r in results if r.get("release_date"))
        nt = sum(1 for r in results if r.get("tags"))
        print(f"\n  ✅ {output_file.name}  {n} 条（跳过 {skipped}）")
        print(f"     发布日期: {nd}/{n}   有标签: {nt}/{n}")
        if category == "cookies":
            np_ = sum(1 for r in results if r.get("combi_pet", {}).get("name"))
            nc  = sum(1 for r in results if r.get("magic_candy_file"))
            ng  = sum(1 for r in results if r.get("gifts"))
            print(f"     绑定宠物: {np_}/{n}   魔法糖: {nc}/{n}   礼物: {ng}/{n}")
        elif category == "pets":
            nc = sum(1 for r in results if r.get("combi_cookie", {}).get("name"))
            ng = sum(1 for r in results if r.get("gifts"))
            print(f"     绑定饼干: {nc}/{n}   礼物: {ng}/{n}")

    print("\n" + "=" * 64)
    print("完成！输出: scraper/output/detail_*.json")
    print("=" * 64)


if __name__ == "__main__":
    main()

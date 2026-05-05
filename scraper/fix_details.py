#!/usr/bin/env python3
"""
CROB 数据修复脚本
修复 detail_scraper 抓取结果中的已知问题：

  饼干：
    1. wiki_url_en 缺失 → 从 name_en / file 字段重建
    2. name_en 为空（10条）→ 从 file 字段去掉 .png 推断
    3. release_date 残留"年月日"格式 → 转换为 YYYY-MM-DD
    4. magic_candy_file：internal_id 已有但 magic_candy_file 为空 → 补推

  宠物：
    5. wiki_url_en 缺失 → 从 name_en 重建
    6. internal_id 为空 → 待确认宠物 ID 格式（暂跳过）

  宝物：
    7. wiki_url_en 缺失 → 从 name_en 重建
    8. combi_bonus（绑定饼干组合）→ 从 data-source="combi bonus" 提取
    9. lang 名称 → 从 data-source="KO/JA/ZH/TH" 提取
       + 从正文 "NAME (Korean: X, rom)" 模式提取 KO 名

运行：python3 fix_details.py
"""

import json, re, sys, subprocess
from pathlib import Path
from collections import defaultdict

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

OUTPUT_DIR = Path(__file__).parent / "output"
EN_API = "https://cookierun.fandom.com/api.php"
S = requests.Session()
S.headers.update({"User-Agent": "CROBCollectionTracker/2.0"})

import time
DELAY = 0.8

# ── 工具 ──────────────────────────────────────────────────────────────────────
def clean_html(s):
    s = re.sub(r'<br\s*/?>', ' ', s)
    s = re.sub(r'<[^>]+>', '', s)
    for a, b in [('&amp;','&'),('&nbsp;',' '),('&#39;',"'"),('&#160;',' ')]:
        s = s.replace(a, b)
    s = re.sub(r'&#(\d+);', lambda m: chr(int(m.group(1))), s)
    return re.sub(r'\s+', ' ', s).strip()


def name_to_wiki_url(name_en):
    """name_en → wiki URL（空格转下划线）"""
    if not name_en:
        return ""
    slug = name_en.strip().replace(" ", "_")
    return f"https://cookierun.fandom.com/wiki/{slug}"


def file_to_name(file_field):
    """'Red Velvet Cookie.png' → 'Red Velvet Cookie'"""
    return re.sub(r'\.(?:png|jpg|gif|webp)$', '', file_field, flags=re.IGNORECASE).replace("_", " ").strip()


MONTH_MAP = {
    "january":"01","february":"02","march":"03","april":"04",
    "may":"05","june":"06","july":"07","august":"08",
    "september":"09","october":"10","november":"11","december":"12",
}

def convert_cn_date(s):
    """'2018年6月11日' → '2018-06-11'"""
    m = re.match(r'(\d{4})年(\d{1,2})月(\d{1,2})日', str(s).strip())
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    return s


def derive_magic_candy(internal_id):
    if internal_id and internal_id.startswith("cookie"):
        num = internal_id.replace("cookie", "")
        return f"Candy{num} l.png"
    return ""


# ── 宝物专用：抓取渲染 HTML ──────────────────────────────────────────────────
def fetch_html(page_title):
    try:
        r = S.get(EN_API, params={
            "action": "parse", "page": page_title,
            "prop": "text", "format": "json", "redirects": 1,
        }, timeout=30)
        r.raise_for_status()
        data = r.json()
        if "error" in data:
            return ""
        return data.get("parse", {}).get("text", {}).get("*", "")
    except Exception as e:
        print(f"    ✗ 网络错误: {e}")
        return ""


def extract_field(html, source):
    m = re.search(
        rf'<div[^>]*class="[^"]*pi-data[^"]*"[^>]*data-source="{re.escape(source)}"[^>]*>'
        r'.*?<div[^>]*class="[^"]*pi-data-value[^"]*"[^>]*>(.*?)</div>',
        html, re.DOTALL | re.IGNORECASE)
    if m: return m.group(1)
    m = re.search(
        rf'<td[^>]*class="[^"]*pi-data-value[^"]*"[^>]*data-source="{re.escape(source)}"[^>]*>(.*?)</td>',
        html, re.DOTALL | re.IGNORECASE)
    return m.group(1) if m else ""


def parse_combi_bonus(html):
    """
    提取 data-source="combi bonus"：绑定的饼干列表 + 加成描述。
    返回 {"cookies": ["Vagabond Cookie", "White Ghost Cookie"], "bonus": "+158,000 pts for..."}
    """
    raw = extract_field(html, "combi bonus")
    if not raw:
        return {}
    # 所有唯一的 Cookie 名（从 alt 属性或 title 属性）
    alt_names = re.findall(r'alt="([^"]+Cookie[^"]*)"', raw)
    title_names = re.findall(r'title="([^"]+Cookie[^"]*)"', raw)
    cookie_names = list(dict.fromkeys(alt_names or title_names))  # 去重保序

    # 加成描述：纯文本（去掉图片后）
    text = clean_html(re.sub(r'<(?:span|figure)[^>]*>.*?</(?:span|figure)>', '', raw, flags=re.DOTALL))
    # 去掉饼干名前缀
    bonus = text
    for name in cookie_names:
        bonus = bonus.replace(name, "").strip()
    bonus = re.sub(r'^\W+', '', bonus).strip()

    return {"cookies": cookie_names, "bonus": bonus}


def parse_lang_from_infobox(html):
    """从 infobox data-source="KO/JA/ZH/TH" 提取多语言名称。"""
    result = {}
    for code in ("KO", "JA", "ZH", "TH"):
        raw = extract_field(html, code)
        if raw:
            val = clean_html(raw)
            # 移除括号内罗马音：保留主名称（括号前）
            val = re.split(r'\s*[,(（]', val)[0].strip()
            if val:
                result[code.lower()] = val
    return result


def parse_lang_from_body(html, item_name):
    """
    从正文提取语言名：
    "ITEM_NAME (Korean: X, rom; Japanese: Y, rom; ...)"
    """
    # 找到正文（aside 之后）
    aside_end = html.find('</aside>')
    body = html[aside_end:aside_end + 6000] if aside_end >= 0 else html[:6000]
    body_text = clean_html(body)

    result = {}
    # 找括号内含语言标注的段落
    # 模式：ITEM_NAME (Korean: X[, rom][; Japanese: Y...])
    paren_m = re.search(re.escape(item_name) + r'\s*\(([^)]{5,300})\)', body_text)
    if not paren_m:
        # 宽松：直接找含 Korean:/Japanese: 的括号
        paren_m = re.search(r'\(([^)]{5,300}(?:Korean|Japanese|Chinese|Thai)[^)]{0,200})\)', body_text)

    if paren_m:
        inside = paren_m.group(1)
        for lang, code in [('Korean','ko'), ('Japanese','ja'), ('Chinese','zh'), ('Thai','th')]:
            m = re.search(rf'{lang}:\s*([^,;)（]+)', inside)
            if m:
                val = m.group(1).strip()
                if val:
                    result[code] = val

    return result


# ── 修复函数 ──────────────────────────────────────────────────────────────────
def fix_cookies(data):
    fixed = total = 0
    for r in data:
        total += 1
        changed = False

        # 1. wiki_url_en 缺失
        if not r.get("wiki_url_en"):
            name = r.get("name_en", "")
            if name:
                r["wiki_url_en"] = name_to_wiki_url(name)
                changed = True

        # 2. name_en 为空 → 从 file 推断
        if not r.get("name_en") and r.get("file"):
            guessed = file_to_name(r["file"])
            if guessed:
                r["name_en"] = guessed
                r["wiki_url_en"] = name_to_wiki_url(guessed)
                changed = True

        # 3. 日期格式 年月日 → YYYY-MM-DD
        d = r.get("release_date", "")
        if re.search(r'[年月日]', d):
            r["release_date"] = convert_cn_date(d)
            changed = True

        # 4. magic_candy_file 为空但 internal_id 有值
        if not r.get("magic_candy_file") and r.get("internal_id"):
            candy = derive_magic_candy(r["internal_id"])
            if candy:
                r["magic_candy_file"] = candy
                changed = True

        if changed:
            fixed += 1

    print(f"  饼干：修复 {fixed}/{total} 条")
    return data


def fix_pets(data):
    fixed = total = 0
    for r in data:
        total += 1
        changed = False

        # 5. wiki_url_en 缺失
        if not r.get("wiki_url_en") and r.get("name_en"):
            r["wiki_url_en"] = name_to_wiki_url(r["name_en"])
            changed = True

        # 日期格式
        d = r.get("release_date", "")
        if re.search(r'[年月日]', d):
            r["release_date"] = convert_cn_date(d)
            changed = True

        if changed:
            fixed += 1

    print(f"  宠物：修复 {fixed}/{total} 条")
    return data


def fix_treasures(data):
    """
    宝物需要联网补充 combi_bonus 和 lang。
    先修复离线字段，再批量获取缺失的在线数据。
    """
    # 离线修复
    for r in data:
        if not r.get("wiki_url_en") and r.get("name_en"):
            r["wiki_url_en"] = name_to_wiki_url(r["name_en"])
        d = r.get("release_date", "")
        if re.search(r'[年月日]', d):
            r["release_date"] = convert_cn_date(d)

    # 需要联网补充的条目
    need_fetch = [r for r in data if not r.get("combi_bonus") or not r.get("lang")]
    print(f"  宝物：需要联网补充 {len(need_fetch)}/{len(data)} 条（combi_bonus 或 lang 缺失）")

    fixed = 0
    for i, r in enumerate(need_fetch, 1):
        name_en = r.get("name_en", "")
        if not name_en:
            continue

        print(f"    [{i:3d}/{len(need_fetch)}] {name_en:<40s}", end="", flush=True)

        html = fetch_html(name_en)
        if not html:
            print("✗")
            continue

        changed = False
        tags = []

        # combi_bonus
        if not r.get("combi_bonus"):
            cb = parse_combi_bonus(html)
            if cb:
                r["combi_bonus"] = cb
                tags.append(f"🍪{','.join(cb['cookies'][:2])}")
                changed = True

        # lang：先从 infobox，再从正文
        if not r.get("lang"):
            lang = parse_lang_from_infobox(html)
            if not lang:
                lang = parse_lang_from_body(html, name_en)
            if lang:
                r["lang"] = lang
                tags.append(f"🌐{list(lang.keys())}")
                changed = True

        print("✓  " + ("  ".join(tags) if tags else "(无新数据)"))
        if changed:
            fixed += 1

        time.sleep(DELAY)

    print(f"  宝物：联网补充 {fixed} 条")
    return data


# ── 统计 ──────────────────────────────────────────────────────────────────────
def print_stats(data, category):
    n = len(data)
    fields = {
        "cookies":    ["wiki_url_en", "name_en", "release_date", "internal_id",
                       "head_file", "head_url", "magic_candy_file", "magic_candy_url",
                       "combi_pet", "tags", "gifts", "trial_candy"],
        "pets":       ["wiki_url_en", "name_en", "release_date", "combi_cookie", "tags"],
        "treasures":  ["wiki_url_en", "name_en", "release_date", "combi_bonus", "lang", "tags"],
    }[category]

    print(f"\n  [{category}] 修复后统计（总数 {n}）：")
    for f in fields:
        if f == "combi_pet":
            filled = sum(1 for r in data if isinstance(r.get(f), dict) and r[f].get("name"))
        elif f == "combi_cookie":
            filled = sum(1 for r in data if isinstance(r.get(f), dict) and r[f].get("name"))
        elif f == "combi_bonus":
            filled = sum(1 for r in data if isinstance(r.get(f), dict) and r[f].get("cookies"))
        elif f in ("tags", "gifts", "lang"):
            filled = sum(1 for r in data if r.get(f))
        else:
            filled = sum(1 for r in data if r.get(f))
        pct = filled / n * 100
        bar = "█" * int(pct / 5) + "░" * (20 - int(pct / 5))
        print(f"    {f:<22s} {filled:>4}/{n}  {pct:5.1f}%  {bar}")


# ── 主流程 ────────────────────────────────────────────────────────────────────
def main():
    import argparse
    ap = argparse.ArgumentParser(description="CROB 数据修复")
    ap.add_argument("--type", choices=["cookies","pets","treasures","all"], default="all")
    ap.add_argument("--no-network", action="store_true",
                    help="跳过需要联网的步骤（宝物 combi_bonus/lang + 图片 URL 补充）")
    ap.add_argument("--images-only", action="store_true",
                    help="只补充饼干图片 URL（head/candy），跳过其他修复步骤")
    args = ap.parse_args()

    print("=" * 64)
    print("CROB 数据修复脚本")
    print("=" * 64)

    type_map = {
        "all":       ["cookies", "pets", "treasures"],
        "cookies":   ["cookies"],
        "pets":      ["pets"],
        "treasures": ["treasures"],
    }

    for category in type_map[args.type]:
        path = OUTPUT_DIR / f"detail_{category}.json"
        if not path.exists():
            print(f"\n[{category}] ✗ 找不到 {path.name}")
            continue

        print(f"\n[{category}]")
        data = json.load(open(path, encoding="utf-8"))

        if category == "cookies":
            if args.images_only:
                print("  [仅图片模式]")
                data = fix_cookie_images(data)
            else:
                data = fix_cookies(data)
                if not args.no_network:
                    data = fix_cookie_images(data)
                else:
                    print("  跳过图片 URL 获取（--no-network）")
        elif category == "pets":
            data = fix_pets(data)
        elif category == "treasures":
            if args.no_network:
                # 只做离线修复
                for r in data:
                    if not r.get("wiki_url_en") and r.get("name_en"):
                        r["wiki_url_en"] = name_to_wiki_url(r["name_en"])
                    d = r.get("release_date", "")
                    if re.search(r'[年月日]', d):
                        r["release_date"] = convert_cn_date(d)
                print(f"  宝物：离线修复完成（跳过联网步骤）")
            else:
                data = fix_treasures(data)

        # 保存
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"  已保存: {path.name}")

        print_stats(data, category)

    print("\n" + "=" * 64)
    print("修复完成！")
    print("=" * 64)


# ── 批量获取图片 URL（imageinfo API）────────────────────────────────────────
def fetch_image_urls_batch(filenames, batch=40):
    """批量通过 imageinfo API 获取文件 URL，返回 {filename: url} 字典。"""
    result = {}
    unique = list(dict.fromkeys(f for f in filenames if f))
    total_batches = (len(unique) + batch - 1) // batch
    for i in range(0, len(unique), batch):
        chunk = unique[i:i+batch]
        titles = "|".join(f"File:{f}" for f in chunk)
        batch_num = i // batch + 1
        print(f"    批次 {batch_num}/{total_batches}（{len(chunk)} 个文件）...", end=" ", flush=True)
        try:
            r = S.get(EN_API, params={
                "action": "query", "titles": titles,
                "prop": "imageinfo", "iiprop": "url", "format": "json",
            }, timeout=20)
            r.raise_for_status()
            got = 0
            for page in r.json().get("query", {}).get("pages", {}).values():
                fname = page.get("title", "").replace("File:", "")
                for info in page.get("imageinfo", []):
                    url = re.sub(r"/revision/latest.*", "", info.get("url", ""))
                    if url:
                        result[fname] = url
                        got += 1
            print(f"✓ {got}")
        except Exception as e:
            print(f"✗ {e}")
        time.sleep(0.5)
    return result


def fix_cookie_images(data):
    """
    为饼干补充：
      head_file / head_url  — Cookie{num} head.png
      magic_candy_file      — Candy{num} l.png（已在 fix_cookies 推导，此处补 URL）
      magic_candy_url
    """
    n = len(data)

    # 1. 先为所有有 internal_id 的条目写入文件名
    for r in data:
        iid = r.get("internal_id", "")
        if not iid:
            r.setdefault("head_file", "")
            r.setdefault("head_url", "")
            r.setdefault("magic_candy_url", "")
            continue
        num = iid.replace("cookie", "")
        r["head_file"]        = f"Cookie{num} head.png"
        r["magic_candy_file"] = f"Candy{num} l.png"

    # 2. 收集需要查询 URL 的文件
    files_needed = []
    for r in data:
        hf = r.get("head_file", "")
        cf = r.get("magic_candy_file", "")
        if hf and not r.get("head_url"):
            files_needed.append(hf)
        if cf and not r.get("magic_candy_url"):
            files_needed.append(cf)

    unique_files = list(dict.fromkeys(files_needed))
    print(f"  需要查询 {len(unique_files)} 个文件 URL（head + candy）...")

    url_map = fetch_image_urls_batch(unique_files)
    print(f"  共获得 {len(url_map)} 个 URL")

    # 3. 填充
    filled_head = filled_candy = 0
    for r in data:
        hf = r.get("head_file", "")
        cf = r.get("magic_candy_file", "")

        if hf and hf in url_map:
            r["head_url"] = url_map[hf]
            filled_head += 1
        else:
            r.setdefault("head_url", "")

        if cf and cf in url_map:
            r["magic_candy_url"] = url_map[cf]
            filled_candy += 1
        else:
            r.setdefault("magic_candy_url", "")

    print(f"  head_url 填充:        {filled_head}/{n}  ({filled_head/n*100:.0f}%)")
    print(f"  magic_candy_url 填充: {filled_candy}/{n}  ({filled_candy/n*100:.0f}%)")
    return data


if __name__ == "__main__":
    main()

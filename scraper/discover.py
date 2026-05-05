#!/usr/bin/env python3
"""
探查 wiki 正确的页面标题和分类名称
运行: python3 discover.py
"""
import requests, json

HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
S = requests.Session()
S.headers.update(HEADERS)

EN_API = "https://cookierun.fandom.com/api.php"
TW_API = "https://cookierunseries.fandom.com/zh-tw/api.php"

def api(base, **params):
    params.setdefault("format", "json")
    params.setdefault("action", "query")
    r = S.get(base, params=params, timeout=15)
    r.raise_for_status()
    return r.json()

# ── 1. 搜索英文 wiki 上关于 Cookie 的主要页面 ────────────────────────────────
print("=" * 60)
print("英文 wiki：搜索 Cookie/Pet/Treasure 列表页")
print("=" * 60)
for kw in ["Cookies OvenBreak", "Pets OvenBreak", "Treasures OvenBreak",
           "List of Cookies", "Cookie Run OvenBreak"]:
    data = api(EN_API, action="query", list="search", srsearch=kw,
               srnamespace=0, srlimit=5)
    results = data.get("query", {}).get("search", [])
    print(f"\n  搜索 '{kw}':")
    for r in results:
        print(f"    - [{r['pageid']}] {r['title']}")

# ── 2. 列出英文 wiki 所有顶层分类 ────────────────────────────────────────────
print("\n" + "=" * 60)
print("英文 wiki：Cookie Run OvenBreak 相关分类")
print("=" * 60)
data = api(EN_API, list="categorymembers",
           cmtitle="Category:Cookie Run: OvenBreak",
           cmtype="subcat", cmlimit=30)
cats = data.get("query", {}).get("categorymembers", [])
for c in cats:
    print(f"  {c['title']}")

# ── 3. 通过 AllCategories 找 Cookie/Pet 相关分类 ─────────────────────────────
print("\n" + "=" * 60)
print("英文 wiki：含 'Cookie' 的分类（前20）")
print("=" * 60)
data = api(EN_API, list="allcategories", acprefix="Cookie", aclimit=20)
for c in data.get("query", {}).get("allcategories", []):
    print(f"  Category:{c['*']}")

print("\n" + "=" * 60)
print("英文 wiki：含 'OvenBreak' 的分类（前20）")
print("=" * 60)
data = api(EN_API, list="allcategories", acprefix="OvenBreak", aclimit=20)
for c in data.get("query", {}).get("allcategories", []):
    print(f"  Category:{c['*']}")

# ── 4. 探查繁体 wiki 的分类结构 ──────────────────────────────────────────────
print("\n" + "=" * 60)
print("繁体中文 wiki：顶层分类")
print("=" * 60)
data = api(TW_API, list="categorymembers",
           cmtitle="分類:跑跑薑餅人：烤箱大逃亡",
           cmtype="subcat", cmlimit=30)
cats = data.get("query", {}).get("categorymembers", [])
if cats:
    for c in cats:
        print(f"  {c['title']}")
else:
    print("  (未找到，尝试其他分类名...)")
    # 搜索
    data2 = api(TW_API, action="query", list="search",
                srsearch="跑跑薑餅人 烤箱大逃亡 餅乾", srnamespace=14, srlimit=10)
    for r in data2.get("query", {}).get("search", []):
        print(f"  - {r['title']}")

print("\n" + "=" * 60)
print("繁体 wiki：含 '餅乾' 的分类")
print("=" * 60)
data = api(TW_API, list="allcategories", acprefix="跑跑", aclimit=30)
for c in data.get("query", {}).get("allcategories", []):
    print(f"  分類:{c['*']}")

print("\n" + "=" * 60)
print("繁体 wiki：搜索分类名")
print("=" * 60)
for kw in ["烤箱大逃亡的餅乾", "烤箱大逃亡的寵物", "烤箱大逃亡的寶物"]:
    data = api(TW_API, action="query", list="search",
               srsearch=kw, srnamespace=14, srlimit=5)
    results = data.get("query", {}).get("search", [])
    print(f"\n  搜索分类 '{kw}':")
    for r in results:
        print(f"    - {r['title']}")

print("\n完成")

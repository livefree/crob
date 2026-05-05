#!/usr/bin/env python3
"""
用 MediaWiki API 和 Fandom /api/v1 探查数据结构
运行: python3 api_explore.py
"""
import requests, json, re, sys

HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
S = requests.Session()
S.headers.update(HEADERS)

EN_API  = "https://cookierun.fandom.com/api.php"
TW_API  = "https://cookierunseries.fandom.com/zh-tw/api.php"
EN_BASE = "https://cookierun.fandom.com"
TW_BASE = "https://cookierunseries.fandom.com/zh-tw"

# 已知 article ID（从保存的 HTML 中提取）
EN_IDS = {"cookies": 51117, "pets": 51512, "treasures": 51910}
TW_IDS = {"cookies": 447,   "pets": 6369,  "treasures": 531}

def get(url, **params):
    params.setdefault("format", "json")
    r = S.get(url, params=params, timeout=20)
    r.raise_for_status()
    return r.json()

def section(title): print(f"\n{'='*60}\n{title}\n{'='*60}")

# ── 1. MediaWiki: 获取页面 wikitext ─────────────────────────────────────────
section("1. MediaWiki API: 获取英文饼干页面 wikitext（前2000字符）")
try:
    data = get(EN_API, action="parse", pageid=EN_IDS["cookies"],
               prop="wikitext", disablelimitreport=1)
    wikitext = data["parse"]["wikitext"]["*"]
    print(f"Wikitext 总长度: {len(wikitext)} 字符")
    print("--- 前2000字符 ---")
    print(wikitext[:2000])
    print("--- 后1000字符 ---")
    print(wikitext[-1000:])
except Exception as e:
    print(f"失败: {e}")

# ── 2. MediaWiki: 获取繁体饼干页面 wikitext ──────────────────────────────────
section("2. MediaWiki API: 繁体饼干 wikitext（前2000字符）")
try:
    data = get(TW_API, action="parse", pageid=TW_IDS["cookies"],
               prop="wikitext", disablelimitreport=1)
    wikitext_tw = data["parse"]["wikitext"]["*"]
    print(f"Wikitext 总长度: {len(wikitext_tw)} 字符")
    print("--- 前2000字符 ---")
    print(wikitext_tw[:2000])
except Exception as e:
    print(f"失败: {e}")

# ── 3. Fandom /api/v1/Articles/AsSimpleJson ──────────────────────────────────
section("3. Fandom API v1: Articles/AsSimpleJson（英文饼干）")
try:
    r = S.get(f"{EN_BASE}/api/v1/Articles/AsSimpleJson",
              params={"id": EN_IDS["cookies"]}, timeout=20)
    r.raise_for_status()
    data = r.json()
    print(f"状态: 成功, 顶级字段: {list(data.keys())}")
    txt = json.dumps(data, ensure_ascii=False)
    print(f"总长度: {len(txt)} 字符")
    print("--- 前1500字符 ---")
    print(txt[:1500])
except Exception as e:
    print(f"失败: {e}")

# ── 4. Fandom /api/v1/Articles/List（分类列表）───────────────────────────────
section("4. Fandom API v1: Articles/List 按分类（尝试几个分类名）")
categories_to_try = [
    "Cookies_(Cookie_Run:_OvenBreak)",
    "OvenBreak_cookies",
    "Cookie_Run:_OvenBreak",
]
for cat in categories_to_try:
    try:
        r = S.get(f"{EN_BASE}/api/v1/Articles/List",
                  params={"category": cat, "limit": 10}, timeout=10)
        data = r.json()
        items = data.get("items", [])
        print(f"  分类 '{cat}': {len(items)} 条")
        for item in items[:3]:
            print(f"    {item}")
    except Exception as e:
        print(f"  分类 '{cat}': 失败 → {e}")

# ── 5. MediaWiki: 通过分类获取成员（已知可用）──────────────────────────────
section("5. MediaWiki categorymembers: 找正确的分类名")
# 先列出英文 wiki 里含 Cookie 的分类
try:
    data = get(EN_API, action="query", list="allcategories",
               acprefix="Cookie", aclimit=30)
    cats = data["query"]["allcategories"]
    print("英文 wiki Cookie 开头的分类:")
    for c in cats:
        print(f"  Category:{c['*']}")
except Exception as e:
    print(f"失败: {e}")

# 找宠物相关分类
try:
    data = get(EN_API, action="query", list="allcategories",
               acprefix="Pet", aclimit=20)
    cats = data["query"]["allcategories"]
    print("\nPet 开头的分类:")
    for c in cats:
        print(f"  Category:{c['*']}")
except Exception as e:
    print(f"失败: {e}")

# ── 6. MediaWiki parse: 获取页面结构（sections）────────────────────────────
section("6. MediaWiki parse: 英文饼干页面的 sections")
try:
    data = get(EN_API, action="parse", pageid=EN_IDS["cookies"],
               prop="sections")
    sections = data["parse"]["sections"]
    print(f"共 {len(sections)} 个 section:")
    for s in sections:
        print(f"  [{s['index']}] level={s['level']} line={s['line']!r}")
except Exception as e:
    print(f"失败: {e}")

# ── 7. 繁体 wiki 的分类结构 ──────────────────────────────────────────────────
section("7. 繁体 wiki: 含'餅乾'的分类")
try:
    data = get(TW_API, action="query", list="allcategories",
               acprefix="CROB", aclimit=30)
    cats = data["query"]["allcategories"]
    print("CROB 开头的分类:")
    for c in cats:
        print(f"  分類:{c['*']}")
except Exception as e:
    print(f"失败: {e}")

try:
    data = get(TW_API, action="query", list="categorymembers",
               cmtitle="分類:CROB餅乾", cmlimit=10)
    members = data["query"]["categorymembers"]
    print(f"\n分類:CROB餅乾 成员数: {len(members)}")
    for m in members[:5]:
        print(f"  {m}")
except Exception as e:
    print(f"分類:CROB餅乾 失败: {e}")

print("\n\n探索完成！")

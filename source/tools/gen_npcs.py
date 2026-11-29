"""NPC part of the Database: every visible NPC the server loads, with what it sells, gives, takes and offers.

Used by gen_db.build(); the item pages link back to the NPCs that sell or give an item.
"""
import os
import re
from collections import defaultdict

from rodb import ROOT

SHOP_TYPES = ("shop", "cashshop", "itemshop", "pointshop", "marketshop")
HIDDEN_SPRITES = {-1, 45, 111, 139, 32767}  # FAKE_NPC, WARPNPC, HIDDEN_NPC, HIDDEN_WARP_NPC, INVISIBLE
COLOR = re.compile(r"\^[0-9A-Fa-f]{6}")
STRING = re.compile(r'"((?:[^"\\]|\\.)*)"')
GIVE = re.compile(r"\b(?:getitem|getitem2|getitembound|getitembound2|rentitem|rentitem2|getnameditem)\s*\(?\s*(\d+|[A-Za-z_]\w*)\s*[,)]")
TAKE = re.compile(r"\b(?:delitem|delitem2)\s*\(?\s*(\d+|[A-Za-z_]\w*)\s*[,)]")
WARP = re.compile(r"\bwarp\s*\(?\s*\"([\w@-]+)\"")
INSTANCE = re.compile(r"\binstance_create\s*\(\s*\"([^\"]+)\"")
QUEST = re.compile(r"\bsetquest\s*\(?\s*(\d+)")
ENCHANT_UI = re.compile(r"\bitem_enchant\s*\(?\s*(\d+)")
CALLSHOP = re.compile(r"\bcallshop\s*\(?\s*\"([^\"]+)\"")
SELECT = re.compile(r"\b(?:select|prompt)\s*\(([^;]*)\)")
MENU = re.compile(r"\bmenu\s+(\"[^;]*);")
CALLSHOP_ANY = re.compile(r"\bcallshop\s*\(?\s*([^;,)]+)")
ENCHANT_VAR = re.compile(r"\bitem_enchant\s*\(?\s*([.'$@]*\w+)\s*[\[)]")


def enchant_ids(body):
    """Enchant system ids a script opens: item_enchant(201), and item_enchant(.table[.@i]) or item_enchant(.@id)
    (every number the script assigns to that variable), so NPCs that pick the table per item (Gacha Enchanter)
    are found too."""
    out = [int(e) for e in ENCHANT_UI.findall(body)]
    for var in ENCHANT_VAR.findall(body):
        out += [int(v) for v in re.findall(re.escape(var) + r"(?:\[[^\]]*\])?\s*=\s*(\d+)\s*;", body)]
    return list(dict.fromkeys(out))


def callshop_names(body, known):
    """Shop names a script opens. Besides callshop "NAME", follows callshop .@shop$ (every string literal the
    script assigns to that variable) and callshop "PREFIX" + .@n (every known shop whose name starts with PREFIX),
    so NPCs that pick the shop from a menu (Rune Crown Manager, Bitoli) are found too."""
    out = []
    for arg in CALLSHOP_ANY.findall(body):
        arg = arg.strip()
        m = re.fullmatch(r'"([^"]+)"', arg)
        if m:
            out.append(m.group(1))
            continue
        m = re.match(r'"([^"]{4,})"\s*\+', arg)
        if m:
            out += sorted(n for n in known if n.startswith(m.group(1)))
            continue
        m = re.fullmatch(r"([.'$@]*\w+\$)", arg)
        if m:
            out += [v for v in re.findall(re.escape(m.group(1)) + r'\s*=\s*"([^"]+)"', body) if v in known]
    return list(dict.fromkeys(out))


def _battle_flag(name):
    """Value of a battle config flag: conf/import/battle_conf.txt overrides conf/battle/*.conf (None if unset)."""
    val = None
    for rel in sorted(os.listdir(os.path.join(ROOT, "conf/battle"))) if os.path.isdir(os.path.join(ROOT, "conf/battle")) else []:
        path = os.path.join(ROOT, "conf/battle", rel)
        if rel.endswith(".conf"):
            for m in re.finditer(r"^" + re.escape(name) + r"\s*:\s*(\S+)", open(path, encoding="utf-8", errors="replace").read(), re.M):
                val = m.group(1)
    imp = os.path.join(ROOT, "conf/import/battle_conf.txt")
    if os.path.exists(imp):
        for m in re.finditer(r"^" + re.escape(name) + r"\s*:\s*(\S+)", open(imp, encoding="utf-8", errors="replace").read(), re.M):
            val = m.group(1)
    return val


def _branch(body, start):
    """Text inside the { } block that opens at or after body[start]."""
    i = body.find("{", start)
    if i < 0:
        return ""
    depth = 0
    for j in range(i, len(body)):
        if body[j] == "{":
            depth += 1
        elif body[j] == "}":
            depth -= 1
            if not depth:
                return body[i + 1:j]
    return body[i + 1:]


def unloaded_npcs(bodies):
    """NPC names a script unloads on start because a feature flag is on, e.g. the renewal barter scripts
    (refine.txt, Dealer_Update.txt) unload the classic Dietrich / Trap Specialist when feature.barter is on.
    Those NPCs are not in game, and the replacement often stands on the same spot, so it must win."""
    out = set()
    flag = re.compile(r'if\s*\(\s*(!?)\s*getbattleflag\(\s*"([\w.]+)"\s*\)\s*\)')
    for body in bodies:
        if "unloadnpc" not in body:
            continue
        for m in flag.finditer(body):
            on = str(_battle_flag(m.group(2))).lower() in ("on", "yes", "1", "true")
            if on == (m.group(1) == "!"):
                continue  # this branch does not run on our server
            out.update(re.findall(r'unloadnpc\s*\(?\s*"([^"]+)"', _branch(body, m.end())))
    return out


def _is_script(d):
    return d["type"] == "script" or d["type"].startswith("script")


def sprite_ids():
    """{'4_M_MERCHANT': 86, ...} from the e_job_types enum in src/map/npc.hpp."""
    path = os.path.join(ROOT, "src/map/npc.hpp")
    out = {}
    if not os.path.exists(path):
        return out
    text = open(path, encoding="utf-8", errors="replace").read()
    m = re.search(r"enum e_job_types\s*\{(.*?)\};", text, re.S)
    if not m:
        return out
    val = -1
    for line in m.group(1).splitlines():
        line = re.sub(r"//.*", "", line).strip().rstrip(",")
        e = re.match(r"^(\w+)(?:\s*=\s*(-?\d+))?$", line)
        if not e:
            continue
        val = int(e.group(2)) if e.group(2) is not None else val + 1
        if e.group(1).startswith("JT_"):
            out[e.group(1)[3:]] = val
    return out


def _sprite(token, ids):
    token = token.strip()
    if re.fullmatch(r"-?\d+", token):
        return int(token)
    return ids.get(token.upper(), -1 if token in ("FAKE_NPC", "") else None)


def _text(s):
    return COLOR.sub("", s).replace('\\"', '"').strip()


def _options(body):
    out = []
    for m in SELECT.finditer(body):
        out += [o for s in STRING.findall(m.group(1)) for o in s.split(":")]
    for m in MENU.finditer(body):
        out += STRING.findall(m.group(1))
    seen = []
    for o in (_text(o) for o in out):
        if o and o not in seen and not o.startswith("-") and len(o) < 80:
            seen.append(o)
    return seen[:30]


def _says(body):
    lines = []
    for s in re.findall(r"\bmes\s*\(?\s*\"((?:[^\"\\]|\\.)*)\"", body):
        t = _text(s)
        if t and not re.fullmatch(r"\[.*\]", t):
            lines.append(t)
        if len(lines) == 4:
            break
    return lines


def _items(rx, body, by_aegis, items):
    out = []
    for tok in rx.findall(body):
        iid = int(tok) if tok.isdigit() else by_aegis.get(tok)
        if iid in items and iid not in out:
            out.append(iid)
    return out[:40]


GIVE_CALL = re.compile(r"\b(?:getitem2|getitembound2|getitembound|getitem|rentitem2|rentitem|getnameditem|makeitem2|makeitem)\b\s*\(?\s*([^;]+);")
CALLFUNC = re.compile(r'\bcallfunc\s*\(?\s*"(\w+)"')
# Helper functions that hand out whatever they are passed (the caller's own getitem is resolved instead), or
# that only exist to give a fixed starter kit.
SKIP_FUNCS = {"F_Rand", "F_GetWeaponType", "F_GetArmorType", "F_InsertComma", "F_ShuffleNumbers"}


def _resolve_gives(text, by_aegis, items, cap=3000):
    """Item ids every getitem-style command in `text` can give, following arrays, variables, rand() and
    F_Rand() (official._Resolver)."""
    import official
    res = official._Resolver(text)
    out = []
    for call in GIVE_CALL.findall(text):
        args = official._split_args(call)
        if not args or not args[0]:
            continue
        for v in res.values(args[0], text):
            iid = int(v) if v.isdigit() else by_aegis.get(v)
            if iid in items and iid not in out:
                out.append(iid)
                if len(out) >= cap:
                    return out
    return out


_func_gives = {}
FUNCS = {}  # script functions of the last build(), for item scripts that call them (gen_db)


def script_gives(body, by_aegis, items, funcs):
    """Items a script body gives, including what the script functions it calls give (one level deep)."""
    out = _resolve_gives(body, by_aegis, items)
    for name in dict.fromkeys(CALLFUNC.findall(body)):
        if name in SKIP_FUNCS or name not in funcs:
            continue
        if name not in _func_gives:
            _func_gives[name] = _resolve_gives(funcs[name], by_aegis, items)
        out += [i for i in _func_gives[name] if i not in out]
    return out[:3000]


def _event_kind(body):
    if "bindatcmd" in body:
        cmd = re.search(r'bindatcmd\s*\(?\s*"(\w+)"', body)
        return f"Command @{cmd.group(1)}" if cmd else "Chat command"
    for label, kind in (("OnGoldPcClick", "Hourly points button"), ("OnNPCKillEvent", "Monster kill bonus"),
                        ("OnPCLoginEvent", "Login reward"), ("OnTouch", "Walk-on trigger"),
                        ("OnPCLoadMapEvent", "Map event"), ("OnClock", "Timed event"), ("OnHour", "Timed event"),
                        ("OnMinute", "Timed event"), ("OnTimer", "Timed event"), ("OnPCStatCalcEvent", "Script")):
        if label + ":" in body or re.search(r"\b" + label + r"\d*:", body):
            return kind
    return "Script"


def _shop_sells(t, rest, items, currencies):
    parts = [p.strip() for p in rest.rstrip(";").split(",") if p.strip()][1:]
    if t == "itemshop":
        cur = "item:" + parts.pop(0).split(":")[0] if parts else "Zeny"
    elif t == "pointshop":
        v = parts.pop(0).split(":")[0] if parts else ""
        cur = currencies.get(v, v)
    elif t == "cashshop":
        cur = "Cash Points"
    else:
        cur = "Zeny"
    out = []
    for p in parts:
        iid, _, price = p.partition(":")
        if not iid.strip().isdigit():
            continue
        iid = int(iid)
        price = price.split(":")[0].strip()
        price = int(price) if price.lstrip("-").isdigit() else -1
        if price == -1 and iid in items:
            price = items[iid].get("Buy") or (items[iid].get("Sell") or 0) * 2
        out.append([iid, price, cur])
    return out


def guide_pages(docs_dir):
    """({NPC name: page} for Miracle NPCs a page shows with npc_where("Name"),
    {NPC name: page} for official NPCs a page lists in a `<!-- npcs: A; B -->` comment)."""
    custom, official_npcs = {}, {}
    paths = [os.path.join(root, fn) for root, _, names in os.walk(docs_dir) for fn in names if fn.endswith(".md")]
    # An NPC's own page wins over an overview (index.md) that also mentions it.
    for path in sorted(paths, key=lambda p: (os.path.basename(p) == "index.md", p)):
        text = open(path, encoding="utf-8").read()
        rel = os.path.relpath(path, docs_dir).replace(os.sep, "/")
        for name in re.findall(r'npc_where\(\s*"([^"]+)"', text):
            custom.setdefault(name, rel)
        for group in re.findall(r"<!--\s*npcs:(.*?)-->", text, re.S):
            names = [n.strip() for n in group.split(";") if n.strip()]
            for name in names:
                official_npcs.setdefault(name, (rel, names))
    # Instance pages: their entrance NPCs and the exchange NPCs next to the entrance, unless a guide above claims them.
    import main
    for path in sorted(paths):
        rel = os.path.relpath(path, docs_dir).replace(os.sep, "/")
        if not rel.startswith("official/instances/"):
            continue
        for key in re.findall(r'instance_page\(\s*"([^"]+)"', open(path, encoding="utf-8").read()):
            names = main.instance_page_npcs(key)
            for name in names:
                official_npcs.setdefault(name, (rel, names))
    return custom, official_npcs


def build(items, by_aegis, docs_dir=None):
    """(index rows, {id: detail}, {item id: [shop rows]}, {item id: [npc ids that give it]},
    {enchant system id: [npc ids that open it]}, {item id: [[hidden script name, kind, file]]})."""
    import main
    import official

    ids = sprite_ids()
    quests = official.quest_db()
    files = [f for f in dict.fromkeys(official.instance_scripts() + main.enabled_scripts())
             if os.path.exists(os.path.join(ROOT, f))]

    # Pass 1: every definition, by unique name, so duplicates and callshop can find their source.
    defs, order, funcs = {}, [], {}
    for rel in files:
        for m, body in official.blocks(rel):
            head = body.split("\n", 1)[0].split("\t")
            if len(head) >= 3 and head[0] == "function":
                funcs.setdefault(head[2].strip(), body)
            if len(head) < 4 or head[0] == "function":
                continue
            raw = head[2]
            exname = raw.split("::")[1] if "::" in raw else raw
            d = {"raw": raw, "name": main.display_name(raw), "type": head[1], "rest": head[3], "body": body,
                 "file": rel, "map": m.group("map"), "x": int(m.group("x") or 0), "y": int(m.group("y") or 0)}
            defs.setdefault(exname, d)
            if d["map"]:
                order.append(d)

    FUNCS.clear()
    FUNCS.update(funcs)
    barters = main.barters()
    floating_sells = {}
    for ex, d in defs.items():
        if d["type"] in SHOP_TYPES:
            floating_sells[ex] = _shop_sells(d["type"], d["rest"], items, main.CURRENCIES)
    known_shops = set(floating_sells) | set(barters)

    def barter_rows(shop):
        rows = []
        for e in shop.get("Items") or []:
            iid = by_aegis.get(e.get("Item"))
            if iid is None:
                continue
            cost = [[by_aegis.get(r.get("Item")), r.get("Amount", 1)] for r in e.get("RequiredItems") or []]
            if e.get("Zeny"):
                cost.append(["zeny", e["Zeny"]])
            rows.append([iid, [c for c in cost if c[0] is not None]])
        return rows

    def add_script(n, body):
        """Add what a script NPC says, gives, takes, opens and sells to its entry (merging with what is there)."""
        if not body:
            return
        sells, trades = [], []
        for shop in callshop_names(body, known_shops):
            if shop in floating_sells:
                sells += floating_sells[shop]
            elif shop in barters:
                trades += barter_rows(barters[shop])
        for k, v in (("says", _says(body)), ("menu", _options(body)),
                     ("gives", script_gives(body, by_aegis, items, funcs)), ("takes", _items(TAKE, body, by_aegis, items)),
                     ("warps", list(dict.fromkeys(w for w in WARP.findall(body) if w not in ("SavePoint", "Random")))[:20]),
                     ("instances", list(dict.fromkeys(INSTANCE.findall(body)))),
                     ("enchants", enchant_ids(body)),
                     ("quests", [[int(q), quests.get(int(q), {}).get("Title", "")] for q in dict.fromkeys(QUEST.findall(body))][:30]),
                     ("sells", sells[:3000]), ("barter", trades[:3000])):
            if not v:
                continue
            if k not in n:
                n[k] = v
            elif isinstance(n[k], list) and isinstance(v, list):
                have = {repr(x) for x in n[k]}
                n[k] = n[k] + [x for x in v if repr(x) not in have]

    # Pass 2: visible NPCs, merging duplicates of one source into one entry with several locations.
    npcs = {}
    gone = unloaded_npcs(d["body"] for d in defs.values())
    for d in order:
        if d["raw"].split("::")[0] in gone:
            continue
        t = d["type"]
        src = d
        if t.startswith("duplicate("):
            src = defs.get(t[len("duplicate("):-1]) or d
        sprite = _sprite(d["rest"].split(",")[0], ids)
        if sprite in HIDDEN_SPRITES or not re.search(r"[^\W_]", d["name"]):
            continue
        # One entry per NPC: duplicates join their source, and the same NPC defined in two loaded files merges.
        key = (src["name"], src["map"], src["x"], src["y"]) if src["map"] else (src["raw"], src["file"])
        n = npcs.get(key)
        if n:
            loc = [d["map"], d["x"], d["y"]]
            if loc not in n["locs"]:
                n["locs"].append(loc)
            if src["raw"] not in n["raws"] and src["type"] in SHOP_TYPES:  # two shops stacked on one spot
                n["raws"].append(src["raw"])
                have = {r[0] for r in n.get("sells", [])}
                n.setdefault("sells", []).extend(r for r in _shop_sells(src["type"], src["rest"], items, main.CURRENCIES)
                                                 if r[0] not in have)
            elif src["raw"] not in n["raws"] and _is_script(src):
                # Two different scripts with one name on one spot (classic + renewal Dietrich in prt_in): both
                # are in game, so the second one's dialog, rewards and shops join the entry instead of vanishing.
                n["raws"].append(src["raw"])
                add_script(n, src["body"])
            continue
        n = npcs[key] = {"name": d["name"], "sprite": sprite if sprite is not None else -1, "file": src["file"],
                         "locs": [[d["map"], d["x"], d["y"]]], "raws": [src["raw"]]}
        if src["type"] in SHOP_TYPES:
            n["sells"] = floating_sells.get(src["raw"].split("::")[-1]) or _shop_sells(src["type"], src["rest"], items, main.CURRENCIES)
        if _is_script(src):
            add_script(n, src["body"])
    for name, shop in barters.items():
        if shop.get("Map"):
            spr = _sprite(str(shop.get("Sprite", "4_M_MERCHANT")), ids)
            npcs[("barter", name)] = {"name": main.display_name(name.replace("_", " ")), "sprite": spr if spr is not None else -1,
                                       "file": "npc/custom/barters.yml",
                                       "locs": [[shop["Map"], shop.get("X", 0), shop.get("Y", 0)]],
                                       "barter": barter_rows(shop)}

    # Hidden scripts (no map, or an invisible sprite): kill bonuses, login rewards, timers, walk-on triggers, and
    # windows opened from the client (the hourly points button). Templates that visible NPCs duplicate are skipped:
    # their items already show under those NPCs.
    duplicated = {d["type"][len("duplicate("):-1] for d in defs.values() if d["type"].startswith("duplicate(")}
    events, hidden_sells = defaultdict(list), defaultdict(list)
    for ex, d in defs.items():
        if not d["type"].startswith("script") or ex in duplicated:
            continue
        if d["map"] and _sprite(d["rest"].split(",")[0], ids) not in HIDDEN_SPRITES:
            continue
        kind = _event_kind(d["body"])
        if kind == "Script" and d["map"]:
            kind = "Hidden spot (click it)"
        name = d["name"] or ex
        for iid in script_gives(d["body"], by_aegis, items, funcs):
            row = [name, kind, os.path.basename(d["file"]), d["map"] or "", d["x"], d["y"]]
            if row not in events[iid]:
                events[iid].append(row)
        for shop in callshop_names(d["body"], known_shops):
            for iid, price, cur in floating_sells.get(shop, []):
                hidden_sells[iid].append([name, "", 0, 0, price, cur, None, kind])
            for iid, cost in barter_rows(barters[shop]) if shop in barters else []:
                hidden_sells[iid].append([name, "", 0, 0, 0, {"barter": cost}, None, kind])

    custom, official_npcs = guide_pages(docs_dir) if docs_dir else ({}, {})
    files_of = defaultdict(set)
    for n in npcs.values():
        files_of[n["name"]].add(n["file"])
    for n in npcs.values():
        if n["file"].startswith(("npc/miracle/", "npc/custom/")):
            if n["name"] in custom:
                n["page"] = custom[n["name"]]
        elif n["name"] in official_npcs:
            page, names = official_npcs[n["name"]]
            # A common name ("Lisa") links only the copy in the same script as the page's other NPCs.
            near = set().union(*(files_of[o] for o in names if o != n["name"])) if len(names) > 1 else set()
            if len(files_of[n["name"]]) == 1 or not near or n["file"] in near:
                n["page"] = page
    index, detail = [], {}
    sold_by, given_by, enchanters = defaultdict(list), defaultdict(list), defaultdict(list)
    for nid, n in enumerate(sorted(npcs.values(), key=lambda n: (n["name"].lower(), n["locs"][0])), 1):
        kinds = [k for k, f in (("Shop", "sells"), ("Barter", "barter"), ("Quest", "quests"), ("Instance", "instances"), ("Enchanter", "enchants"),
                                ("Warper", "warps"), ("Gives items", "gives")) if n.get(f)]
        group = "Miracle" if n["file"].startswith(("npc/miracle/", "npc/custom/")) else "Official"
        m, x, y = n["locs"][0]
        index.append([nid, n["name"], m, x, y, n["sprite"], "|".join(kinds), group, len(n["locs"])])
        detail[nid] = {k: v for k, v in n.items() if k not in ("name", "sprite", "raws")}
        for iid, price, cur in n.get("sells", []):
            sold_by[iid].append([n["name"], m, x, y, price, cur, nid])
        for iid, cost in n.get("barter", []):
            sold_by[iid].append([n["name"], m, x, y, 0, {"barter": cost}, nid])
        for iid in n.get("gives", []):
            given_by[iid].append(nid)
        for e in n.get("enchants", []):
            enchanters[e].append(nid)
    for iid, rows in hidden_sells.items():
        sold_by[iid].extend(rows)
    return index, detail, sold_by, given_by, enchanters, events

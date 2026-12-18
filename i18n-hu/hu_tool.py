#!/usr/bin/env python3
"""A magyar (hu) fordítás karbantartója az Arke nyelvi fájljaihoz.

A magyar szövegek az i18n-hu/hu/*.json fájlokban vannak tárolva, a fordításkori angol
szöveggel együtt, így egy repó-frissítés után látszik, mi új és mi változott.

Parancsok (a repó gyökeréből futtatva):
  python i18n-hu/hu_tool.py status    mi hiányzik / mi változott angolul / mi szűnt meg
  python i18n-hu/hu_tool.py apply     a tárolt magyar szövegeket beírja a locales/*.yml-be
                                      (a meglévő hu: sorokat lecseréli), és felveszi a
                                      settings.language_hu kulcsot, ha hiányzik
  python i18n-hu/hu_tool.py todo      todo.json: az új és a megváltozott szövegek fordításra
  python i18n-hu/hu_tool.py import    a kitöltött todo.json beolvasása a tárolóba
  python i18n-hu/hu_tool.py extract   a locales/*.yml jelenlegi hu: szövegeinek visszamentése
                                      a tárolóba (ha közvetlenül a yml-ben javítottál)

Csak a Python szabványos könyvtárát használja.
"""
import json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
LOCALES = REPO / "crates" / "app" / "locales"
STORE = HERE / "hu"
TODO = HERE / "todo.json"
KEY = re.compile(r"^([^\s#][^:]*):\s*$")
LANG = re.compile(r"^  ([A-Za-z-]+):\s?(.*)$")
LANG_NAME = "Magyar"


def decode(raw):
    """Egy YAML skalár értéke (a nyelvi fájlok egysoros formáiban)."""
    raw = raw.strip()
    if raw.startswith('"'):
        try:
            return json.loads(raw)
        except ValueError:
            return raw[1:-1]
    if raw.startswith("'"):
        return raw[1:-1].replace("''", "'")
    return raw


def parse(path):
    """{kulcs: {nyelv: nyers érték}} a fájl sorrendjében."""
    blocks, cur = {}, None
    for line in path.read_text(encoding="utf-8").split("\n"):
        m = KEY.match(line)
        if m:
            cur = m.group(1)
            blocks[cur] = {}
            continue
        m = LANG.match(line)
        if m and cur:
            blocks[cur][m.group(1)] = m.group(2)
    blocks.pop("_version", None)
    return blocks


def load_store(name):
    p = STORE / f"{name}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def save_store(name, data):
    STORE.mkdir(exist_ok=True)
    (STORE / f"{name}.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def files():
    return sorted(LOCALES.glob("*.yml"))


def compare(path):
    blocks, store = parse(path), load_store(path.stem)
    new = [k for k in blocks if k not in store or not store[k].get("hu")]
    changed = [k for k in blocks if k in store and store[k].get("hu")
               and store[k].get("en") != blocks[k].get("en")]
    gone = [k for k in store if k not in blocks and k != "settings.language_hu"]
    return blocks, store, new, changed, gone


def status():
    total = 0
    for p in files():
        _, _, new, changed, gone = compare(p)
        total += len(new) + len(changed)
        print(f"{p.name}: {len(new)} új, {len(changed)} angolul változott, {len(gone)} megszűnt")
        for k in new: print(f"   + {k}")
        for k in changed: print(f"   ~ {k}")
        for k in gone: print(f"   - {k}")
    print("Minden naprakész." if total == 0 else f"Összesen {total} fordítandó (todo paranccsal kigyűjthető).")


def apply():
    for p in files():
        blocks, store, new, changed, _ = compare(p)
        lines = [l for l in p.read_text(encoding="utf-8").split("\n") if not l.startswith("  hu:")]
        out, cur = [], None

        def flush():
            if not cur or cur == "_version":
                return
            at = len(out)
            while at > 0 and not out[at - 1].startswith("  "):
                at -= 1
            ins = []
            hu = store.get(cur, {}).get("hu")
            if hu:
                ins.append("  hu: " + json.dumps(hu, ensure_ascii=False))
            if (p.stem == "settings" and cur == "settings.language_th"
                    and "settings.language_hu" not in blocks):
                ins.append("settings.language_hu:")
                for lang in ["en", "zh-TW", "zh-CN", "de", "es", "pt-BR", "ja", "ru", "fr", "ko", "th", "hu"]:
                    ins.append(f'  {lang}: "{LANG_NAME}"')
            out[at:at] = ins

        for line in lines:
            m = KEY.match(line)
            if m:
                flush()
                cur = m.group(1)
            out.append(line)
        tail = []
        while out and out[-1] == "":
            tail.append(out.pop())
        flush()
        out += tail
        p.write_text("\n".join(out), encoding="utf-8", newline="")
        note = f" ({len(new)} angol marad, {len(changed)} elavult lehet)" if new or changed else ""
        print(f"{p.name}: kész{note}")


def todo():
    data = {}
    for p in files():
        blocks, store, new, changed, _ = compare(p)
        for k in new + changed:
            data.setdefault(p.stem, {})[k] = {
                "en": decode(blocks[k].get("en", "")),
                "hu_old": store.get(k, {}).get("hu", ""),
                "hu": store.get(k, {}).get("hu", "") if k in changed else "",
            }
    TODO.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{TODO} : {sum(len(v) for v in data.values())} szöveg. Töltsd ki a \"hu\" mezőket, majd: import")


def do_import():
    data = json.loads(TODO.read_text(encoding="utf-8"))
    n = 0
    for name, items in data.items():
        blocks = parse(LOCALES / f"{name}.yml")
        store = load_store(name)
        for k, v in items.items():
            if v.get("hu") and k in blocks:
                store[k] = {"en": blocks[k].get("en", ""), "hu": v["hu"]}
                n += 1
        save_store(name, store)
    print(f"{n} szöveg beolvasva. Most: apply")


def extract():
    for p in files():
        blocks = parse(p)
        store = {k: {"en": b.get("en", ""), "hu": decode(b["hu"])} for k, b in blocks.items() if "hu" in b}
        save_store(p.stem, store)
        print(f"{p.name}: {len(store)} magyar szöveg mentve")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    {"status": status, "apply": apply, "todo": todo, "import": do_import, "extract": extract}.get(
        cmd, lambda: print(__doc__))()

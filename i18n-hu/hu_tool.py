#!/usr/bin/env python3
"""A magyar (hu) fordítás karbantartója az Arke nyelvi fájljaihoz.

A magyar szövegek az i18n-hu/hu/*.json fájlokban vannak, minden kulcsnál a fordításkori angol
szöveggel együtt, így egy repó-frissítés után látszik, mi új és mi változott.

Parancsok (a repó gyökeréből):
  python i18n-hu/hu_tool.py status    mi új, mi változott angolul, mi szűnt meg
  python i18n-hu/hu_tool.py apply     a magyar beírása minden crates/*/locales/*.yml fájlba,
                                      és a magyar nyelv felvétele a crates/lang/src/lib.rs
                                      listába és a .typos.toml-ba, ha hiányzik
  python i18n-hu/hu_tool.py todo      i18n-hu/todo.tsv: a lefordítandó szövegek
                                      (kulcs<TAB>magyar<TAB>angol<TAB>régi magyar)
  python i18n-hu/hu_tool.py import    a kitöltött todo.tsv beolvasása a tárolóba
  python i18n-hu/hu_tool.py extract   a yml-ekben lévő hu: szövegek visszamentése a tárolóba

Csak a Python szabványos könyvtárát használja. A sorokat ugyanúgy írja, mint a repó
`cargo xtask i18n merge` parancsa, és ugyanazokat az ellenőrzéseket végzi el.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
STORE = HERE / "hu"
TODO = HERE / "todo.tsv"
LANG = "hu"
NEWLINE = "⏎"
KEY = re.compile(r"^([^\s#][^:]*):\s*$")
LINE = re.compile(r"^  ([A-Za-z0-9-]+):\s?(.*)$")
PLACEHOLDER = re.compile(r"%\{[^}]*\}")

LIB_MARKER = "    // xtask i18n add inserts a new language above this line."
LIB_ENTRY = """    Lang {
        code: "hu",
        native: "Magyar",
        system: &["hu"],
        system_scripts: &[],
        keys: AccessKeys::InWord,
        plural: Plural::OneOther,
        text_locale: None,
        readme: false,
    },
"""
TYPOS_LIST = "(?m)^  ("


# ── YAML scalars, as the locale files write them ─────────────────────────────

def decode(raw):
    raw = raw.strip()
    if raw.startswith('"') and raw.endswith('"') and len(raw) >= 2:
        out, i, body = [], 0, raw[1:-1]
        esc = {"n": "\n", "t": "\t", '"': '"', "\\": "\\", "/": "/", "0": "\0"}
        while i < len(body):
            c = body[i]
            if c == "\\" and i + 1 < len(body):
                n = body[i + 1]
                if n in esc:
                    out.append(esc[n]); i += 2; continue
                if n == "u":
                    out.append(chr(int(body[i + 2:i + 6], 16))); i += 6; continue
            out.append(c); i += 1
        return "".join(out)
    if raw.startswith("'") and raw.endswith("'") and len(raw) >= 2:
        return raw[1:-1].replace("''", "'")
    return raw


def number_like(text):
    t = text.replace("_", "")
    return bool(re.fullmatch(r"[+-]?(0x[0-9a-fA-F]+|0o[0-7]+|0b[01]+|\.inf|\.nan|[0-9][0-9:.eE+-]*)", t))


def encode(text):
    """Ugyanaz, mint az xtask `encode` függvénye (tools/xtask/src/i18n.rs)."""
    words = {"y", "n", "yes", "no", "on", "off", "true", "false", "null", "~"}
    plain = (bool(text) and text[0].isalnum()
             and not text.endswith(" ") and not text.endswith(":")
             and ": " not in text and " #" not in text
             and not any(c in text for c in "\"'\\\n\t")
             and text.lower() not in words and not number_like(text))
    try:
        float(text)
        plain = False
    except ValueError:
        pass
    if plain:
        return text
    out = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t")
    return f'"{out}"'


# ── Files ─────────────────────────────────────────────────────────────────────

def locale_files():
    return sorted(REPO.glob("crates/*/locales/*.yml"))


def parse(path):
    """{kulcs: {nyelv: szöveg}} a fájl sorrendjében."""
    blocks, cur = {}, None
    for line in path.read_text(encoding="utf-8").splitlines():
        m = KEY.match(line)
        if m:
            cur = m.group(1)
            blocks[cur] = {}
            continue
        m = LINE.match(line)
        if m and cur:
            blocks[cur][m.group(1)] = decode(m.group(2))
    blocks.pop("_version", None)
    return blocks


def load_store(name):
    p = STORE / f"{name}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def save_store(name, data):
    STORE.mkdir(exist_ok=True)
    (STORE / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n",
                                       encoding="utf-8")


def compare(path):
    blocks, store = parse(path), load_store(path.stem)
    new = [k for k in blocks if not store.get(k, {}).get("hu")]
    changed = [k for k in blocks if store.get(k, {}).get("hu")
               and store[k].get("en") != blocks[k].get("en")]
    gone = [k for k in store if k not in blocks]
    return blocks, store, new, changed, gone


def problems(key, en, text):
    """A `cargo xtask i18n merge` ellenőrzései (tools/xtask/src/i18n/checks.rs)."""
    found = []
    if not text.strip() and en.strip():
        found.append("üres")
    want, have = set(PLACEHOLDER.findall(en)), set(PLACEHOLDER.findall(text))
    for p in sorted(want - have):
        found.append(f"hiányzik: {p}")
    for p in sorted(have - want):
        found.append(f"fölösleges: {p}")
    if en.count("\n") != text.count("\n"):
        found.append(f"{text.count(chr(10))} sortörés, az angolban {en.count(chr(10))}")
    if key.startswith("access.") and not (len(text) == 1 and (text.isalnum() or text == "-")):
        found.append("a gyorsbillentyű egyetlen betű (vagy -)")
    return found


# ── Commands ──────────────────────────────────────────────────────────────────

def status():
    total = 0
    for p in locale_files():
        _, _, new, changed, gone = compare(p)
        total += len(new) + len(changed)
        rel = p.relative_to(REPO).as_posix()
        print(f"{rel}: {len(new)} új, {len(changed)} angolul változott, {len(gone)} megszűnt")
        for k in new: print(f"   + {k}")
        for k in changed: print(f"   ~ {k}")
        for k in gone: print(f"   - {k}")
    print("Minden naprakész." if total == 0
          else f"Összesen {total} fordítandó: python i18n-hu/hu_tool.py todo")


def register():
    """A magyar a nyelvek listájában (crates/lang) és a .typos.toml szabályában."""
    lib = REPO / "crates/lang/src/lib.rs"
    text = lib.read_text(encoding="utf-8")
    if 'code: "hu"' not in text:
        if text.count(LIB_MARKER) != 1:
            print("! crates/lang/src/lib.rs: nem található a jelölősor; vedd fel kézzel a magyart")
        else:
            eol = "\r\n" if "\r\n" in text else "\n"
            text = text.replace(LIB_MARKER, LIB_ENTRY.replace("\n", eol) + LIB_MARKER, 1)
            lib.write_text(text, encoding="utf-8", newline="")
            print("crates/lang/src/lib.rs: magyar felvéve")
    typos = REPO / ".typos.toml"
    t = typos.read_text(encoding="utf-8")
    at = t.find(TYPOS_LIST)
    if at < 0:
        print("! .typos.toml: nem található a nyelvek szabálya")
        return
    start = at + len(TYPOS_LIST)
    end = start + t[start:].find("): ")
    if LANG not in t[start:end].split("|"):
        typos.write_text(t[:end] + "|" + LANG + t[end:], encoding="utf-8", newline="")
        print(".typos.toml: magyar felvéve")


def apply():
    register()
    for p in locale_files():
        blocks, store, new, changed, _ = compare(p)
        raw = p.read_text(encoding="utf-8")
        eol = "\r\n" if "\r\n" in raw else "\n"
        lines = [l for l in raw.splitlines() if not l.startswith(f"  {LANG}:")]
        out, cur, bad = [], None, []

        def flush():
            if not cur or cur == "_version":
                return
            text = store.get(cur, {}).get("hu")
            if not text:
                return
            wrong = problems(cur, blocks.get(cur, {}).get("en", ""), text)
            if wrong:
                bad.append(f"{cur}: {'; '.join(wrong)}")
                return
            at = len(out)
            while at > 0 and not out[at - 1].startswith("  "):
                at -= 1
            out.insert(at, f"  {LANG}: {encode(text)}")

        for line in lines:
            if KEY.match(line):
                flush()
                cur = KEY.match(line).group(1)
            out.append(line)
        while out and out[-1] == "":
            out.pop()
        flush()
        p.write_text(eol.join(out) + eol, encoding="utf-8", newline="")
        note = []
        if new: note.append(f"{len(new)} még angol")
        if changed: note.append(f"{len(changed)} elavult lehet")
        if bad: note.append(f"{len(bad)} hibás, kihagyva")
        print(f"{p.relative_to(REPO).as_posix()}: kész" + (f" ({', '.join(note)})" if note else ""))
        for b in bad: print(f"   ! {b}")
    print("Ellenőrzés: cargo xtask i18n check, majd cargo nextest run --workspace")


def todo():
    rows = []
    for p in locale_files():
        blocks, store, new, changed, _ = compare(p)
        for k in new + changed:
            old = store.get(k, {}).get("hu", "")
            rows.append("\t".join([k, old.replace("\n", NEWLINE) if k in changed else "",
                                   blocks[k].get("en", "").replace("\n", NEWLINE),
                                   old.replace("\n", NEWLINE)]))
    head = ("# kulcs<TAB>MAGYAR (ezt töltsd ki)<TAB>angol<TAB>régi magyar\n"
            "# A %{...} helykitöltők maradjanak; ⏎ = sortörés; access.*: egy betű a feliratból.\n")
    TODO.write_text(head + "\n".join(rows) + "\n", encoding="utf-8")
    print(f"{TODO.relative_to(REPO)}: {len(rows)} szöveg. Kitöltés után: python i18n-hu/hu_tool.py import")


def do_import():
    texts = {}
    for line in TODO.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        if len(cols) >= 2 and cols[1].strip():
            texts[cols[0]] = cols[1].replace(NEWLINE, "\n")
    n, bad = 0, []
    for p in locale_files():
        blocks, store = parse(p), load_store(p.stem)
        hit = False
        for k, text in texts.items():
            if k not in blocks:
                continue
            wrong = problems(k, blocks[k].get("en", ""), text)
            if wrong:
                bad.append(f"{k}: {'; '.join(wrong)}")
                continue
            store[k] = {"en": blocks[k].get("en", ""), "hu": text}
            n += 1
            hit = True
        if hit:
            save_store(p.stem, store)
    print(f"{n} szöveg beolvasva.")
    for b in bad: print(f"   ! {b}")
    print("Most: python i18n-hu/hu_tool.py apply")


def extract():
    for p in locale_files():
        blocks = parse(p)
        store = {k: {"en": b.get("en", ""), "hu": b[LANG]} for k, b in blocks.items() if LANG in b}
        if store:
            save_store(p.stem, store)
        print(f"{p.relative_to(REPO).as_posix()}: {len(store)} magyar szöveg mentve")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    commands = {"status": status, "apply": apply, "todo": todo, "import": do_import,
                "extract": extract}
    commands.get(cmd, lambda: print(__doc__))()

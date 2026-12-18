# Magyar fordítás (hu) – tároló és visszaállítás

Ez a mappa őrzi az Arke magyar fordítását a nyelvi fájloktól (`crates/*/locales/*.yml`) külön,
hogy a gazda repó (Koimsurai/Arke) frissítéseinek behúzása után gyorsan vissza lehessen állítani
és ki lehessen egészíteni.

## Tartalom

- `hu/*.json` – a magyar szövegek nyelvi fájlonként (`app` mappa fájljai, `core.yml`,
  `remote.yml`). Minden kulcsnál ott a fordításkori angol szöveg is (`en`), így látszik, ha az
  angol azóta megváltozott.
- `hu_tool.py` – a karbantartó eszköz (csak szabványos Python 3 kell hozzá).

A magyar nyelvet az `apply` a kódba is felveszi, ha hiányzik: egy bejegyzés a
`crates/lang/src/lib.rs` nyelvlistájában (`Magyar`, `hu-*` rendszernyelv, betű a feliratban,
`_one`/`_other` alakok) és a `hu` a `.typos.toml` szabályában. Minden más (a nyelvválasztó, a
rendszernyelv-felismerés, a tesztek) ebből a listából dolgozik.

## Frissítés után

1. Merge-ütközésnél a nyelvi fájloknál, a `crates/lang/src/lib.rs`-nél és a `.typos.toml`-nál
   a gazda repó (upstream) változatát kell elfogadni; a magyart a script teszi vissza.
2. A repó gyökeréből:

```
python i18n-hu/hu_tool.py status    # mi új, mi változott angolul, mi szűnt meg
python i18n-hu/hu_tool.py apply     # a magyar visszaírása + a nyelv felvétele a kódba
```

Az `apply` többször is futtatható: a meglévő `hu:` sorokat lecseréli.

## Új vagy megváltozott szövegek fordítása

```
python i18n-hu/hu_tool.py todo      # i18n-hu/todo.tsv
#   a 2. oszlopot töltsd ki (kulcs<TAB>MAGYAR<TAB>angol<TAB>régi magyar); ⏎ = sortörés
python i18n-hu/hu_tool.py import    # beolvasás a tárolóba (ellenőrzéssel)
python i18n-hu/hu_tool.py apply     # beírás a yml-ekbe
```

Ha közvetlenül a yml-ekben javítottál magyar szöveget, mentsd vissza a tárolóba:

```
python i18n-hu/hu_tool.py extract
```

Ellenőrzés: `cargo xtask i18n check`, majd `cargo nextest run --workspace`.

## Fordítási szabályok

- Windows-szóhasználat: Lomtár, Fájlkezelő, Ez a gép, Társítás, Tulajdonságok, Parancsikon,
  Gyorsnézet, lap (tab), panel (pane), oldalsáv, polc (shelf), munkaterület.
  Linuxon (`*_trash` kulcsok): Kuka.
- Szám után egyes szám („2 fájl”), ezért a `_one` és `_other` többnyire azonos.
- Idézőjel: „…”; dátum: `2024. 12. 18.`; hónapnevek kisbetűvel.
- A `%{…}` helykitöltők pontosan maradjanak meg (ugyanazok, mint az angolban); toldalékot ne
  tegyünk utánuk, inkább átfogalmazás vagy „a(z)”.
- Ahol az angol szövegben nincs pont a végén, a magyarban se legyen (a dátumformák kivételek).
- Elválasztó kulcsok (`ops.list_separator`, `ops.separator`, `fail.sentence_gap`,
  `confirm.gap`, `settings.reset_names_separator`): a szóközök számítanak.
- `access.*` (menük gyorsbillentyűi): a betűnek benne kell lennie a saját magyar feliratában,
  és egy menün belül nem ismétlődhet (`crates/app/src/explorer/menu/access.rs` tesztjei).
  Ha egy felirat megváltozik, ellenőrizd a betűjét is.

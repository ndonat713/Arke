# Magyar fordítás (hu) – tároló és visszaállítás

Ez a mappa őrzi az Arke magyar fordítását a `crates/app/locales/*.yml` fájloktól külön,
hogy egy repó-frissítés (pl. upstream pull, ami felülírja a nyelvi fájlokat) után
gyorsan vissza lehessen állítani és ki lehessen egészíteni.

## Tartalom

- `hu/*.json` – a magyar szövegek nyelvi fájlonként. Minden kulcsnál ott van a fordításkori
  angol szöveg is (`en`), így látszik, ha az angol azóta megváltozott.
- `hu_tool.py` – a karbantartó eszköz (csak szabványos Python 3 kell hozzá).
- `code.patch` – a kódmódosítások, amelyek a magyart választhatóvá teszik
  (`Language::Hu`, nyelvválasztó, rendszernyelv-felismerés `hu-*` esetén, tesztek nyelvlistái).

## Frissítés után

A repó gyökeréből:

```
python i18n-hu/hu_tool.py status    # mi új, mi változott angolul, mi szűnt meg
python i18n-hu/hu_tool.py apply     # magyar szövegek visszaírása a yml-ekbe
git apply --3way i18n-hu/code.patch # ha a kódmódosítások elvesztek
```

Az `apply` többször is futtatható: a meglévő `hu:` sorokat lecseréli, és ha hiányzik,
visszaveszi a `settings.language_hu` („Magyar”) kulcsot is.

## Új vagy megváltozott szövegek fordítása

```
python i18n-hu/hu_tool.py todo      # todo.json: az új / megváltozott szövegek
#   töltsd ki a "hu" mezőket (megváltozottnál a régi fordítás is ott van: hu_old)
python i18n-hu/hu_tool.py import    # beolvasás a tárolóba
python i18n-hu/hu_tool.py apply     # beírás a yml-ekbe
```

Ha közvetlenül a yml-ekben javítottál magyar szöveget, mentsd vissza a tárolóba:

```
python i18n-hu/hu_tool.py extract
```

## Fordítási szabályok

- Windows-szóhasználat: Lomtár, Fájlkezelő, Ez a gép, Társítás, Tulajdonságok, Parancsikon,
  Gyorsnézet, lap (tab), panel (pane), oldalsáv, polc (shelf), munkaterület.
  Linuxon (`*_trash` kulcsok): Kuka.
- Szám után egyes szám („2 fájl”), ezért a `_one` és `_other` többnyire azonos.
- Idézőjel: „…”; dátum: `2024. 12. 18.`; hónapnevek kisbetűvel.
- A `%{…}` helykitöltők pontosan maradjanak meg; toldalékot ne tegyünk utánuk,
  inkább átfogalmazás vagy „a(z)”.
- Elválasztó kulcsok (`ops.list_separator`, `ops.separator`, `fail.sentence_gap`,
  `confirm.gap`, `settings.reset_names_separator`): a szóközök számítanak.
- `access.*` (menük gyorsbillentyűi): a betűnek benne kell lennie a saját magyar feliratában,
  és egy menün belül nem ismétlődhet (`crates/app/src/explorer/menu/access.rs` tesztjei).
  Ha egy felirat megváltozik, ellenőrizd a betűjét is.

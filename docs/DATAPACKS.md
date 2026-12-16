# Remnants: RPG Mobs: datapacks

What a datapack can change. Entity tags and modifier ids are in [API.md](API.md); config files are in
[CONFIG.md](CONFIG.md).

## Custom titles

Remnants, and Champions or event hunters when `champion_titles` or `events.<event>.hunters.named` is on, get a
generated title such as "Vorimund the Ashen". The title is built from four lists, one pick from each:

```
<first><middle><last> <epithet>
  Vor     i     mund   the Ashen
```

A datapack can add to these lists or replace them. Put one or more JSON files in:

```
data/<namespace>/remnant_titles/<any name>.json
```

Any namespace and file name work; every file in a `remnant_titles` folder is read.

### Format

| Key | Type | Default | What it does |
| --- | --- | --- | --- |
| `replace` | boolean | `false` | `false`: this file's entries are added to the built-in ones. `true`: for each list this file has, the built-in entries are dropped. |
| `first` | list of strings | | Start of the name. |
| `middle` | list of strings | | Joining syllable. `""` is allowed and means none. |
| `last` | list of strings | | End of the name. |
| `epithets` | list of strings | | Added after a space. `""` means no epithet (and no space). |

Every key is optional. A list the file leaves out is not touched, even with `"replace": true`.

Example, `data/mypack/remnant_titles/frost.json`: frost-themed epithets on top of the built-in ones, and a new set of
names that replaces the built-in names.

```json
{
  "replace": true,
  "first": ["Ys", "Hrim", "Skad", "Frey"],
  "middle": ["", "a", "i"],
  "last": ["gar", "vald", "rune", "mir"]
}
```

`data/mypack/remnant_titles/frost_epithets.json`:

```json
{
  "epithets": ["the Frostbound", "the Rimeborn", "of the Long Winter"]
}
```

With both files: names like "Hrimavald the Frostbound" or "Ysmir the Hollow".

### How files combine

- Files are read in order of their id (`namespace:path`).
- For each list: if any file that has the list sets `"replace": true`, the built-in entries are dropped; then the entries
  of every file that has the list are added. So two packs can each add epithets, and one pack can replace the names
  while another adds to them.
- An entry may appear more than once; each copy is one more chance to be picked.
- A list that would end up empty (for example `"replace": true, "middle": []`) keeps the built-in entries. Use `[""]`
  for an empty middle syllable or epithet.
- Mistakes (a file that is not a JSON object, an unknown key, an entry that is not a string) are skipped and logged as
  a warning starting with `Remnant titles:`. They never stop the game from loading.

### When it applies

- The server reads the files when the world starts and again after `/reload` (or when datapacks are turned on or
  off). The log says how many entries each list has.
- Only mobs that get a title after that use the new lists. Mobs that already have a title keep it: the title is
  stored as the mob's name.
- Without any `remnant_titles` file, titles are exactly the built-in ones, the same as before this feature: the same
  mob seed gives the same title.
- Only the server needs the datapack. The title reaches players as the mob's name, so clients (with or without the
  mod) see the same title as the server.
- The spawn message ("A Remnant stirs nearby") and the kill message work the title out again from the mob's seed with
  the current lists. If you change the lists while a titled Remnant is alive, those messages use the new lists.

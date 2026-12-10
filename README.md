# TidyUp

A zero-dependency command-line tool that **cleans up messy folders** (Downloads, Desktop, a camera dump) by sorting files into folders by type or date. Preview first with `--dry-run`, and **undo any run** with one command.

Pure Python standard library. Nothing is ever deleted or overwritten, and nothing leaves your machine.

```
$ tidyup organize ~/Downloads --dry-run
Dry run: 29 file(s) would move. Nothing was changed.

  backup.zip  ->  Archives/backup.zip
  holiday_01.jpg  ->  Images/holiday_01.jpg
  invoice_october.pdf  ->  Documents/invoice_october.pdf
  ...

$ tidyup organize ~/Downloads
Moved 29 file(s):
  Archives/                   3
  Documents/                  5
  Images/                     4
  ...

Run 20261209-222552-01 saved. To undo:  tidyup undo "/home/me/Downloads"

$ tidyup undo ~/Downloads
Restored 29 file(s) from run 20261209-222552-01.
```

## Why you can trust it with your files

- **Dry run:** `--dry-run` shows every move and changes nothing.
- **Never overwrites:** if `Images/photo.jpg` already exists, the new file becomes `photo (1).jpg`.
- **Full undo:** every run is recorded in a `.tidyup/` folder inside the target folder. `tidyup undo` puts each file back and removes the folders it created (only if they are empty).
- **Safe undo:** if you deleted a file since, it is skipped and reported. If a new file now sits at the old spot, the restored file gets a `(1)` name instead of replacing it.
- **Leaves risky files alone:** hidden files, symlinks, subfolders, and unfinished downloads (`.crdownload`, `.part`, `.tmp`, ...) are never touched.
- Only the **top level** of the folder is organized; nothing is searched recursively.

## Install

Requires Python 3.9+.

```bash
git clone https://github.com/<8evu>/tidyup.git
cd tidyup
python -m tidyup --help          # run without installing
# or
pip install .                    # gives you the `tidyup` command
```

## Usage

```bash
tidyup organize FOLDER [--by type|date|type-date] [--dry-run] [--ignore PATTERN]
tidyup undo FOLDER [--run ID] [--dry-run]
tidyup history FOLDER
```

### Sorting modes

| `--by` | Result |
| --- | --- |
| `type` (default) | `Images/`, `Documents/`, `Videos/`, `Archives/`, ... |
| `date` | `2026-10/`, `2026-11/`, ... (by modification month) |
| `type-date` | `Images/2026-10/`, `Documents/2026-11/`, ... |

Categories: Images, Videos, Audio, Documents, Spreadsheets, Presentations, Ebooks, Archives, Code, Installers, Fonts. Anything else goes to `Other/`. The mapping lives in [`tidyup/categories.py`](tidyup/categories.py) if you want to tweak it.

### Skip some files

```bash
tidyup organize ~/Downloads --ignore "*.iso" --ignore "keep_*"
```

### Undo

```bash
tidyup history ~/Downloads                 # list runs
tidyup undo ~/Downloads                    # undo the latest run
tidyup undo ~/Downloads --run 20261209-222552-01
tidyup undo ~/Downloads --dry-run          # preview the undo
```

Exit codes: `0` ok, `1` bad input (e.g. not a folder), `2` some files could not be moved or restored.

## Try it safely

```bash
python samples/make_messy_folder.py messy_demo     # creates 31 placeholder files
python -m tidyup organize messy_demo --dry-run
python -m tidyup organize messy_demo
python -m tidyup undo messy_demo
```

## Project layout

```
tidyup/
  categories.py   extension -> category mapping
  organizer.py    planning, applying and undoing moves
  history.py      run manifests stored in .tidyup/
  cli.py          command-line interface
tests/            unittest suite (27 tests)
samples/          messy-folder generator for trying it out
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## Limitations

- Sorting is by file extension and modification time; contents are not inspected.
- The undo history lives inside the organized folder, so if you delete `.tidyup/` you lose the ability to undo.
- Case-insensitive file systems (default on Windows/macOS) treat `A.jpg` and `a.jpg` as the same name; TidyUp checks for existing files, so nothing is overwritten.

## License

MIT. See [LICENSE](LICENSE).

# File Merger

A small, modern desktop tool to merge many text or CSV files into one — no command line needed. Add your files, set the order, and click **Merge**. It runs the merge in the background so the window never freezes, even with large files or lots of them, and shows a live progress percentage.

Built with Python's standard library (`tkinter`), so there is nothing extra to install.

## Features

- Merge `.txt`, `.csv`, or any files you pick.
- Add files one by one, or add a whole folder at once.
- Reorder files (move up / down) before merging.
- **CSV mode** — keep the first file's header row and stack the rest into one clean table.
- Optional: label each part with its file name, or add a blank line between files.
- Live progress bar with a percentage.
- Background merging with chunked streaming — stays responsive on big-and-many merges.
- Won't overwrite one of your input files by accident.

## Requirements

- [Python 3.8+](https://www.python.org/downloads/) with Tkinter (included in the standard installer on Windows and macOS).

On most Linux systems you may need to install Tkinter separately, for example:

```bash
sudo apt install python3-tk
```

## Run it

Download the repository, then either double-click `File_Merger.pyw`, or run:

```bash
python File_Merger.pyw
```

## How to use

1. Click **Add files** (or **Add folder**) and choose what to merge.
2. Drag the order with **↑ Up** / **↓ Down** if needed.
3. For CSV files with the same columns, tick **CSV mode**.
4. Click **Merge into one file**, choose where to save, and done.

## Build a standalone Windows .exe (optional)

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name "File Merger" File_Merger.pyw
```

The finished `File Merger.exe` will be in the new `dist` folder.

## Notes

- CSV mode assumes all CSV files share the same columns in the same order; it simply drops the first line of each file after the first.

## License

[MIT](LICENSE) © 2026 NH. Unknown

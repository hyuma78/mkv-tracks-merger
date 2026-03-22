# MKV Track Merger

A Python (and PowerShell) script that automates merging video and audio tracks from two separate MKV sources into a single file.

Designed for the common case where you have one release with a better video encode and another with a different audio language — for example, a high-quality x265 BluRay encode with English audio, and a separate release with Italian dubbing.

---

## What it does

Given two folders of MKV episode files (matched automatically by episode code, e.g. `S01E05`), it produces merged files keeping:

| Track | Source | Default |
|---|---|---|
| Video | x265 (primary) | ✅ |
| Audio ENG | x265 (primary) | Off |
| Audio ITA | x264 (secondary) | ✅ On |
| Subtitles ENG | x265 (primary) | Off |
| Subtitles ITA | x264 (secondary) | Off |
| Subtitles ITA forced | x264 (secondary) | ✅ On |
| Chapters / Tags | x265 (primary) | ✅ |

> **Forced subtitles** (used for foreign-language scenes within an Italian-dubbed episode) are automatically detected and set as default so they display without manual activation.

---

## Requirements

- [MKVToolNix](https://mkvtoolnix.download/) installed (`mkvmerge` must be available)
- **Python version:** Python 3.7+ with `tkinter` (included by default in most distributions)
- **PowerShell version:** PowerShell 5.1+ on Windows

---

## Installation

No installation needed. Just download the script and run it.

```bash
git clone https://github.com/yourusername/mkv-track-merger.git
cd mkv-track-merger
```

---

## Usage

### Python (cross-platform — Windows, macOS, Linux)

```bash
python merge_mkv_tracks.py
```

Running without arguments opens a graphical folder picker for each path. You can also pass paths directly:

```bash
python merge_mkv_tracks.py --x265 "/path/to/x265" --x264 "/path/to/x264"
python merge_mkv_tracks.py --x265 "/path/to/x265" --x264 "/path/to/x264" --output "/path/to/output"
```

Add `--dry-run` to preview what the script would do without touching any files:

```bash
python merge_mkv_tracks.py --dry-run
```

---

### PowerShell (Windows only)

```powershell
.\Merge-Episodes.ps1
```

Running without arguments opens the same graphical folder picker. You can also pass paths directly:

```powershell
.\Merge-Episodes.ps1 -FolderX265 "C:\...\x265" -FolderX264 "D:\...\x264"
.\Merge-Episodes.ps1 -FolderX265 "C:\...\x265" -FolderX264 "D:\...\x264" -OutputFolder "E:\...\output"
.\Merge-Episodes.ps1 -FolderX265 "C:\...\x265" -FolderX264 "D:\...\x264" -DryRun
```

> **Note:** On Windows you may need to unblock the script after downloading:
> ```powershell
> Unblock-File -Path ".\Merge-Episodes.ps1"
> ```

---

## How episode matching works

The script extracts the episode code (e.g. `S01E05`) from each filename using a regex pattern. Files from the two folders are then matched by code, regardless of the rest of the filename.

For example, these two files will be correctly matched:

```
Person of Interest (2011) - S02E04 - Triggerman (1080p BluRay x265 RZeroX).mkv
Person of Interest - S02E04 - Il killer.mkv
```

Files with no recognizable episode code in the filename are skipped with a warning.

---

## Output

Merged files are saved in the output folder with `_MERGED` appended to the original x265 filename:

```
Person of Interest (2011) - S02E04 - Triggerman (1080p BluRay x265 RZeroX)_MERGED.mkv
```

The MKV container title (visible in media players like MPV, VLC, Plex) is set to the original x265 filename stem.

If no output folder is specified, a `Merged` subfolder is created inside the x265 folder.

---

## Console output example

```
=== Merge MKV Tracks ===
[INFO]  mkvmerge: C:\Program Files\MKVToolNix\mkvmerge.exe
[INFO]  File x265: 22 | File x264: 21

=== Elaborazione episodi ===

--- S02E04 ---
[INFO]  x265: Person of Interest (2011) - S02E04 - Triggerman (1080p BluRay x265 RZeroX).mkv
[INFO]  x264: Person of Interest - S02E04 - Il killer.mkv
[INFO]  Titolo: Person of Interest (2011) - S02E04 - Triggerman (1080p BluRay x265 RZeroX)
[INFO]    Video          (x265): 0
[INFO]    Audio ENG      (x265): 1 [default OFF]
[INFO]    Sub ENG        (x265): 4 [default OFF]
[INFO]    Audio ITA      (x264): 1 [default ON]
[INFO]    Sub ITA        (x264): 4 [default OFF]
[INFO]    Sub ITA forced (x264): nessuno [default ON]
[INFO]  Elaborazione in corso...
[OK]    [S02E04] OK -> Person of Interest (2011) - S02E04 - Triggerman (1080p BluRay x265 RZeroX)_MERGED.mkv

=== Riepilogo ===
[OK]    Completati: 21
[WARN]  Saltati:    1
[INFO]  Output in: C:\...\Merged
```

---

## Notes

- The script reads only language tags embedded in the MKV tracks. If a track has an `und` (undefined) language tag instead of `eng` or `ita`, it will not be picked up. You can verify track tags with `mkvmerge --identify yourfile.mkv`.
- Both scripts call `mkvmerge` as an external process — no MKVToolNix library bindings are used, so any version of MKVToolNix that supports `--identification-format json` (v9.0+) should work.
- Exit code `1` from mkvmerge is treated as success (it indicates warnings, not errors).

---

## License

MIT

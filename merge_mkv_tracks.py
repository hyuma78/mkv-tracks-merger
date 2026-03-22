#!/usr/bin/env python3
# ==============================================================================
# merge_mkv_tracks.py
#
# Unisce episodi da due torrent MKV:
#   - Cartella A (x265): video + audio ENG + sottotitoli ENG + capitoli/tag
#   - Cartella B (x264): audio ITA + sottotitoli ITA
#
# Audio predefinito: ITA
# Sottotitoli: tutti OFF tranne forced ITA (sempre ON)
#
# Requisiti:
#   - Python 3.7+
#   - MKVToolNix installato (mkvmerge nel PATH oppure nei percorsi standard)
#
# Uso:
#   python merge_mkv_tracks.py
#   python merge_mkv_tracks.py --x265 "/path/x265" --x264 "/path/x264"
#   python merge_mkv_tracks.py --x265 "..." --x264 "..." --output "..."
#   python merge_mkv_tracks.py --dry-run
# ==============================================================================

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import platform
from pathlib import Path

# Tkinter per il selettore cartelle grafico (incluso in Python)
try:
    import tkinter as tk
    from tkinter import filedialog, messagebox
    HAS_TKINTER = True
except ImportError:
    HAS_TKINTER = False


# ------------------------------------------------------------------------------
# Colori ANSI per la console
# ------------------------------------------------------------------------------
class C:
    RESET  = "\033[0m"
    CYAN   = "\033[96m"
    GREEN  = "\033[92m"
    YELLOW = "\033[93m"
    RED    = "\033[91m"
    WHITE  = "\033[97m"
    MAGENTA= "\033[95m"

def _supports_color():
    if platform.system() == "Windows":
        # Windows 10+ supporta ANSI se il terminale lo permette
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
            return True
        except Exception:
            return False
    return True

USE_COLOR = _supports_color()

def colored(text, color):
    if USE_COLOR:
        return f"{color}{text}{C.RESET}"
    return text

def log_info(msg):  print(colored(f"[INFO]  {msg}", C.CYAN))
def log_ok(msg):    print(colored(f"[OK]    {msg}", C.GREEN))
def log_warn(msg):  print(colored(f"[WARN]  {msg}", C.YELLOW))
def log_err(msg):   print(colored(f"[ERROR] {msg}", C.RED))
def log_title(msg): print(colored(f"\n=== {msg} ===", C.MAGENTA))


# ------------------------------------------------------------------------------
# Selettore cartella grafico (tkinter)
# ------------------------------------------------------------------------------
def select_folder(title: str) -> str | None:
    if not HAS_TKINTER:
        return None
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    folder = filedialog.askdirectory(title=title)
    root.destroy()
    return folder if folder else None


# ------------------------------------------------------------------------------
# Trova mkvmerge
# ------------------------------------------------------------------------------
def find_mkvmerge() -> str | None:
    # Prima prova nel PATH
    found = shutil.which("mkvmerge")
    if found:
        return found

    # Percorsi standard per OS
    if platform.system() == "Windows":
        candidates = [
            r"C:\Program Files\MKVToolNix\mkvmerge.exe",
            r"C:\Program Files (x86)\MKVToolNix\mkvmerge.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\MKVToolNix\mkvmerge.exe"),
        ]
    elif platform.system() == "Darwin":
        candidates = [
            "/usr/local/bin/mkvmerge",
            "/opt/homebrew/bin/mkvmerge",
            "/Applications/MKVToolNix.app/Contents/MacOS/mkvmerge",
        ]
    else:
        candidates = [
            "/usr/bin/mkvmerge",
            "/usr/local/bin/mkvmerge",
            "/snap/bin/mkvmerge",
        ]

    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


# ------------------------------------------------------------------------------
# Estrai codice episodio (es. S01E05) dal nome file
# ------------------------------------------------------------------------------
def get_episode_code(filename: str) -> str | None:
    match = re.search(r'(S\d{1,2}E\d{1,2}(?:E\d{1,2})?)', filename, re.IGNORECASE)
    return match.group(1).upper() if match else None


# ------------------------------------------------------------------------------
# Leggi e filtra tracce da un file MKV
# Restituisce lista di dict: {id, forced, lang}
# ------------------------------------------------------------------------------
def get_filtered_tracks(filepath: str, mkvmerge: str, track_type: str, languages: list[str]) -> list[dict]:
    try:
        result = subprocess.run(
            [mkvmerge, "--identify", "--identification-format", "json", filepath],
            capture_output=True, text=True
        )
        if result.returncode != 0:
            log_warn(f"Impossibile analizzare: {filepath}")
            return []

        data = json.loads(result.stdout)
    except Exception as e:
        log_warn(f"Errore parsing JSON per {filepath}: {e}")
        return []

    tracks = []
    for t in data.get("tracks", []):
        if t.get("type") != track_type:
            continue

        lang = t.get("properties", {}).get("language") or "und"

        if languages and lang not in languages:
            continue

        forced = bool(t.get("properties", {}).get("forced_track", False))

        tracks.append({
            "id":     int(t["id"]),
            "forced": forced,
            "lang":   lang,
        })

    return tracks


# ------------------------------------------------------------------------------
# MAIN
# ------------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(
        description="Unisce tracce MKV da due sorgenti (x265 + x264) in un unico file."
    )
    parser.add_argument("--x265",    default="", help="Cartella con i file x265 (video + audio ENG)")
    parser.add_argument("--x264",    default="", help="Cartella con i file x264 (audio ITA)")
    parser.add_argument("--output",  default="", help="Cartella output (default: sottocartella Merged in x265)")
    parser.add_argument("--dry-run", action="store_true", help="Simula senza modificare nulla")
    args = parser.parse_args()

    log_title("Merge MKV Tracks")

    # Selettore cartelle
    folder_x265 = args.x265
    folder_x264 = args.x264
    output_folder = args.output

    if not folder_x265:
        log_info("Seleziona la cartella con i file x265 (video + audio ENG)...")
        folder_x265 = select_folder("Seleziona cartella x265 (video + audio ENG)")
        if not folder_x265:
            log_err("Nessuna cartella x265 selezionata. Uscita.")
            sys.exit(1)

    if not folder_x264:
        log_info("Seleziona la cartella con i file x264 (audio ITA)...")
        folder_x264 = select_folder("Seleziona cartella x264 (audio ITA)")
        if not folder_x264:
            log_err("Nessuna cartella x264 selezionata. Uscita.")
            sys.exit(1)

    if not output_folder:
        log_info("Seleziona la cartella OUTPUT (Annulla = sottocartella Merged automatica)...")
        picked = select_folder("Seleziona cartella OUTPUT (Annulla = Merged automatica)")
        output_folder = picked if picked else str(Path(folder_x265) / "Merged")
        log_info(f"Cartella output: {output_folder}")

    # Validazioni
    if not os.path.isdir(folder_x265):
        log_err(f"Cartella x265 non trovata: {folder_x265}"); sys.exit(1)
    if not os.path.isdir(folder_x264):
        log_err(f"Cartella x264 non trovata: {folder_x264}"); sys.exit(1)

    mkvmerge = find_mkvmerge()
    if not mkvmerge:
        log_err("mkvmerge non trovato. Installa MKVToolNix da https://mkvtoolnix.download/")
        sys.exit(1)
    log_info(f"mkvmerge: {mkvmerge}")

    if not os.path.isdir(output_folder) and not args.dry_run:
        os.makedirs(output_folder)
        log_info(f"Cartella output creata: {output_folder}")

    # Raccogli file MKV
    files_x265 = sorted(Path(folder_x265).glob("*.mkv"))
    files_x264 = sorted(Path(folder_x264).glob("*.mkv"))
    log_info(f"File x265: {len(files_x265)} | File x264: {len(files_x264)}")

    # Dizionario x264: codice episodio -> percorso
    dict_x264 = {}
    for f in files_x264:
        code = get_episode_code(f.name)
        if code:
            dict_x264[code] = str(f)

    count_ok = count_skip = count_err = 0

    log_title("Elaborazione episodi")

    for f265 in files_x265:
        code = get_episode_code(f265.name)
        if not code:
            log_warn(f"Salto (no codice episodio): {f265.name}")
            count_skip += 1
            continue

        if code not in dict_x264:
            log_warn(f"[{code}] Nessun file x264 corrispondente - salto")
            count_skip += 1
            continue

        file264     = dict_x264[code]
        output_file = str(Path(output_folder) / (f265.stem + "_MERGED.mkv"))
        mkv_title   = f265.stem

        print(colored(f"\n--- {code} ---", C.WHITE))
        log_info(f"x265: {f265.name}")
        log_info(f"x264: {Path(file264).name}")
        log_info(f"Titolo: {mkv_title}")

        # Leggi tracce
        video_tracks   = get_filtered_tracks(str(f265), mkvmerge, "video",     [])
        audio_eng      = get_filtered_tracks(str(f265), mkvmerge, "audio",     ["eng"])
        sub_eng        = get_filtered_tracks(str(f265), mkvmerge, "subtitles", ["eng"])
        audio_ita      = get_filtered_tracks(file264,   mkvmerge, "audio",     ["ita"])
        sub_ita        = get_filtered_tracks(file264,   mkvmerge, "subtitles", ["ita"])

        sub_ita_forced = [t for t in sub_ita if t["forced"]]
        sub_ita_normal = [t for t in sub_ita if not t["forced"]]

        def ids_str(lst): return ",".join(str(t["id"]) for t in lst) if lst else "nessuno"

        log_info(f"  Video          (x265): {ids_str(video_tracks)}")
        log_info(f"  Audio ENG      (x265): {ids_str(audio_eng)} [default OFF]")
        log_info(f"  Sub ENG        (x265): {ids_str(sub_eng)} [default OFF]")
        log_info(f"  Audio ITA      (x264): {ids_str(audio_ita)} [default ON]")
        log_info(f"  Sub ITA        (x264): {ids_str(sub_ita_normal)} [default OFF]")
        log_info(f"  Sub ITA forced (x264): {ids_str(sub_ita_forced)} [default ON]")

        if not video_tracks:
            log_err(f"[{code}] Nessuna traccia video nell'x265 - salto")
            count_err += 1
            continue

        # Costruisci argomenti mkvmerge
        a = [mkvmerge, "-o", output_file, "--title", mkv_title]

        # === x265: video ===
        a += ["--video-tracks", ",".join(str(t["id"]) for t in video_tracks)]

        # === x265: audio ENG (default OFF) ===
        if audio_eng:
            a += ["--audio-tracks", ",".join(str(t["id"]) for t in audio_eng)]
            for t in audio_eng:
                a += ["--default-track-flag", f"{t['id']}:0"]
        else:
            a += ["--no-audio"]
            log_warn(f"[{code}] Nessun audio ENG nell'x265")

        # === x265: sub ENG (default OFF) ===
        if sub_eng:
            a += ["--subtitle-tracks", ",".join(str(t["id"]) for t in sub_eng)]
            for t in sub_eng:
                a += ["--default-track-flag", f"{t['id']}:0"]
        else:
            a += ["--no-subtitles"]

        # Capitoli/tag/allegati dall'x265 (inclusi per default)
        a += [str(f265)]

        # === x264: no video, no cap/tag/attach ===
        a += ["--no-video", "--no-chapters", "--no-global-tags", "--no-attachments"]

        # === x264: audio ITA (primo = default ON) ===
        if audio_ita:
            a += ["--audio-tracks", ",".join(str(t["id"]) for t in audio_ita)]
            for i, t in enumerate(audio_ita):
                a += ["--default-track-flag", f"{t['id']}:{'1' if i == 0 else '0'}"]
        else:
            a += ["--no-audio"]
            log_warn(f"[{code}] Nessun audio ITA nell'x264")

        # === x264: sub ITA ===
        if sub_ita:
            all_sub_ids = [str(t["id"]) for t in sub_ita_forced] + [str(t["id"]) for t in sub_ita_normal]
            a += ["--subtitle-tracks", ",".join(all_sub_ids)]
            for t in sub_ita_forced:
                a += ["--default-track-flag",  f"{t['id']}:1"]
                a += ["--forced-display-flag",  f"{t['id']}:1"]
            for t in sub_ita_normal:
                a += ["--default-track-flag", f"{t['id']}:0"]
        else:
            a += ["--no-subtitles"]
            log_warn(f"[{code}] Nessun sub ITA nell'x264")

        a += [file264]

        if args.dry_run:
            log_warn(f"[DRY RUN] {' '.join(a)}")
            count_ok += 1
            continue

        log_info("Elaborazione in corso...")
        result = subprocess.run(a)

        if result.returncode in (0, 1):
            log_ok(f"[{code}] OK -> {Path(output_file).name}")
            count_ok += 1
        else:
            log_err(f"[{code}] Errore mkvmerge (codice {result.returncode})")
            count_err += 1

    # Riepilogo
    log_title("Riepilogo")
    log_ok(f"Completati: {count_ok}")
    if count_skip: log_warn(f"Saltati:    {count_skip}")
    if count_err:  log_err(f"Errori:     {count_err}")
    log_info(f"Output in: {output_folder}")

    input("\nPremi Invio per chiudere...")


if __name__ == "__main__":
    main()

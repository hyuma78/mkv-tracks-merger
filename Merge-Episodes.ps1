# ==============================================================================
# Merge-Episodes.ps1
# Unisce episodi da due torrent MKV:
#   - Cartella A (x265): video + audio ENG + sottotitoli ENG + capitoli/tag
#   - Cartella B (x264): audio ITA + sottotitoli ITA
# Audio predefinito: ITA | Sub: tutti OFF tranne forced ITA
# ==============================================================================

param(
    [string]$FolderX265 = "",
    [string]$FolderX264 = "",
    [string]$OutputFolder = "",
    [switch]$DryRun
)

function Write-Info  { param($msg) Write-Host "[INFO]  $msg" -ForegroundColor Cyan }
function Write-Ok    { param($msg) Write-Host "[OK]    $msg" -ForegroundColor Green }
function Write-Warn  { param($msg) Write-Host "[WARN]  $msg" -ForegroundColor Yellow }
function Write-Err   { param($msg) Write-Host "[ERROR] $msg" -ForegroundColor Red }
function Write-Title { param($msg) Write-Host "`n=== $msg ===" -ForegroundColor Magenta }

function Select-Folder {
    param([string]$Description)
    Add-Type -AssemblyName System.Windows.Forms | Out-Null
    $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
    $dialog.Description = $Description
    $dialog.ShowNewFolderButton = $true
    $dialog.RootFolder = [System.Environment+SpecialFolder]::MyComputer
    $form = New-Object System.Windows.Forms.Form
    $form.TopMost = $true; $form.ShowInTaskbar = $false; $form.WindowState = 'Minimized'
    $form.Show(); $form.Focus() | Out-Null
    $result = $dialog.ShowDialog($form)
    $form.Close()
    if ($result -eq [System.Windows.Forms.DialogResult]::OK) { return $dialog.SelectedPath }
    return $null
}

function Find-MkvMerge {
    $found = Get-Command mkvmerge -ErrorAction SilentlyContinue
    if ($found) { return $found.Source }
    foreach ($c in @(
        "$env:ProgramFiles\MKVToolNix\mkvmerge.exe",
        "${env:ProgramFiles(x86)}\MKVToolNix\mkvmerge.exe",
        "$env:LOCALAPPDATA\Programs\MKVToolNix\mkvmerge.exe"
    )) { if (Test-Path $c) { return $c } }
    return $null
}

function Get-EpisodeCode {
    param([string]$Filename)
    if ($Filename -match '(S\d{1,2}E\d{1,2}(?:E\d{1,2})?)') { return $Matches[1].ToUpper() }
    return $null
}

# Restituisce oggetti traccia filtrati per tipo e lingua
# Ogni oggetto ha: Id (int), Forced (bool), Lang (string)
function Get-FilteredTracks {
    param([string]$FilePath, [string]$MkvMerge, [string]$TrackType, [string[]]$Languages)

    $jsonRaw = & $MkvMerge --identify --identification-format json $FilePath 2>$null
    if ($LASTEXITCODE -ne 0) { return @() }

    $parsed = $jsonRaw | ConvertFrom-Json
    $result = [System.Collections.Generic.List[object]]::new()

    foreach ($t in $parsed.tracks) {
        if ($t.type -ne $TrackType) { continue }

        $lang = "und"
        if ($t.properties.language -and $t.properties.language -ne "") {
            $lang = $t.properties.language
        }

        if ($Languages -and $Languages.Count -gt 0) {
            if ($lang -notin $Languages) { continue }
        }

        $forced = $false
        try {
            if ($null -ne $t.properties.forced_track) {
                $forced = [bool]$t.properties.forced_track
            }
        } catch {}

        $result.Add([PSCustomObject]@{
            Id     = [int]$t.id
            Forced = $forced
            Lang   = $lang
        })
    }
    return $result.ToArray()
}

# ------------------------------------------------------------------------------
# MAIN
# ------------------------------------------------------------------------------
Write-Title "Merge-Episodes - Unione tracce MKV"

if ($FolderX265 -eq "") {
    Write-Info "Seleziona la cartella con i file x265 (video + audio ENG)..."
    $FolderX265 = Select-Folder -Description "Seleziona cartella x265 (video + audio ENG)"
    if (-not $FolderX265) { Write-Err "Nessuna cartella x265 selezionata. Uscita."; exit 1 }
}
if ($FolderX264 -eq "") {
    Write-Info "Seleziona la cartella con i file x264 (audio ITA)..."
    $FolderX264 = Select-Folder -Description "Seleziona cartella x264 (audio ITA)"
    if (-not $FolderX264) { Write-Err "Nessuna cartella x264 selezionata. Uscita."; exit 1 }
}
if ($OutputFolder -eq "") {
    Write-Info "Seleziona la cartella OUTPUT (Annulla = sottocartella Merged automatica)..."
    $picked = Select-Folder -Description "Seleziona cartella OUTPUT (Annulla = Merged automatica)"
    $OutputFolder = if ($picked) { $picked } else { Join-Path $FolderX265 "Merged" }
    Write-Info "Cartella output: $OutputFolder"
}

if (-not (Test-Path $FolderX265)) { Write-Err "Cartella x265 non trovata: $FolderX265"; exit 1 }
if (-not (Test-Path $FolderX264)) { Write-Err "Cartella x264 non trovata: $FolderX264"; exit 1 }

$mkvmerge = Find-MkvMerge
if (-not $mkvmerge) { Write-Err "mkvmerge non trovato. Installa MKVToolNix."; exit 1 }
Write-Info "mkvmerge: $mkvmerge"

if (-not (Test-Path $OutputFolder) -and -not $DryRun) {
    New-Item -ItemType Directory -Path $OutputFolder | Out-Null
}

$filesX265 = @(Get-ChildItem -Path $FolderX265 -Filter "*.mkv" | Sort-Object Name)
$filesX264 = @(Get-ChildItem -Path $FolderX264 -Filter "*.mkv" | Sort-Object Name)
Write-Info "File x265: $($filesX265.Count) | File x264: $($filesX264.Count)"

$dictX264 = @{}
foreach ($f in $filesX264) {
    $c = Get-EpisodeCode $f.Name
    if ($c) { $dictX264[$c] = $f.FullName }
}

$countOk = 0; $countSkip = 0; $countErr = 0

Write-Title "Elaborazione episodi"

foreach ($f265 in $filesX265) {
    $code = Get-EpisodeCode $f265.Name
    if (-not $code) { Write-Warn "Salto (no codice): $($f265.Name)"; $countSkip++; continue }
    if (-not $dictX264.ContainsKey($code)) { Write-Warn "[$code] Nessun x264 corrispondente - salto"; $countSkip++; continue }

    $file264    = $dictX264[$code]
    $outputFile = Join-Path $OutputFolder ($f265.BaseName + "_MERGED.mkv")

    Write-Host "`n--- $code ---" -ForegroundColor White
    Write-Info "x265: $($f265.Name)"
    Write-Info "x264: $(Split-Path $file264 -Leaf)"

    # Leggi tracce
    $videoTracks  = @(Get-FilteredTracks -FilePath $f265.FullName -MkvMerge $mkvmerge -TrackType "video"     -Languages @())
    $audioEng     = @(Get-FilteredTracks -FilePath $f265.FullName -MkvMerge $mkvmerge -TrackType "audio"     -Languages @("eng"))
    $subEng       = @(Get-FilteredTracks -FilePath $f265.FullName -MkvMerge $mkvmerge -TrackType "subtitles" -Languages @("eng"))
    $audioIta     = @(Get-FilteredTracks -FilePath $file264       -MkvMerge $mkvmerge -TrackType "audio"     -Languages @("ita"))
    $subIta       = @(Get-FilteredTracks -FilePath $file264       -MkvMerge $mkvmerge -TrackType "subtitles" -Languages @("ita"))

    $subItaForced = @($subIta | Where-Object { $_.Forced -eq $true })
    $subItaNormal = @($subIta | Where-Object { $_.Forced -eq $false })

    Write-Info "  Video          (x265): $(if($videoTracks.Count){($videoTracks|%{$_.Id}) -join ','}else{'nessuno'})"
    Write-Info "  Audio ENG      (x265): $(if($audioEng.Count){($audioEng|%{$_.Id}) -join ','}else{'nessuno'}) [default OFF]"
    Write-Info "  Sub ENG        (x265): $(if($subEng.Count){($subEng|%{$_.Id}) -join ','}else{'nessuno'}) [default OFF]"
    Write-Info "  Audio ITA      (x264): $(if($audioIta.Count){($audioIta|%{$_.Id}) -join ','}else{'nessuno'}) [default ON]"
    Write-Info "  Sub ITA        (x264): $(if($subItaNormal.Count){($subItaNormal|%{$_.Id}) -join ','}else{'nessuno'}) [default OFF]"
    Write-Info "  Sub ITA forced (x264): $(if($subItaForced.Count){($subItaForced|%{$_.Id}) -join ','}else{'nessuno'}) [default ON]"

    if ($videoTracks.Count -eq 0) { Write-Err "[$code] Nessun video - salto"; $countErr++; continue }

    # Costruisci argomenti
    $a = [System.Collections.Generic.List[string]]::new()
    $a.Add("-o"); $a.Add($outputFile)
    $a.Add("--title"); $a.Add($f265.BaseName)

    # === x265: video ===
    $a.Add("--video-tracks"); $a.Add(($videoTracks | ForEach-Object { $_.Id }) -join ',')

    # === x265: audio ENG (default OFF) ===
    if ($audioEng.Count -gt 0) {
        $a.Add("--audio-tracks"); $a.Add(($audioEng | ForEach-Object { $_.Id }) -join ',')
        foreach ($t in $audioEng) { $a.Add("--default-track-flag"); $a.Add("$($t.Id):0") }
    } else {
        $a.Add("--no-audio")
        Write-Warn "[$code] Nessun audio ENG nell'x265"
    }

    # === x265: sub ENG (default OFF) ===
    if ($subEng.Count -gt 0) {
        $a.Add("--subtitle-tracks"); $a.Add(($subEng | ForEach-Object { $_.Id }) -join ',')
        foreach ($t in $subEng) { $a.Add("--default-track-flag"); $a.Add("$($t.Id):0") }
    } else {
        $a.Add("--no-subtitles")
    }

    # Capitoli/tag/allegati dall'x265 (default)
    $a.Add($f265.FullName)

    # === x264: no video, no cap/tag/attach ===
    $a.Add("--no-video"); $a.Add("--no-chapters"); $a.Add("--no-global-tags"); $a.Add("--no-attachments")

    # === x264: audio ITA (primo = default ON) ===
    if ($audioIta.Count -gt 0) {
        $a.Add("--audio-tracks"); $a.Add(($audioIta | ForEach-Object { $_.Id }) -join ',')
        $first = $true
        foreach ($t in $audioIta) {
            $a.Add("--default-track-flag"); $a.Add("$($t.Id):$(if($first){'1'}else{'0'})")
            $first = $false
        }
    } else {
        $a.Add("--no-audio")
        Write-Warn "[$code] Nessun audio ITA nell'x264"
    }

    # === x264: sub ITA ===
    if ($subIta.Count -gt 0) {
        # Costruisci lista ID sicura (no virgole iniziali)
        $subIds = [System.Collections.Generic.List[string]]::new()
        foreach ($t in $subItaForced) { $subIds.Add([string]$t.Id) }
        foreach ($t in $subItaNormal) { $subIds.Add([string]$t.Id) }

        $a.Add("--subtitle-tracks"); $a.Add($subIds -join ',')

        foreach ($t in $subItaForced) {
            $a.Add("--default-track-flag");  $a.Add("$($t.Id):1")
            $a.Add("--forced-display-flag"); $a.Add("$($t.Id):1")
        }
        foreach ($t in $subItaNormal) {
            $a.Add("--default-track-flag"); $a.Add("$($t.Id):0")
        }
    } else {
        $a.Add("--no-subtitles")
        Write-Warn "[$code] Nessun sub ITA nell'x264"
    }

    $a.Add($file264)

    if ($DryRun) {
        Write-Warn "[DRY RUN] mkvmerge $($a -join ' ')"
        $countOk++; continue
    }

    Write-Info "Elaborazione in corso..."
    & $mkvmerge $a.ToArray()

    if ($LASTEXITCODE -eq 0 -or $LASTEXITCODE -eq 1) {
        Write-Ok "[$code] OK -> $(Split-Path $outputFile -Leaf)"
        $countOk++
    } else {
        Write-Err "[$code] Errore mkvmerge (codice $LASTEXITCODE)"
        $countErr++
    }
}

Write-Title "Riepilogo"
Write-Ok "Completati: $countOk"
if ($countSkip -gt 0) { Write-Warn "Saltati:    $countSkip" }
if ($countErr  -gt 0) { Write-Err  "Errori:     $countErr" }
Write-Info "Output in: $OutputFolder"

Write-Host "`nPremi un tasto per chiudere..." -ForegroundColor Gray
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")

# NSBOT console branding — matches ns-3.01.py Discord palette (truecolor where supported).
# Phases: Banner | PipHeader | PipDone | Launch
param(
    [Parameter(Position = 0)]
    [ValidateSet("Banner", "PipHeader", "PipDone", "Launch", "ExitError")]
    [string] $Phase = "Banner"
)

$ErrorActionPreference = "SilentlyContinue"

function Get-NsbotEsc {
    @{
        Reset   = "$([char]27)[0m"
        BgFg    = "$([char]27)[48;2;54;57;63m$([char]27)[38;2;220;221;222m"
        Muted   = "$([char]27)[48;2;54;57;63m$([char]27)[38;2;142;146;151m"
        Accent  = "$([char]27)[48;2;54;57;63m$([char]27)[38;2;88;101;242m"
        Bright  = "$([char]27)[48;2;54;57;63m$([char]27)[38;2;255;255;255m"
        Green   = "$([char]27)[48;2;54;57;63m$([char]27)[38;2;67;181;129m"
        OscBg   = "$([char]27)]11;#36393F$([char]27)\"
    }
}

function Write-NsbotLine {
    param([string]$Text, [string]$Style = "Fg")
    $e = Get-NsbotEsc
    $p = switch ($Style) {
        "Muted" { $e.Muted }
        "Accent" { $e.Accent }
        "Bright" { $e.Bright }
        "Green" { $e.Green }
        Default { $e.BgFg }
    }
    Write-Host ("{0}{1}{2}" -f $p, $Text, $e.Reset)
}

function Show-NsbotBanner {
    $e = Get-NsbotEsc
    try {
        chcp 65001 | Out-Null
        [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()
        [Console]::InputEncoding = [System.Text.UTF8Encoding]::new()
    } catch {}

    # Same host tint as Python _terminal_emit_discord_background (Windows Terminal / ConPTY).
    try {
        [Console]::Write($e.OscBg)
    } catch {}

    try {
        $raw = $Host.UI.RawUI
        $raw.BackgroundColor = [ConsoleColor]::DarkGray
        $raw.ForegroundColor = [ConsoleColor]::Gray
        Clear-Host
    } catch {}

    $Host.UI.RawUI.WindowTitle = "NSBOT-4.1 — launcher"

    $inner = 62
    $rule = "─" * $inner
    Write-NsbotLine ("  ╭{0}╮" -f $rule) "Muted"
    Write-NsbotLine ("  │{0}│" -f (" NSBOT-4.1 ".PadRight($inner))) "Accent"
    Write-NsbotLine ("  │{0}│" -f (" Endless Online Recharged · trainer ".PadRight($inner))) "Muted"
    Write-NsbotLine ("  ╰{0}╯" -f $rule) "Muted"
    Write-Host ""

    $ascii = @'
       ██████╗ ███████╗██████╗  █████╗ ██████╗  ██████╗ ████████╗
       ██╔══██╗██╔════╝██╔══██╗██╔══██╗██╔══██╗██╔═══██╗╚══██╔══╝
       ██████╔╝█████╗  ██████╔╝███████║██████╔╝██║   ██║   ██║
       ██╔══██╗██╔══╝  ██╔══██╗██╔══██║██╔══██╗██║   ██║   ██║
       ██║  ██║███████╗██║  ██║██║  ██║██║  ██║╚██████╔╝   ██║
       ╚═╝  ╚═╝╚══════╝╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝ ╚═════╝    ╚═╝
'@
    foreach ($line in ($ascii -split "`n")) {
        if ($line.Trim().Length -gt 0) {
            Write-NsbotLine $line "Bright"
        }
    }
    Write-NsbotLine "       *===================================================*" "Muted"
    Write-NsbotLine "       *     NSBOT-4.1  ·  Endless Online client v0.50    *" "Bright"
    Write-NsbotLine "       *===================================================*" "Muted"
    Write-Host ""
    Write-NsbotLine ("  {0}  Python 3.11  ·  pip (first run only)" -f [char]0x25B6) "Green"
    Write-NsbotLine "  ────────────────────────────────────────────────────────────" "Muted"
    Write-Host ""
}

switch ($Phase) {
    "Banner" { Show-NsbotBanner }
    "PipHeader" {
        $e = Get-NsbotEsc
        try { [Console]::Write($e.OscBg) } catch {}
        Write-NsbotLine "  [ SETUP ]  Resolving requirements.txt (install if missing — no forced upgrades) …" "Accent"
        Write-Host ""
    }
    "PipDone" {
        Write-NsbotLine "  [ SETUP ]  Dependencies stamped — next runs skip pip unless you delete config\.nsbot_deps_ok" "Green"
        Write-Host ""
    }
    "Launch" {
        Write-NsbotLine "  [ RUN   ]  Starting ns-3.01.py …" "Bright"
        Write-NsbotLine "  ────────────────────────────────────────────────────────────" "Muted"
        Write-Host ""
    }
    "ExitError" {
        Write-NsbotLine "  [ ERROR ]  Fix the message above, then run Start-NSBOT.bat again." "Muted"
        Write-Host ""
    }
}

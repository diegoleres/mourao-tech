<#
.SYNOPSIS
    Assina digitalmente o executavel do Mourao Tech (SHA-256 + timestamp RFC 3161) e valida a assinatura.

.DESCRIPTION
    Requer signtool.exe (Windows SDK). Escolha UMA das formas de certificado:
      -Subject "Nome do certificado"   -> certificado instalado no repositorio do usuario (token/HSM ou cert instalado)
      -Thumbprint "ABCD..."            -> certificado instalado, por thumbprint SHA-1
      -Pfx arquivo.pfx -Password ...   -> arquivo PFX (teste, autoassinado ou exportado)

.EXEMPLO
    .\tools\sign_exe.ps1 -Subject "Mourao Tech"
    .\tools\sign_exe.ps1 -Thumbprint "0123456789ABCDEF0123456789ABCDEF01234567"
    .\tools\sign_exe.ps1 -Pfx C:\cert\mourao.pfx -Password (Read-Host -AsSecureString)

.NOTES
    Instale o signtool com o Windows SDK, por exemplo:
      winget install Microsoft.WindowsSDK.10.0.26100
    (ou Visual Studio Build Tools com o componente "Windows SDK").
#>
param(
    [string]$Exe = (Join-Path $PSScriptRoot "..\dist\Mourao Tech.exe"),
    [string]$Subject,
    [string]$Thumbprint,
    [string]$Pfx,
    [System.Security.SecureString]$Password,
    [string]$Timestamp = "http://timestamp.digicert.com",
    [string]$Description = "Mourao Tech - Otimizador de PC e Jogos"
)

$ErrorActionPreference = "Stop"

function Find-SignTool {
    $cmd = Get-Command signtool.exe -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $roots = @(
        (Join-Path ${env:ProgramFiles(x86)} "Windows Kits\10\bin"),
        (Join-Path $env:ProgramFiles "Windows Kits\10\bin")
    )
    foreach ($root in $roots) {
        if ($root -and (Test-Path -LiteralPath $root)) {
            $hit = Get-ChildItem -LiteralPath $root -Recurse -Filter signtool.exe -ErrorAction SilentlyContinue |
                Where-Object { $_.FullName -match '\\x64\\' } |
                Sort-Object FullName -Descending | Select-Object -First 1
            if ($hit) { return $hit.FullName }
        }
    }
    return $null
}

$signtool = Find-SignTool
if (-not $signtool) {
    Write-Host "signtool.exe nao encontrado. Instale o Windows SDK (ex.: winget install Microsoft.WindowsSDK.10.0.26100) e tente de novo." -ForegroundColor Red
    exit 2
}
if (-not (Test-Path -LiteralPath $Exe)) {
    Write-Host "Executavel nao encontrado: $Exe" -ForegroundColor Red
    exit 2
}

$signArgs = @("sign", "/fd", "SHA256", "/td", "SHA256", "/tr", $Timestamp, "/d", $Description)
if ($Pfx) {
    if (-not $Password) {
        Write-Host "Para -Pfx informe tambem -Password (ex.: -Password (Read-Host -AsSecureString))." -ForegroundColor Red
        exit 2
    }
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Password)
    try { $plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
    $signArgs += @("/f", $Pfx, "/p", $plain)
} elseif ($Thumbprint) {
    $signArgs += @("/sha1", $Thumbprint)
} elseif ($Subject) {
    $signArgs += @("/n", $Subject)
} else {
    Write-Host "Informe -Subject, -Thumbprint ou -Pfx (com -Password) para escolher o certificado." -ForegroundColor Red
    exit 2
}
$signArgs += $Exe

Write-Host ("Assinando: " + $Exe)
& $signtool @signArgs
if ($LASTEXITCODE -ne 0) {
    Write-Host "Falha ao assinar (codigo $LASTEXITCODE)." -ForegroundColor Red
    exit $LASTEXITCODE
}

& $signtool verify /pa /v $Exe
if ($LASTEXITCODE -ne 0) {
    Write-Host "AVISO: assinatura criada, mas a verificacao /pa falhou (cadeia de confianca ou timestamp)." -ForegroundColor Yellow
    exit $LASTEXITCODE
}
Write-Host "OK: executavel assinado e verificado." -ForegroundColor Green

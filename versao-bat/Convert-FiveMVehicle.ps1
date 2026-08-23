[CmdletBinding()]
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string] $Source,

    [Parameter(Position = 1)]
    [string] $OutputDirectory = (Join-Path (Get-Location) 'converted'),

    [string] $Name,

    [switch] $Force
)

$ErrorActionPreference = 'Stop'

function Write-ConverterProgress {
    param(
        [int] $Percent,
        [string] $Status
    )

    $width = 36
    $filled = [Math]::Floor($width * ([Math]::Min(100, [Math]::Max(0, $Percent)) / 100))
    $empty = $width - $filled
    $bar = ('#' * $filled) + ('-' * $empty)
    Write-Host ("`r[{0}] {1,3}%  {2,-32}" -f $bar, $Percent, $Status) -NoNewline -ForegroundColor Cyan
    if ($Percent -ge 100) {
        Write-Host
    }
}

function Expand-RpfVehicleFiles {
    param(
        [string] $RpfPath,
        [string] $Destination
    )

    $extractor = Join-Path $PSScriptRoot 'extract_rpf.py'
    $python = Get-Command 'python.exe' -ErrorAction SilentlyContinue
    if (-not $python) {
        throw 'Python 3 nao foi encontrado no PATH.'
    }
    New-Item -ItemType Directory -Force -Path $Destination | Out-Null
    $raw = & $python.Source $extractor $RpfPath $Destination 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "Falha ao extrair o RPF: $($raw -join "`n")"
    }
    $null = ($raw -join "`n") | ConvertFrom-Json
}

function Get-SafeResourceName {
    param([string] $Value)

    $safe = $Value.ToLowerInvariant() -replace '[^a-z0-9_]', '_'
    $safe = $safe -replace '_+', '_'
    $safe = $safe.Trim('_')
    if ([string]::IsNullOrWhiteSpace($safe)) {
        throw "Nao foi possivel gerar um nome de resource valido a partir de '$Value'."
    }
    return $safe
}

$sourcePath = (Resolve-Path -LiteralPath $Source).Path
$temporaryExtraction = $null
Write-ConverterProgress -Percent 5 -Status 'Analisando entrada...'
if (Test-Path -LiteralPath $sourcePath -PathType Leaf) {
    if ([IO.Path]::GetExtension($sourcePath) -ine '.rpf') {
        throw "A origem precisa ser um arquivo .rpf ou uma pasta: $sourcePath"
    }
    $temporaryExtraction = Join-Path ([IO.Path]::GetTempPath()) ('fivem-vehicle-' + [guid]::NewGuid().ToString('N'))
    Write-ConverterProgress -Percent 15 -Status 'Lendo dlc.rpf...'
    Expand-RpfVehicleFiles -RpfPath $sourcePath -Destination $temporaryExtraction
    $sourcePath = $temporaryExtraction
} elseif (-not (Test-Path -LiteralPath $sourcePath -PathType Container)) {
    throw "Origem invalida: $sourcePath"
}

$streamFiles = @(Get-ChildItem -LiteralPath $sourcePath -Recurse -File | Where-Object {
    $_.Extension -in @('.yft', '.ytd')
})
$metaFiles = @(Get-ChildItem -LiteralPath $sourcePath -Recurse -File -Filter '*.meta')
Write-ConverterProgress -Percent 65 -Status 'Identificando o veiculo...'

if ($streamFiles.Count -eq 0) {
    throw 'Nenhum arquivo .yft ou .ytd foi encontrado na pasta informada.'
}

$baseModels = @($streamFiles | Where-Object {
    $_.Extension -ieq '.yft' -and $_.BaseName -notmatch '(_hi|_lod[0-9]*|_children)$'
})

if (-not $Name) {
    $withTexture = @($baseModels | Where-Object {
        $candidate = $_.BaseName
        $streamFiles | Where-Object { $_.Extension -ieq '.ytd' -and $_.BaseName -ieq $candidate } | Select-Object -First 1
    })

    if ($withTexture.Count -eq 1) {
        $Name = $withTexture[0].BaseName
    } elseif ($baseModels.Count -eq 1) {
        $Name = $baseModels[0].BaseName
    } else {
        $choices = ($baseModels.BaseName | Sort-Object -Unique) -join ', '
        throw "Foram encontrados varios modelos base ($choices). Informe o spawn desejado com -Name."
    }
}

$resourceName = Get-SafeResourceName $Name
$outputRoot = [IO.Path]::GetFullPath($OutputDirectory)
$resourcePath = Join-Path $outputRoot $resourceName

if (Test-Path -LiteralPath $resourcePath) {
    if (-not $Force) {
        throw "A pasta de destino ja existe: $resourcePath. Use -Force para substituir os arquivos de mesmo nome."
    }
} else {
    New-Item -ItemType Directory -Path $resourcePath | Out-Null
}

$streamPath = Join-Path $resourcePath 'stream'
$dataPath = Join-Path $resourcePath 'data'
New-Item -ItemType Directory -Force -Path $streamPath, $dataPath | Out-Null

function Copy-FlatFiles {
    param(
        [IO.FileInfo[]] $Files,
        [string] $Destination
    )

    $duplicates = $Files | Group-Object Name | Where-Object Count -gt 1
    if ($duplicates) {
        $names = ($duplicates.Name | Sort-Object) -join ', '
        throw "Existem arquivos com nomes repetidos em pastas diferentes: $names"
    }

    foreach ($file in $Files) {
        Copy-Item -LiteralPath $file.FullName -Destination (Join-Path $Destination $file.Name) -Force:$Force
    }
}

Copy-FlatFiles -Files $streamFiles -Destination $streamPath
Copy-FlatFiles -Files $metaFiles -Destination $dataPath
Write-ConverterProgress -Percent 85 -Status 'Montando o resource...'

$dataFileTypes = [ordered]@{
    'vehicles.meta'       = 'VEHICLE_METADATA_FILE'
    'carvariations.meta'  = 'VEHICLE_VARIATION_FILE'
    'carcols.meta'        = 'CARCOLS_FILE'
    'handling.meta'       = 'HANDLING_FILE'
    'vehiclelayouts.meta' = 'VEHICLE_LAYOUTS_FILE'
}

$manifest = @(
    "fx_version 'cerulean'"
    "game 'gta5'"
    ''
    "author 'Imagine RP vehicle extractor'"
    "description '$resourceName vehicle'"
    "version '1.0.0'"
)

if ($metaFiles.Count -gt 0) {
    $manifest += @('', 'files {', "    'data/*.meta'", '}')
}

foreach ($entry in $dataFileTypes.GetEnumerator()) {
    if ($metaFiles.Name -icontains $entry.Key) {
        $manifest += "data_file '$($entry.Value)' 'data/$($entry.Key)'"
    }
}

$unknownMeta = @($metaFiles.Name | Where-Object { -not $dataFileTypes.Contains($_) } | Sort-Object -Unique)
$manifestPath = Join-Path $resourcePath 'fxmanifest.lua'
Set-Content -LiteralPath $manifestPath -Value ($manifest -join "`n") -Encoding utf8

if ($temporaryExtraction -and (Test-Path -LiteralPath $temporaryExtraction)) {
    Remove-Item -LiteralPath $temporaryExtraction -Recurse -Force
}
Write-ConverterProgress -Percent 100 -Status 'Finalizado.'
Write-Host
if ($unknownMeta.Count -gt 0) {
    Write-Warning "Meta(s) copiado(s), mas sem data_file automatico: $($unknownMeta -join ', ')"
    Write-Host
}
Write-Host 'Extraido.' -ForegroundColor Green
Write-Host "Pasta: $resourcePath" -ForegroundColor DarkGray
Write-Host "Veiculo: $Name | Stream: $($streamFiles.Count) | Metas: $($metaFiles.Count)" -ForegroundColor DarkGray

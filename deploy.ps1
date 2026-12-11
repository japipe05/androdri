[CmdletBinding()]
param(
    [switch]$Publicar,
    [switch]$Validar
)

$ErrorActionPreference = 'Stop'

function Invoke-Docker {
    param([string[]]$Argumentos)

    $ErrorActionPreference = 'Continue'
    $PSNativeCommandUseErrorActionPreference = $false
    $salida = & docker @Argumentos 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "Docker devolvio el codigo $LASTEXITCODE.`n$($salida -join [Environment]::NewLine)"
    }
    return $salida | Where-Object { $_ -isnot [System.Management.Automation.ErrorRecord] }
}

try {
    $null = Get-Command docker -ErrorAction Stop
    $backendEnv = Join-Path $PSScriptRoot 'backend/.env'
    $frontendEnv = Join-Path $PSScriptRoot 'frontend/.env'

    foreach ($archivo in @($backendEnv, $frontendEnv)) {
        if (-not (Test-Path -LiteralPath $archivo -PathType Leaf)) {
            throw "Falta el archivo $archivo"
        }
    }

    $compose = @(
        'compose', '--project-name', 'androdri',
        '--env-file', $backendEnv, '--env-file', $frontendEnv,
        '--file', (Join-Path $PSScriptRoot 'compose.yml')
    )
    $composeAnterior = Join-Path $PSScriptRoot 'backend/docker-compose.yml'
    $tieneComposeAnterior = Test-Path -LiteralPath $composeAnterior -PathType Leaf
    $argsAnteriores = @(
        'compose', '--project-name', 'androdri-db', '--env-file', $backendEnv, '--file', $composeAnterior
    )

    Write-Host 'Validando la configuracion de Androdri...'
    $configuracion = (Invoke-Docker ($compose + @('config', '--format', 'json')) |
        Out-String) | ConvertFrom-Json
    if ($tieneComposeAnterior) {
        $null = Invoke-Docker ($argsAnteriores + @('config', '--quiet'))
    }

    $backend = $configuracion.services.backend
    $jwtSecret = [string]$backend.environment.JWT_SECRET
    if ($backend.environment.ENVIRONMENT -ieq 'production' -and
        ($jwtSecret.Length -lt 32 -or $jwtSecret -ceq 'change-this-secret-before-deploying')) {
        throw 'Configura un JWT_SECRET propio de al menos 32 caracteres en produccion.'
    }

    if ($Validar) {
        Write-Host 'Configuracion valida.'
        return
    }

    $null = Invoke-Docker @('info', '--format', '{{.ServerVersion}}')
    Write-Host '[1/4] Eliminando contenedores, volumenes, redes e imagenes de Androdri...'
    $contenedores = Invoke-Docker @('container', 'ls', '--all', '--format', '{{.Names}}')
    foreach ($nombre in @('androdri-backend', 'androdri-frontend', 'androdri-postgres')) {
        if ($nombre -in $contenedores) {
            $null = Invoke-Docker @('container', 'rm', '--force', '--volumes', $nombre)
        }
    }
    $null = Invoke-Docker ($compose + @('down', '--volumes', '--remove-orphans'))
    if ($tieneComposeAnterior) {
        $null = Invoke-Docker ($argsAnteriores + @('down', '--volumes', '--remove-orphans'))
    }

    $imagenes = Invoke-Docker @('image', 'ls', '--format', '{{.Repository}}:{{.Tag}}')
    foreach ($imagen in @($backend.image, $configuracion.services.frontend.image, $configuracion.services.postgres.image)) {
        if ($imagen -in $imagenes) {
            $usuarios = Invoke-Docker @('container', 'ls', '--all', '--quiet', '--filter', "ancestor=$imagen")
            if ($usuarios) {
                Write-Host "Imagen compartida conservada ($imagen)."
            } else {
                $null = Invoke-Docker @('image', 'rm', $imagen)
            }
        }
    }

    Write-Host '[2/4] Creando PostgreSQL...'
    $null = Invoke-Docker ($compose + @('up', '--detach', '--wait', '--wait-timeout', '180', 'postgres'))

    Write-Host '[3/4] Construyendo e iniciando el backend...'
    $null = Invoke-Docker ($compose + @('build', 'backend'))
    $null = Invoke-Docker ($compose + @('up', '--detach', '--no-deps', '--wait', '--wait-timeout', '180', 'backend'))

    Write-Host '[4/4] Construyendo e iniciando el frontend...'
    $null = Invoke-Docker ($compose + @('build', 'frontend'))
    $null = Invoke-Docker ($compose + @('up', '--detach', '--no-deps', '--wait', '--wait-timeout', '180', 'frontend'))

    if ($Publicar) {
        Write-Host 'Publicando las imagenes del backend y frontend en Docker Hub...'
        $null = Invoke-Docker ($compose + @('push', 'backend', 'frontend'))
    }

    $frontendPuerto = $configuracion.services.frontend.ports[0].published
    $backendPuerto = $backend.ports[0].published
    Write-Host 'Androdri esta listo en Docker Desktop.'
    Write-Host "Frontend en http://localhost:$frontendPuerto"
    Write-Host "API en http://localhost:$backendPuerto"
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}

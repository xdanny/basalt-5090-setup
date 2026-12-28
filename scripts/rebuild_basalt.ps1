# Rebuild Basalt Release binaries on Windows 11 with portable CUDA 13.2.2 + Ninja + VS 2022 x64
# Run from an x64 Native Tools Command Prompt for VS 2022 (or after calling vcvars64.bat).
param(
    [string]$RepoDir = "E:\Basalt\basalt",
    [string]$CudaPath = "E:\Basalt\cuda-13.2",
    [string]$Models = "mistral5;qwen4exp;museglimmer",
    [string]$BuildDir = "build-cu132",
    [string]$Target = "",
    [switch]$Testing,
    [switch]$SkipSync
)

$ErrorActionPreference = "Stop"
$env:CUDA_PATH = $CudaPath
$env:PATH = "$CudaPath\bin;$CudaPath\bin\x64;$env:PATH"

Push-Location $RepoDir
try {
    $cmakeArgs = @(
        "-S", ".",
        "-B", $BuildDir,
        "-G", "Ninja",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DCMAKE_CUDA_ARCHITECTURES=120",
        "-DBASALT_MODELS=$Models",
        "-DBASALT_BUILD_BENCH=ON"
    )
    if ($Testing) {
        $cmakeArgs += "-DBUILD_TESTING=ON"
    }

    if (-not (Test-Path (Join-Path $BuildDir "build.ninja"))) {
        cmake @cmakeArgs
        if ($LASTEXITCODE -ne 0) { throw "CMake configure failed" }
    }

    $buildArgs = @("--build", $BuildDir)
    if ($Target -ne "") {
        $buildArgs += @("--target", $Target)
    }
    cmake @buildArgs
    if ($LASTEXITCODE -ne 0) { throw "CMake build failed" }

    if (-not $SkipSync -and $Target -eq "") {
        uv sync
        if ($LASTEXITCODE -ne 0) { throw "uv sync failed" }

        .\bin\basalt.exe --version
        .\bin\basalt.exe doctor
        if ($LASTEXITCODE -ne 0) { throw "basalt doctor reported errors" }
    }
} finally {
    Pop-Location
}

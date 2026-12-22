# Rebuild Basalt Release binaries on Windows 11 with CUDA 13.0.2 + VS 2022 x64
# Run from an x64 Native Tools Command Prompt for VS 2022 (or after calling vcvars64.bat).
param(
    [string]$RepoDir = "E:\Basalt\basalt",
    [string]$CudaPath = "E:\Basalt\cuda-13.0.2",
    [string]$Models = "mistral5;qwen4exp;museglimmer"
)

$ErrorActionPreference = "Stop"
$env:CUDA_PATH = $CudaPath
$env:PATH = "$CudaPath\bin;$CudaPath\bin\x64;$env:PATH"

Push-Location $RepoDir
try {
    cmake -S . -B build "-DBASALT_MODELS=$Models" -DCMAKE_BUILD_TYPE=Release
    if ($LASTEXITCODE -ne 0) { throw "CMake configure failed" }

    cmake --build build --config Release
    if ($LASTEXITCODE -ne 0) { throw "CMake build failed" }

    uv sync
    if ($LASTEXITCODE -ne 0) { throw "uv sync failed" }

    .\bin\basalt.exe --version
    .\bin\basalt.exe doctor
    if ($LASTEXITCODE -ne 0) { throw "basalt doctor reported errors" }
} finally {
    Pop-Location
}

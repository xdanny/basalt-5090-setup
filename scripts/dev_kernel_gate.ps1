# Shift-left Windows kernel iteration gate (<3s synthetic CUDA microbenches without loading 50 GB weights).
# Uses persistent single-model Ninja build directories (build-m5-cu132 / build-muse-cu132) so kernel tweaks
# recompile only the touched .cu file and target instead of all 1,594 multi-model targets.
param(
    [ValidateSet("mistral5", "museglimmer", "qwen4exp")]
    [string]$Model = "mistral5",
    [string]$Target = "m5_expert_bench",
    [string]$RepoDir = "E:\Basalt\basalt",
    [string]$CudaPath = "E:\Basalt\cuda-13.2",
    [string[]]$TargetArgs = @(),
    [switch]$PtxasStats
)

$ErrorActionPreference = "Stop"
$env:CUDA_PATH = $CudaPath
$env:PATH = "$CudaPath\bin;$CudaPath\bin\x64;$env:PATH"

$tag = switch ($Model) {
    "mistral5"    { "m5" }
    "museglimmer" { "muse" }
    "qwen4exp"    { "q4" }
}
$buildDir = "build-$tag-cu132"
$outBinDir = Join-Path $RepoDir "$buildDir\bin"

Push-Location $RepoDir
try {
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    if (-not (Test-Path (Join-Path $buildDir "build.ninja"))) {
        $cfgArgs = @(
            "-S", ".",
            "-B", $buildDir,
            "-G", "Ninja",
            "-DCMAKE_BUILD_TYPE=Release",
            "-DCMAKE_CUDA_ARCHITECTURES=120",
            "-DBASALT_MODELS=$Model",
            "-DBUILD_TESTING=ON",
            "-DBASALT_BUILD_BENCH=ON",
            "-DCMAKE_RUNTIME_OUTPUT_DIRECTORY=$outBinDir"
        )
        if ($PtxasStats) {
            $cfgArgs += "-DCMAKE_CUDA_FLAGS=-Xptxas=-v"
        }
        Write-Host "[gate] Configuring persistent single-model Ninja dir: $buildDir ($Model)"
        cmake @cfgArgs
        if ($LASTEXITCODE -ne 0) { throw "CMake configure failed for $buildDir" }
    }

    $tBuild0 = $sw.Elapsed.TotalSeconds
    cmake --build $buildDir --target $Target
    if ($LASTEXITCODE -ne 0) { throw "Build failed for target $Target" }
    $buildSec = [Math]::Round($sw.Elapsed.TotalSeconds - $tBuild0, 2)

    $exe = Get-ChildItem -Path $buildDir -Filter "$Target.exe" -Recurse | Select-Object -First 1
    if (-not $exe) {
        $exe = Get-ChildItem -Path (Join-Path $RepoDir "bin") -Filter "$Target.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
    }
    if (-not $exe) { throw "Could not locate built executable $Target.exe" }

    Write-Host "[gate] Built $Target in ${buildSec}s -> running $($exe.FullName) $($TargetArgs -join ' ')"
    $tRun0 = $sw.Elapsed.TotalSeconds
    & $exe.FullName @TargetArgs
    if ($LASTEXITCODE -ne 0) { throw "Target $Target exited with code $LASTEXITCODE" }
    $runSec = [Math]::Round($sw.Elapsed.TotalSeconds - $tRun0, 2)
    Write-Host "[gate] PASS $Target | build=${buildSec}s | run=${runSec}s | total=$([Math]::Round($sw.Elapsed.TotalSeconds, 2))s"
} finally {
    Pop-Location
}

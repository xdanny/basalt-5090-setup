# Thin rebase-and-drop workflow for the xdanny/basalt fork.
# Keeps upstream = jesdga95/basalt and fork = xdanny/basalt.
param(
    [string]$RepoDir = "E:\Basalt\basalt",
    [string]$WorkBranch = "perf/5090-max",
    [string]$TagName = ""
)

$ErrorActionPreference = "Stop"
Push-Location $RepoDir
try {
    git fetch origin
    git fetch fork 2>$null

    Write-Host "Upstream main tip: $(git rev-parse --short origin/main)"
    Write-Host "Current HEAD:      $(git rev-parse --short HEAD) ($(git rev-parse --abbrev-ref HEAD))"

    if ($TagName) {
        git tag -f $TagName HEAD
        git push fork $WorkBranch --force-with-lease
        git push fork "refs/tags/$TagName"
        Write-Host "Pushed $WorkBranch and tag $TagName to fork."
    } else {
        Write-Host "Dry check complete. Rebase in a disposable worktree, run CTest + ABBA bench, then pass -TagName to publish."
    }
} finally {
    Pop-Location
}

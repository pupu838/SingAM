param([switch]$Remove)
$ErrorActionPreference = 'Stop'
$base = [IO.Path]::GetFullPath($PSScriptRoot)
if ($base -ne 'E:\桌面\唱歌 am' -or ((Get-Item -LiteralPath $base).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw '请将安装包解压到 E:\桌面\唱歌 am 再操作。'
}
Set-Location -LiteralPath $base
$reg = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\SingAM7420'
$shortcut = Join-Path $base '唱歌 AM.lnk'
$python = Join-Path $base '.bench\Scripts\python.exe'
$pythonw = Join-Path $base '.bench\Scripts\pythonw.exe'
$cache = Join-Path $base 'runtime'
$env:TEMP = $cache
$env:TMP = $cache
$env:PIP_NO_CACHE_DIR = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:TORCH_HOME = $cache
$env:XDG_CACHE_HOME = $cache
$env:NUMBA_CACHE_DIR = $cache
$env:HF_HOME = $cache
if ($Remove) {
    if (-not (Test-Path -LiteralPath '.singam-owned')) { throw '缺少安装标记。' }
    Write-Host '请关闭唱歌 AM，并在音量混合器里将 Apple Music 的输出恢复为默认。'
    if (Test-Path -LiteralPath '.cable-requested') {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $base 'cable.ps1') -Remove
        if ($LASTEXITCODE) {throw '驱动卸载未确认，已保留程序。'}
    }
    foreach ($name in @('.bench','runtime','__pycache__')) {
        $path = Join-Path $base $name
        if (Test-Path -LiteralPath $path) {
            $item = Get-Item -Force -LiteralPath $path
            if ($item.FullName -ne $path -or $item.Parent.FullName -ne $base -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "路径异常 $path" }
            if (Get-ChildItem -LiteralPath $path -Recurse -Force -Attributes ReparsePoint | Select-Object -First 1) {throw "检测到链接 $path"}
            Remove-Item -LiteralPath $path -Force -Recurse
        }
    }
    if (Test-Path -LiteralPath models) {
        if ((Get-Item -LiteralPath models).Attributes -band [IO.FileAttributes]::ReparsePoint) {throw '模型路径异常'}
        foreach ($name in @('download_checks.json','mdx_model_data.json','UVR-MDX-NET-Inst_HQ_3.onnx','vocals_mel_band_roformer.ckpt','vocals_mel_band_roformer.yaml','vr_model_data.json')) {
            $file = Join-Path 'models' $name
            if (Test-Path -LiteralPath $file -PathType Leaf) { Remove-Item -LiteralPath $file -Force }
        }
        if (-not (Get-ChildItem -LiteralPath models -Force)) {Remove-Item -LiteralPath models}
    }
    if (Test-Path -LiteralPath $reg) {Remove-Item -LiteralPath $reg -Force}
    foreach ($file in @('唱歌 AM.lnk','preferences.json','bench.py','long_bench.py','results.txt','Test-AI.cmd','AM-test.zip','sing.pyw','audio_win.py','engine.py','Install-Cable.cmd','cable.ps1','Start-AM.cmd','Install.cmd','Uninstall.cmd','.singam-owned','setup.ps1')) {
        if (Test-Path -LiteralPath $file -PathType Leaf) {Remove-Item -LiteralPath $file -Force}
    }
    Write-Host '已卸载唱歌 AM 及专用环境和模型。重装包保留在原目录。'
    return
}
New-Item -Path $cache -ItemType Directory -Force | Out-Null
if (-not (Test-Path -LiteralPath $python)) {
    & python -m venv .bench
    if ($LASTEXITCODE) {throw '请检查 Python 3.12 环境。'}
}
if (-not (Test-Path -LiteralPath '.bench\Lib\site-packages\audio_separator') -or -not (Test-Path -LiteralPath 'models\UVR-MDX-NET-Inst_HQ_3.onnx')) {
    & $python -m pip install --no-cache-dir 'audio-separator[cpu]==0.49.2' soxr
    if ($LASTEXITCODE) {throw '依赖下载失败，请检查网络后重新安装。'}
    & $python -c "from audio_separator.separator import Separator; Separator(model_file_dir='models').download_model_files('UVR-MDX-NET-Inst_HQ_3.onnx')"
    if ($LASTEXITCODE) {throw '模型下载失败，请重新安装。'}
}
Set-Content -LiteralPath .singam-owned -Value 'SingAM7420'
try {
    $link = (New-Object -ComObject WScript.Shell).CreateShortcut($shortcut)
    $link.TargetPath = $pythonw
    $link.Arguments = '-B "' + $base + '\sing.pyw"'
    $link.WorkingDirectory = $base
    $link.IconLocation = "$env:SystemRoot\System32\shell32.dll,116"
    $link.Save()
} catch {Write-Warning $_}
try {
    New-Item -Path $reg -Force | Out-Null
    $properties = @{DisplayName='唱歌 AM';DisplayVersion='1.1';InstallLocation=$base;UninstallString=('powershell.exe -NoProfile -ExecutionPolicy Bypass -File "' + $base + '\setup.ps1" -Remove')}
    foreach ($key in $properties.Keys) {Set-ItemProperty -LiteralPath $reg -Name $key -Value $properties[$key]}
} catch {Write-Warning '未能注册 Windows 应用列表，可直接双击 Uninstall.cmd 卸载。'}
Write-Host '安装完成。双击 Start-AM.cmd 启动。'

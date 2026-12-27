param([switch]$Remove)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$folder=Join-Path $PSScriptRoot 'runtime\VB-CABLE'
New-Item -ItemType Directory -Force -Path $folder | Out-Null
$installer=Join-Path $folder 'VBCABLE_Setup_x64.exe'
$zip=Join-Path $folder 'driver.zip'
if (!(Test-Path -LiteralPath $installer)) {
    Write-Host '正在从 VB-Audio 官网下载 VB-CABLE …'
    [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -UseBasicParsing -Uri 'https://download.vb-audio.com/Download_CABLE/VBCABLE_Driver_Pack46.zip' -OutFile $zip
    Expand-Archive -LiteralPath $zip -DestinationPath $folder -Force
}
$signature=Get-AuthenticodeSignature -FilePath $installer
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'Vincent Burel|VB.Audio|Burel Vincent') {
    throw "无法确认驱动签名，请从 https://vb-audio.com/Cable/ 核对官方安装程序。$($signature.Status) $($signature.SignerCertificate.Subject)"
}
if ($Remove) { Write-Host '请点击 Remove Driver。' }
else { Write-Host '请点击 Install Driver。安装后请保存工作并重启电脑。' }
$job=Start-Process -FilePath $installer -WorkingDirectory $folder -Verb RunAs -Wait -PassThru
if ($Remove) {
    if ((Read-Host '确认已移除驱动？输入 YES 继续卸载程序') -ne 'YES') {exit 1}
    Remove-Item -LiteralPath '.cable-requested' -ErrorAction SilentlyContinue
} else {
    if (!(Test-Path 'HKLM:\SYSTEM\CurrentControlSet\Services\VBAudioVAC') -and ((Read-Host '已成功安装驱动？输入 YES 确认') -ne 'YES')) {exit 1}
    Set-Content -LiteralPath '.cable-requested' -Value 'VB-CABLE'
    Write-Host '重启后保持系统默认输出为耳机，只将 Apple Music 的输出设为 CABLE Input。'
}


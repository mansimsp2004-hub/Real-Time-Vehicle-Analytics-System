param(
    [Parameter(Mandatory = $true)]
    [string]$VideoPath,
    [string]$RtspUrl = "rtsp://localhost:8554/traffic"
)

if (-not (Test-Path $VideoPath)) {
    Write-Error "Video file not found: $VideoPath"
    exit 1
}

Write-Host "Streaming $VideoPath in a loop to $RtspUrl ..."
ffmpeg -re -stream_loop -1 -i $VideoPath -c:v libx264 -preset veryfast -tune zerolatency -an -f rtsp -rtsp_transport tcp $RtspUrl

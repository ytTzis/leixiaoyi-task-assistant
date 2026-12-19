$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$project=Split-Path $PSScriptRoot -Parent
$assets=Join-Path $project 'assets'
$output=Join-Path $project 'src\app.ico'
New-Item -ItemType Directory -Force -Path $assets | Out-Null
function RoundPath([single]$x,[single]$y,[single]$w,[single]$h,[single]$r) {
    $p=New-Object Drawing.Drawing2D.GraphicsPath
    $d=$r*2
    $p.AddArc($x,$y,$d,$d,180,90)
    $p.AddArc(($x+$w-$d),$y,$d,$d,270,90)
    $p.AddArc(($x+$w-$d),($y+$h-$d),$d,$d,0,90)
    $p.AddArc($x,($y+$h-$d),$d,$d,90,90)
    $p.CloseFigure()
    return $p
}
$image=New-Object Drawing.Bitmap(1024,1024,[Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g=[Drawing.Graphics]::FromImage($image)
$g.SmoothingMode=[Drawing.Drawing2D.SmoothingMode]::AntiAlias
$g.Clear([Drawing.Color]::Transparent)
$tile=RoundPath 64 64 896 896 218
$gradient=New-Object Drawing.Drawing2D.LinearGradientBrush([Drawing.Rectangle]::new(64,64,896,896),[Drawing.ColorTranslator]::FromHtml('#A487FF'),[Drawing.ColorTranslator]::FromHtml('#493594'),45)
$blend=New-Object Drawing.Drawing2D.ColorBlend
$blend.Colors=@([Drawing.ColorTranslator]::FromHtml('#A487FF'),[Drawing.ColorTranslator]::FromHtml('#7861E8'),[Drawing.ColorTranslator]::FromHtml('#493594'))
$blend.Positions=@([single]0,[single]0.48,[single]1)
$gradient.InterpolationColors=$blend
$g.FillPath($gradient,$tile)
$g.SetClip($tile)
$ellipse=New-Object Drawing.Drawing2D.GraphicsPath
$ellipse.AddEllipse(-280,-350,1450,1400)
$glow=New-Object Drawing.Drawing2D.PathGradientBrush($ellipse)
$glow.CenterPoint=[Drawing.PointF]::new(270,160)
$glow.CenterColor=[Drawing.Color]::FromArgb(55,255,255,255)
$glow.SurroundColors=@([Drawing.Color]::FromArgb(0,255,255,255))
$g.FillPath($glow,$ellipse)
$g.ResetClip()
$edge=RoundPath 68 68 888 888 214
$edgePen=New-Object Drawing.Pen([Drawing.Color]::FromArgb(46,255,255,255),6)
$g.DrawPath($edgePen,$edge)
$ring=New-Object Drawing.Pen([Drawing.Color]::FromArgb(220,255,255,255),56)
$ring.StartCap=[Drawing.Drawing2D.LineCap]::Round
$ring.EndCap=[Drawing.Drawing2D.LineCap]::Round
$g.DrawArc($ring,258,258,508,508,-55,290)
$points=[Drawing.PointF[]]@([Drawing.PointF]::new(556,258),[Drawing.PointF]::new(380,526),[Drawing.PointF]::new(501,526),[Drawing.PointF]::new(462,747),[Drawing.PointF]::new(670,442),[Drawing.PointF]::new(544,442))
$shadow=[Drawing.PointF[]]@($points | ForEach-Object { [Drawing.PointF]::new($_.X,$_.Y+12) })
$shadowBrush=New-Object Drawing.SolidBrush([Drawing.Color]::FromArgb(41,41,27,105))
$g.FillPolygon($shadowBrush,$shadow)
$g.FillPolygon([Drawing.Brushes]::White,$points)
$image.Save((Join-Path $assets 'app-icon-1024.png'),[Drawing.Imaging.ImageFormat]::Png)
$g.Dispose()
$frames=@()
foreach($size in @(16,20,24,32,40,48,64,128,256)) {
    $frame=New-Object Drawing.Bitmap($size,$size,[Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $fg=[Drawing.Graphics]::FromImage($frame)
    $fg.CompositingQuality=[Drawing.Drawing2D.CompositingQuality]::HighQuality
    $fg.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $fg.PixelOffsetMode=[Drawing.Drawing2D.PixelOffsetMode]::HighQuality
    $fg.Clear([Drawing.Color]::Transparent)
    $fg.DrawImage($image,[Drawing.Rectangle]::new(0,0,$size,$size),0,0,1024,1024,[Drawing.GraphicsUnit]::Pixel)
    $memory=New-Object IO.MemoryStream
    $frame.Save($memory,[Drawing.Imaging.ImageFormat]::Png)
    $frames+=@{Size=$size;Bytes=$memory.ToArray()}
    if($size -eq 256) { $frame.Save((Join-Path $assets 'app-icon-256.png'),[Drawing.Imaging.ImageFormat]::Png) }
    $fg.Dispose(); $frame.Dispose(); $memory.Dispose()
}
$stream=[IO.File]::Create($output)
$writer=New-Object IO.BinaryWriter($stream)
$writer.Write([uint16]0);$writer.Write([uint16]1);$writer.Write([uint16]$frames.Count)
$offset=6+16*$frames.Count
foreach($frame in $frames) {
    $dimension=if($frame.Size -eq 256) {0} else {$frame.Size}
    $writer.Write([byte]$dimension);$writer.Write([byte]$dimension)
    $writer.Write([byte]0);$writer.Write([byte]0)
    $writer.Write([uint16]1);$writer.Write([uint16]32)
    $writer.Write([uint32]$frame.Bytes.Length);$writer.Write([uint32]$offset)
    $offset+=$frame.Bytes.Length
}
foreach($frame in $frames) { $writer.Write([byte[]]$frame.Bytes) }
$writer.Dispose();$stream.Dispose()
$image.Dispose();$tile.Dispose();$edge.Dispose();$ellipse.Dispose();$gradient.Dispose();$glow.Dispose();$edgePen.Dispose();$ring.Dispose();$shadowBrush.Dispose()
Write-Output $output

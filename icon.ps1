param($Logo,$Out)   # 256x256 icon: only the logo that Steam keeps on your PC (...\Steam\appcache\librarycache\966460\logo.png)
Add-Type -AssemblyName System.Drawing
$l=New-Object Drawing.Bitmap $Logo; $x0=9999;$y0=9999;$x1=0;$y1=0
for($y=0;$y -lt $l.Height;$y++){for($x=0;$x -lt $l.Width;$x++){ if($l.GetPixel($x,$y).A -gt 40){ if($x -lt $x0){$x0=$x}; if($x -gt $x1){$x1=$x}; if($y -lt $y0){$y0=$y}; if($y -gt $y1){$y1=$y} }}}
$w=$x1-$x0+1; $h=$y1-$y0+1
$d=New-Object Drawing.Bitmap 256,256,([Drawing.Imaging.PixelFormat]::Format24bppRgb); $g=[Drawing.Graphics]::FromImage($d); $g.InterpolationMode='HighQualityBicubic'; $g.PixelOffsetMode='HighQuality'; $g.SmoothingMode='AntiAlias'
$p=New-Object Drawing.Drawing2D.GraphicsPath; $p.AddEllipse(-70,-70,396,396); $b=New-Object Drawing.Drawing2D.PathGradientBrush $p; $b.CenterColor=[Drawing.Color]::White; $b.SurroundColors=@([Drawing.Color]::FromArgb(255,150,172)); $g.FillRectangle($b,0,0,256,256)
$k=[int](240*$h/$w); $g.DrawImage($l,(New-Object Drawing.Rectangle 8,([int]((256-$k)/2)),240,$k),(New-Object Drawing.Rectangle $x0,$y0,$w,$h),'Pixel')
$g.DrawRectangle((New-Object Drawing.Pen ([Drawing.Color]::FromArgb(190,20,40)),6),3,3,250,250); $g.Dispose()
$c=[Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | ? MimeType -eq 'image/jpeg'; $e=New-Object Drawing.Imaging.EncoderParameters 1; $e.Param[0]=New-Object Drawing.Imaging.EncoderParameter ([Drawing.Imaging.Encoder]::Quality),([long]93); $d.Save($Out,$c,$e)

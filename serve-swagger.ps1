$ErrorActionPreference = "Stop"

$listener = New-Object System.Net.HttpListener
$prefix = "http://localhost:8088/"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

$listener.Prefixes.Add($prefix)
$listener.Start()

Write-Host "Swagger UI is available at $prefix"
Write-Host "Serving files from $root"
Write-Host "Press Ctrl+C to stop."

try {
  while ($listener.IsListening) {
    $context = $listener.GetContext()
    $request = $context.Request
    $response = $context.Response

    $relativePath = $request.Url.AbsolutePath.TrimStart('/')
    if ([string]::IsNullOrWhiteSpace($relativePath)) {
      $relativePath = "index.html"
    }

    $filePath = Join-Path $root $relativePath

    if (-not (Test-Path $filePath -PathType Leaf)) {
      $response.StatusCode = 404
      $buffer = [System.Text.Encoding]::UTF8.GetBytes("Not Found")
      $response.OutputStream.Write($buffer, 0, $buffer.Length)
      $response.Close()
      continue
    }

    switch ([System.IO.Path]::GetExtension($filePath).ToLowerInvariant()) {
      ".html" { $response.ContentType = "text/html; charset=utf-8" }
      ".yaml" { $response.ContentType = "application/yaml; charset=utf-8" }
      ".yml"  { $response.ContentType = "application/yaml; charset=utf-8" }
      ".json" { $response.ContentType = "application/json; charset=utf-8" }
      ".css"  { $response.ContentType = "text/css; charset=utf-8" }
      ".js"   { $response.ContentType = "application/javascript; charset=utf-8" }
      default { $response.ContentType = "application/octet-stream" }
    }

    $bytes = [System.IO.File]::ReadAllBytes($filePath)
    $response.ContentLength64 = $bytes.Length
    $response.OutputStream.Write($bytes, 0, $bytes.Length)
    $response.Close()
  }
}
finally {
  $listener.Stop()
  $listener.Close()
}

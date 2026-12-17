param(
  [string]$Sdk = "$env:LOCALAPPDATA\Android\Sdk",
  [string]$Jdk = $env:JAVA_HOME,
  [string]$BuildTools = "35.0.0",
  [string]$ReleaseKey
)
$ErrorActionPreference = 'Stop'
$env:JAVA_HOME = $Jdk
$env:Path = "$Jdk\bin;" + $env:Path
$tools = Join-Path $Sdk "build-tools\$BuildTools"
$jar = Join-Path $Sdk 'platforms\android-34\android.jar'
$dir = Join-Path $PSScriptRoot ('out\' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path "$dir\classes","$dir\assets" | Out-Null
Copy-Item -LiteralPath "$PSScriptRoot\..\..\phone.html" -Destination "$dir\assets"
Push-Location $dir
try {
    & javac -encoding UTF-8 -source 8 -target 8 -classpath $jar -d classes "$PSScriptRoot\RelayActivity.java"
    if ($LASTEXITCODE) {throw 'javac failed'}
    & "$Jdk\bin\jar.exe" cf classes.jar -C classes .
    & "$tools\d8.bat" --lib $jar --min-api 26 --output . classes.jar
    if ($LASTEXITCODE) {throw 'd8 failed'}
    & "$tools\aapt.exe" package -f -M "$PSScriptRoot\AndroidManifest.xml" -I $jar -A assets -F base.apk
    if ($LASTEXITCODE) {throw 'Packaging failed'}
    & "$tools\aapt.exe" add base.apk classes.dex
    & "$tools\zipalign.exe" -f 4 base.apk aligned.apk
    if ($LASTEXITCODE) {throw 'zipalign failed'}
    if ($ReleaseKey) {
        if (!$env:VELVET_SIGN_PASS) {throw 'Missing VELVET_SIGN_PASS'}
        & "$tools\apksigner.bat" sign --ks $ReleaseKey --ks-pass env:VELVET_SIGN_PASS --out ..\VelvetRelay.apk aligned.apk
    } else {
        & keytool -genkeypair -keystore test.jks -storepass android -keypass android -alias test -keyalg RSA -validity 30 -dname "CN=Local Debug"
        if ($LASTEXITCODE) {throw 'Debug key generation failed'}
        & "$tools\apksigner.bat" sign --ks test.jks --ks-pass pass:android --out ..\VelvetRelay.apk aligned.apk
    }
    if ($LASTEXITCODE) {throw 'Signing failed'}
    & "$tools\apksigner.bat" verify ..\VelvetRelay.apk
    if ($LASTEXITCODE) {throw 'Verification failed'}
    Write-Output (Resolve-Path ..\VelvetRelay.apk)
} finally {
    Pop-Location
}

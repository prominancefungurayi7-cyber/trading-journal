$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force installers | Out-Null
$env:JAVA_HOME="C:\Program Files\Android\Android Studio\jbr"
$sdk="$env:LOCALAPPDATA\Android\Sdk"
$b="$sdk\build-tools\36.0.0"
$jar="$sdk\platforms\android-36\android.jar"
$dir=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid()))
function Check-Build { if($LASTEXITCODE){throw 'Android build failed'} }
& "$env:JAVA_HOME\bin\javac.exe" --release 8 -classpath $jar -d $dir Journal.java
Check-Build
$classes=(Get-ChildItem $dir -Recurse -Filter *.class).FullName
& "$b\d8.bat" --lib $jar --min-api 26 --output $dir $classes
Check-Build
& "$b\aapt.exe" package -f -M AndroidManifest.xml -S res -I $jar -F "$dir\base.apk"
Check-Build
Push-Location $dir
try { & "$b\aapt.exe" add base.apk classes.dex; Check-Build } finally { Pop-Location }
& "$b\zipalign.exe" -f 4 "$dir\base.apk" "$dir\aligned.apk"
Check-Build
$key="$env:USERPROFILE\.android\debug.keystore"
if(!(Test-Path $key)){
 & "$env:JAVA_HOME\bin\keytool.exe" -genkeypair -keystore $key -storepass android -keypass android -alias androiddebugkey -keyalg RSA -validity 3650 -dname "CN=Android Debug"
 Check-Build
}
& "$b\apksigner.bat" sign --ks $key --ks-pass pass:android --out installers/Journal.apk "$dir\aligned.apk"
Check-Build
& "$b\apksigner.bat" verify installers/Journal.apk
Check-Build

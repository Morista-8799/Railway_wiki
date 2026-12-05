@echo off
rem Local MediaWiki for Railway_Wiki. Listens on 127.0.0.1 only. No registry, no service.
set "MW_FORCE_TMPDIR=%~dp0tmp"
start "" http://127.0.0.1:8080
"%~dp0php\php.exe" -S 127.0.0.1:8080 -t "%~dp0mediawiki" "%~dp0router.php"
if errorlevel 1 (
  echo.
  echo MediaWiki failed to start. Check the message above.
  pause
)

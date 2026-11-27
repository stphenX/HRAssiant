@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"
set "ROOT=%~dp0"
set "HR_RESUME_ROOT=%ROOT%"

echo Stopping Agentic Resume services...
powershell -NoProfile -Command "$root=$env:HR_RESUME_ROOT; $all=Get-CimInstance Win32_Process; $targets=@(); foreach($process in $all){ if($process.Name -notmatch '^(python|pythonw|node)\.exe$'){continue}; $command=$process.CommandLine; if(-not $command -or $command -notmatch 'uvicorn|vite'){continue}; $parent=$all | Where-Object { $_.ProcessId -eq $process.ParentProcessId } | Select-Object -First 1; if($command.Contains($root) -or ($parent -and $parent.CommandLine -and $parent.CommandLine.Contains($root))){ $targets += $process } }; if($targets.Count -eq 0){ Write-Output 'No running project services found.' } else { foreach($target in ($targets | Sort-Object ProcessId -Unique)){ try { Stop-Process -Id $target.ProcessId -Force -ErrorAction Stop; Write-Output ('Stopped process ' + $target.ProcessId + ' (' + $target.Name + ').') } catch { Write-Output ('Process ' + $target.ProcessId + ' already exited.') } } }"

curl.exe -sS --max-time 2 http://127.0.0.1:8000/api/health >nul 2>&1
if errorlevel 1 (echo Backend stopped.) else (echo [WARNING] Port 8000 is still responding.)
curl.exe -sS --max-time 2 -I http://127.0.0.1:5173 >nul 2>&1
if errorlevel 1 (echo Frontend stopped.) else (echo [WARNING] Port 5173 is still responding.)
echo.
if /i "%~1"=="--no-pause" exit /b 0
pause
exit /b 0
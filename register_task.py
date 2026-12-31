import os
import subprocess

print("Registering Task for News Market (07:00 AM - 09:00 PM every 15 min, Mon-Fri)...")

_base_dir = os.path.dirname(os.path.abspath(__file__))
_vbs_path = os.path.join(_base_dir, "Run_News_Market_Hidden.vbs")

ps_script = f"""
$ErrorActionPreference = "Stop"
$oldTask = "Live_Market_News_Hourly"
$taskName = "News_Market_Hourly"
$vbsPath = "{_vbs_path}"
$workingDir = "{_base_dir}"
$userId = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name

if (Get-ScheduledTask -TaskName $oldTask -ErrorAction SilentlyContinue) {{
    Unregister-ScheduledTask -TaskName $oldTask -Confirm:$false
    Write-Host "Removed old task '$oldTask'."
}}

$action = New-ScheduledTaskAction -Execute "wscript.exe" -Argument "//B //Nologo `"$vbsPath`"" -WorkingDirectory $workingDir

# Mon-Fri 07:00 AM, repeating every 15 minutes for 14 hours (07:00 .. 21:00)
$triggerHourly = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At "07:00AM"
$repHelper = New-ScheduledTaskTrigger -Once -At "07:00AM" -RepetitionInterval (New-TimeSpan -Minutes 15) -RepetitionDuration (New-TimeSpan -Hours 14)
$triggerHourly.Repetition = $repHelper.Repetition

$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -WakeToRun `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 15)

$principal = New-ScheduledTaskPrincipal -UserId $userId -LogonType Interactive

Register-ScheduledTask `
    -TaskName $taskName `
    -Action $action `
    -Trigger @($triggerHourly) `
    -Settings $settings `
    -Principal $principal `
    -Description "News Market: fetches Indian & Global news every 15 min (07:00 AM - 09:00 PM Mon-Fri), translates to Hindi, adds conclusions, synthesizes Hindi (Swara) & English (Neerja) MP3s." `
    -Force | Out-Null

Write-Host "Success! '$taskName' registered (07:00 AM - 09:00 PM every 15 min, Mon-Fri)." -ForegroundColor Green
Get-ScheduledTaskInfo -TaskName $taskName | Format-List TaskName, NextRunTime, LastRunTime, LastTaskResult
"""

result = subprocess.run(
    ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
    capture_output=True,
    text=True,
)
if result.returncode == 0:
    print("[SUCCESS] Windows Task Scheduler updated.")
    if result.stdout.strip():
        print(result.stdout.strip())
else:
    print(f"[ERROR] {result.stderr}")
    raise SystemExit(result.returncode)

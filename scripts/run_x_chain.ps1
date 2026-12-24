$ErrorActionPreference = 'Continue'
Set-Location 'D:\AVS\Research\Collab\OptiCare\Manuscript\D'
$log = 'results\ar11\x_chain.log'
# Keep the machine awake while this process runs (no system setting is changed; released on exit)
Add-Type -Namespace Win -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
[void][Win.Power]::SetThreadExecutionState([uint32]'0x80000001')  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
"$(Get-Date -f s) chain start (v5 resume -> X3 -> X1-600); waiting for other v4/v5/SynDX processes" | Out-File $log -Append -Encoding utf8
# CPU isolation: wait until no other copy of v4/v5 and no SynDX revision run is active
while ($true) {
  $busy = Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match 'nurse_experiment_v[45]|run_revision_experiments|syndx' }
  if (-not $busy) { break }
  Start-Sleep -Seconds 300
}
"$(Get-Date -f s) starting v5 resume" | Out-File $log -Append -Encoding utf8
& .\.venv_opticare_d\Scripts\python.exe scripts\nurse_experiment_v5.py *>> 'results\ar11\v5_resume.stdout'
"$(Get-Date -f s) v5 exit $LASTEXITCODE; starting X3" | Out-File $log -Append -Encoding utf8
& .\.venv_opticare_d\Scripts\python.exe scripts\nurse_experiment_x3.py *>> 'results\ar11\x3.stdout'
"$(Get-Date -f s) X3 exit $LASTEXITCODE; starting X1-600" | Out-File $log -Append -Encoding utf8
& .\.venv_opticare_d\Scripts\python.exe scripts\nurse_experiment_x1_600.py *>> 'results\ar11\x1_600.stdout'
"$(Get-Date -f s) X1-600 exit $LASTEXITCODE; chain done" | Out-File $log -Append -Encoding utf8

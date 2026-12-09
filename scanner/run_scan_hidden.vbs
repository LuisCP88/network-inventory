' Ejecuta run_scan.bat sin mostrar una ventana de terminal.
' Task Scheduler debe lanzar este archivo con wscript.exe.
Option Explicit

Dim fso, shell, scriptDir, batPath
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
batPath = fso.BuildPath(scriptDir, "run_scan.bat")
shell.Run "cmd.exe /c """ & batPath & """", 0, False

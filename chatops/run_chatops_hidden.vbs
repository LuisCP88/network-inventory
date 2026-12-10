' Ejecuta ChatOps sin ventana y espera a que termine.
' Devuelve el código de salida para que Task Scheduler pueda reintentarlo.
Option Explicit

Dim fso, shell, scriptDir, batPath, exitCode
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
batPath = fso.BuildPath(scriptDir, "run_chatops.bat")
exitCode = shell.Run("cmd.exe /c """ & batPath & """", 0, True)
WScript.Quit exitCode

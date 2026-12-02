' Start the local OCR/translation service without a console window.
' Reads python_path.txt written by install.ps1. Falls back to .venv in the
' service root, then to pythonw.exe on PATH.
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(WScript.ScriptFullName)

pythonw = ""
config = root & "\python_path.txt"
If fso.FileExists(config) Then
    Set f = fso.OpenTextFile(config, 1)
    pythonw = Trim(f.ReadAll)
    pythonw = Replace(pythonw, Chr(65279), "")
    f.Close
End If
If pythonw = "" Or Not fso.FileExists(pythonw) Then
    pythonw = root & "\.venv\Scripts\pythonw.exe"
    If Not fso.FileExists(pythonw) Then pythonw = "pythonw.exe"
End If

server = root & "\service\server.py"
If Not fso.FileExists(server) Then
    MsgBox "Service not found: " & server, 16, "ZDSR local OCR"
    WScript.Quit 1
End If

Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = root & "\service"
sh.Run """" & pythonw & """ """ & server & """", 0, False

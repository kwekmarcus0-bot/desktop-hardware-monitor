Dim shell, fso, base, pythonw
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
base = fso.GetParentFolderName(WScript.ScriptFullName)
pythonw = base & "\.venv\Scripts\pythonw.exe"

If Not fso.FileExists(pythonw) Then
    MsgBox "Python environment not found:" & vbCrLf & pythonw & vbCrLf & vbCrLf & "Please run setup.ps1 first.", vbExclamation, "Desktop Monitor"
    WScript.Quit 1
End If

shell.CurrentDirectory = base

' Try to start the background sensor task; ignore if it is already running.
shell.Run "schtasks /run /tn DesktopMonitorWidgetBridge", 0, False

' Start the floating widget without a console window.
shell.Run """" & pythonw & """ """ & base & "\app.py""", 0, False

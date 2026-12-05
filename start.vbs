Dim shell, fso, base, pythonw, flagPath, logPath, isBoot, overrideFlag, logFile
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
base = fso.GetParentFolderName(WScript.ScriptFullName)
pythonw = base & "\.venv\Scripts\pythonw.exe"
flagPath = base & "\data\autostart.off"
logPath = base & "\data\start.log"

If Not fso.FolderExists(base & "\data") Then
    fso.CreateFolder base & "\data"
End If

Function IsTaskSchedulerLaunch()
    Dim wmi, procs, p, parents, par, newest, parentId
    IsTaskSchedulerLaunch = False
    newest = ""
    parentId = 0
    On Error Resume Next
    Set wmi = GetObject("winmgmts:\\.\root\cimv2")
    Set procs = wmi.ExecQuery("SELECT ProcessId, ParentProcessId, CommandLine, CreationDate FROM Win32_Process WHERE Name = 'wscript.exe'")
    For Each p In procs
        If InStr(LCase(p.CommandLine), LCase(WScript.ScriptName)) > 0 Then
            If newest = "" Or p.CreationDate > newest Then
                newest = p.CreationDate
                parentId = p.ParentProcessId
            End If
        End If
    Next
    If parentId <> 0 Then
        Set parents = wmi.ExecQuery("SELECT Name FROM Win32_Process WHERE ProcessId = " & parentId)
        For Each par In parents
            If LCase(par.Name) = "svchost.exe" Or LCase(par.Name) = "taskhostw.exe" Then
                IsTaskSchedulerLaunch = True
            End If
        Next
    End If
    On Error Goto 0
End Function

Sub WriteLog(text)
    On Error Resume Next
    Set logFile = fso.OpenTextFile(logPath, 8, True)
    logFile.WriteLine Now & " " & text
    logFile.Close
    On Error Goto 0
End Sub

If Not fso.FileExists(pythonw) Then
    MsgBox "Python environment not found:" & vbCrLf & pythonw & vbCrLf & vbCrLf & "Please run setup.ps1 first.", vbExclamation, "Desktop Monitor"
    WScript.Quit 1
End If

shell.CurrentDirectory = base

isBoot = IsTaskSchedulerLaunch()
overrideFlag = False

If fso.FileExists(flagPath) Then
    If isBoot Then
        WriteLog "boot launch ignored (autostart off)"
        WScript.Quit 0
    End If
    fso.DeleteFile flagPath, True
    overrideFlag = True
End If

WriteLog "start boot=" & isBoot & " override=" & overrideFlag

' Start the background sensor task; it exits by itself when autostart is off.
shell.Run "schtasks /run /tn DesktopMonitorWidgetBridge", 0, False

' Start the floating widget without a console window.
shell.Run """" & pythonw & """ """ & base & "\app.py""", 0, False

' Manual launch while autostart is off: restore the flag after the bridge has started.
If overrideFlag Then
    WScript.Sleep 4000
    Set logFile = fso.CreateTextFile(flagPath, True)
    logFile.Close
End If

Set fso = CreateObject("Scripting.FileSystemObject")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = scriptDir
rc = sh.Run("cmd /c """ & scriptDir & "\Run_News_Market.bat"" --auto", 0, True)
WScript.Quit rc

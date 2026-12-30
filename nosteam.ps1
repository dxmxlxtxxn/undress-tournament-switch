param($cecil,$src,$dst)
# Steamworks.NET: "is Steam available" checks do nothing, so calls reach the stub library, which answers 0, instead of throwing
[void][Reflection.Assembly]::Load([IO.File]::ReadAllBytes($cecil))
$r=New-Object Mono.Cecil.DefaultAssemblyResolver; $r.AddSearchDirectory((Split-Path $src)); $p=New-Object Mono.Cecil.ReaderParameters; $p.AssemblyResolver=$r; $p.InMemory=$true
$a=[Mono.Cecil.AssemblyDefinition]::ReadAssembly($src,$p); $t=$a.MainModule.GetType("Steamworks.InteropHelp")
foreach($m in $t.Methods){ if($m.Name -like "TestIfAvailable*"){ $m.Body.Instructions.Clear(); $m.Body.ExceptionHandlers.Clear(); $m.Body.Variables.Clear(); $m.Body.Instructions.Add([Mono.Cecil.Cil.Instruction]::Create([Mono.Cecil.Cil.OpCodes]::Ret)); "patched "+$m.Name } }
$a.Write($dst)

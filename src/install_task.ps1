#Requires -RunAsAdministrator
$ErrorActionPreference='Stop'
& (Join-Path $PSScriptRoot 'task_manager.ps1') -Action install

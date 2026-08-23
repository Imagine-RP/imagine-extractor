@echo off
chcp 65001 >nul
setlocal EnableExtensions
title Imagine Extractor - Imagine RP
color 0B
cls

echo.
echo       ___                         _                
echo      ^|_ _^|_ __ ___   __ _  __ _(_)_ __   ___    
echo       ^| ^|^| '_ ` _ \ / _` ^|/ _` ^| ^| '_ \ / _ \   
echo       ^| ^|^| ^| ^| ^| ^| ^| (_^| ^| (_^| ^| ^| ^| ^| ^|  __/   
echo      ^|___^|_^| ^|_^| ^|_^|\__,_^|\__, ^|_^|_^| ^|_^|\___^|   
echo                            ^|___/                 
echo.
echo                 I M A G I N E   E X T R A C T O R
echo.
echo       by Imagine RP ^(https://imaginerp.gg^) - Lukas e iJhefe.
echo.
echo  ----------------------------------------------------------------------
echo.

if "%~1"=="" (
  color 0C
  echo  Nenhum arquivo foi informado.
  echo  Arraste o arquivo dlc.rpf para cima deste extrator.
  goto :finish
)

powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Convert-FiveMVehicle.ps1" -Source "%~1" -OutputDirectory "%~dp0convertidos"
if errorlevel 1 (
  color 0C
  echo.
  echo  Nao foi possivel extrair o arquivo.
)

:finish
echo.
echo  ----------------------------------------------------------------------
echo  Aperte qualquer tecla para fechar.
pause >nul
